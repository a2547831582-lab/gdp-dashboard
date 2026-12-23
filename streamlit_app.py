import base64
import html
import os
import shutil
import sqlite3
from datetime import date, datetime
from pathlib import Path

import pandas as pd
import streamlit as st
import streamlit.components.v1 as components

st.set_page_config(
    page_title="نظام إدارة مكتب الخدمات والمبيعات",
    page_icon="🏛️",
    layout="wide",
    initial_sidebar_state="expanded",
)

CURRENCY = "ر.س"
PAY_METHODS = ["كاش", "آجل", "بنك", "شبكة"]
METHOD_TO_ACC = {
    "كاش": "1101",
    "بنك": "1102",
    "شبكة": "1103",
    "آجل": "1201",
}


def resolve_writable_paths() -> tuple[str, Path]:
    env_db = os.environ.get("SERVICES_DB_PATH")
    if env_db:
        p = Path(env_db)
        try:
            p.parent.mkdir(parents=True, exist_ok=True)
            bdir = Path(os.environ.get("SERVICES_BACKUP_DIR", str(p.parent / "backups")))
            bdir.mkdir(parents=True, exist_ok=True)
            return str(p), bdir
        except Exception:
            pass

    base_dir = Path(__file__).resolve().parent
    candidate_dir = base_dir / "data"
    try:
        candidate_dir.mkdir(parents=True, exist_ok=True)
        test_file = candidate_dir / ".write_test"
        test_file.write_text("ok", encoding="utf-8")
        test_file.unlink(missing_ok=True)
        bdir = candidate_dir / "backups"
        bdir.mkdir(parents=True, exist_ok=True)
        return str(candidate_dir / "services_office.db"), bdir
    except Exception:
        tmp_dir = Path("/tmp/services_office_data")
        tmp_dir.mkdir(parents=True, exist_ok=True)
        bdir = tmp_dir / "backups"
        bdir.mkdir(parents=True, exist_ok=True)
        return str(tmp_dir / "services_office.db"), bdir


DB_PATH, BACKUP_DIR = resolve_writable_paths()

BANNER_SVG = """<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 1400 180' preserveAspectRatio='xMidYMax slice'>
  <defs>
    <linearGradient id='g1' x1='0' y1='0' x2='1' y2='0'>
      <stop offset='0%' stop-color='#2E1065'/>
      <stop offset='55%' stop-color='#4C1D95'/>
      <stop offset='100%' stop-color='#6D28D9'/>
    </linearGradient>
    <linearGradient id='gold' x1='0' y1='0' x2='1' y2='0'>
      <stop offset='0%' stop-color='#EAB308' stop-opacity='0.2'/>
      <stop offset='50%' stop-color='#FDE047' stop-opacity='0.95'/>
      <stop offset='100%' stop-color='#EAB308' stop-opacity='0.2'/>
    </linearGradient>
  </defs>
  <rect width='1400' height='180' fill='url(#g1)'/>
  <circle cx='700' cy='105' r='140' fill='#A78BFA' fill-opacity='0.18'/>
  <path d='M645 180 L672 110 L692 40 L700 12 L708 40 L728 110 L755 180 Z' fill='#EDE9FE' fill-opacity='0.85' stroke='url(#gold)' stroke-width='2'/>
  <line x1='0' y1='178' x2='1400' y2='178' stroke='url(#gold)' stroke-width='2.5'/>
</svg>"""
BANNER_URI = "data:image/svg+xml;base64," + base64.b64encode(BANNER_SVG.encode("utf-8")).decode("ascii")

st.markdown(
    f"""
    <style>
      .stApp {{ direction: rtl; text-align: right; }}
      .hero-banner {{
        background: url('{BANNER_URI}') center/cover no-repeat;
        border-radius: 14px;
        padding: 20px 26px;
        color: #fff;
        border: 1px solid rgba(253, 224, 71, 0.45);
        margin-bottom: 16px;
      }}
      .hero-title {{ font-size: 24px; font-weight: 800; margin: 0; }}
      .hero-sub {{ font-size: 13px; color: #EDE9FE; margin-top: 4px; }}
      .kpi-card {{
        background: #ffffff;
        border: 1px solid #e5e7eb;
        border-right: 5px solid #4C1D95;
        border-radius: 12px;
        padding: 14px 16px;
        box-shadow: 0 2px 8px rgba(17, 24, 39, 0.04);
      }}
      .kpi-label {{ font-size: 13px; color: #6b7280; }}
      .kpi-val {{ font-size: 22px; font-weight: 800; color: #1f2937; margin-top: 4px; }}
    </style>
    """,
    unsafe_allow_html=True,
)


@st.cache_resource
def get_conn(db_path: str) -> sqlite3.Connection:
    target = Path(db_path)
    target.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(target), timeout=30.0, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("PRAGMA synchronous=NORMAL;")
    conn.execute("PRAGMA busy_timeout=30000;")
    conn.execute("PRAGMA foreign_keys=ON;")
    return conn


def init_db(conn: sqlite3.Connection) -> None:
    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS accounts (
            code TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            acc_type TEXT NOT NULL,
            bal_type TEXT NOT NULL,
            opening_bal REAL NOT NULL DEFAULT 0.0
        );
        CREATE TABLE IF NOT EXISTS customers (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            phone TEXT DEFAULT '',
            tax_no TEXT DEFAULT '',
            notes TEXT DEFAULT ''
        );
        CREATE TABLE IF NOT EXISTS delegates (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            phone TEXT DEFAULT '',
            specialty TEXT DEFAULT '',
            notes TEXT DEFAULT ''
        );
        CREATE TABLE IF NOT EXISTS sales_commissions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            label TEXT NOT NULL,
            rate_pct REAL NOT NULL DEFAULT 40.0,
            active INTEGER NOT NULL DEFAULT 1
        );
        CREATE TABLE IF NOT EXISTS items (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            code TEXT UNIQUE NOT NULL,
            name TEXT NOT NULL,
            price REAL NOT NULL DEFAULT 0.0,
            item_discount REAL NOT NULL DEFAULT 0.0,
            follow_discount REAL NOT NULL DEFAULT 0.0,
            commission_pct REAL NOT NULL DEFAULT 40.0
        );
        CREATE TABLE IF NOT EXISTS vouchers (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            voucher_no TEXT UNIQUE NOT NULL,
            kind TEXT NOT NULL,
            v_date TEXT NOT NULL,
            party TEXT NOT NULL,
            acc_code TEXT NOT NULL,
            offset_code TEXT NOT NULL,
            amount REAL NOT NULL,
            notes TEXT DEFAULT '',
            posted INTEGER NOT NULL DEFAULT 1
        );
        CREATE TABLE IF NOT EXISTS invoices (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            invoice_no TEXT UNIQUE NOT NULL,
            inv_date TEXT NOT NULL,
            customer_id INTEGER,
            delegate_id INTEGER,
            item_id INTEGER,
            item_name TEXT NOT NULL,
            qty REAL NOT NULL DEFAULT 1.0,
            unit_price REAL NOT NULL DEFAULT 0.0,
            item_discount REAL NOT NULL DEFAULT 0.0,
            follow_discount REAL NOT NULL DEFAULT 0.0,
            commission_pct REAL NOT NULL DEFAULT 40.0,
            commission_amount REAL NOT NULL DEFAULT 0.0,
            net_total REAL NOT NULL DEFAULT 0.0,
            pay_method TEXT NOT NULL DEFAULT 'كاش',
            posted_to_jv INTEGER NOT NULL DEFAULT 1,
            notes TEXT DEFAULT ''
        );
        CREATE TABLE IF NOT EXISTS journal_entries (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            jv_no TEXT UNIQUE NOT NULL,
            j_date TEXT NOT NULL,
            ref_type TEXT NOT NULL,
            ref_id TEXT NOT NULL,
            debit_code TEXT NOT NULL,
            credit_code TEXT NOT NULL,
            amount REAL NOT NULL,
            description TEXT DEFAULT ''
        );
        """
    )
    coa = [
        ("1101", "الصندوق", "أصول", "مدين", 0.0),
        ("1102", "البنك", "أصول", "مدين", 0.0),
        ("1103", "الشبكة", "أصول", "مدين", 0.0),
        ("1201", "ذمم العملاء", "أصول", "مدين", 0.0),
        ("2101", "مستحقات المعقبين والعمولات", "خصوم", "دائن", 0.0),
        ("4101", "إيرادات الخدمات والمبيعات", "إيرادات", "دائن", 0.0),
        ("5101", "خصومات وتعقيب", "مصروفات", "مدين", 0.0),
        ("5102", "مصروفات تشغيلية", "مصروفات", "مدين", 0.0),
    ]
    for row in coa:
        conn.execute("INSERT OR IGNORE INTO accounts VALUES (?,?,?,?,?)", row)

    if conn.execute("SELECT COUNT(*) FROM sales_commissions").fetchone()[0] == 0:
        conn.execute(
            "INSERT INTO sales_commissions (label, rate_pct, active) VALUES ('نسبة المبيعات القياسية', 40.0, 1)"
        )
    conn.commit()


def run_daily_backup(conn: sqlite3.Connection, force: bool = False) -> Path | None:
    try:
        BACKUP_DIR.mkdir(parents=True, exist_ok=True)
        out = BACKUP_DIR / f"نسخة_احتياطية_{date.today().isoformat()}.db"
        if out.exists() and not force:
            return out
        tmp = BACKUP_DIR / f".مؤقت_{os.getpid()}.db"
        dst = sqlite3.connect(str(tmp))
        try:
            conn.backup(dst)
        finally:
            dst.close()
        os.replace(tmp, out)
        return out
    except Exception:
        return None


def compute_balances(conn: sqlite3.Connection) -> dict[str, float]:
    accs = conn.execute("SELECT code, bal_type, opening_bal FROM accounts").fetchall()
    bals = {r["code"]: float(r["opening_bal"]) for r in accs}
    btype = {r["code"]: r["bal_type"] for r in accs}
    for jv in conn.execute("SELECT debit_code, credit_code, amount FROM journal_entries"):
        amt = float(jv["amount"])
        dr, cr = jv["debit_code"], jv["credit_code"]
        if dr in bals:
            bals[dr] += amt if btype.get(dr) == "مدين" else -amt
        if cr in bals:
            bals[cr] += amt if btype.get(cr) == "دائن" else -amt
    return bals


def post_journal(
    conn: sqlite3.Connection,
    jv_no: str,
    j_date: str,
    ref_type: str,
    ref_id: str,
    dr: str,
    cr: str,
    amt: float,
    desc: str,
) -> None:
    if amt <= 0:
        return
    conn.execute(
        """INSERT OR REPLACE INTO journal_entries
           (jv_no, j_date, ref_type, ref_id, debit_code, credit_code, amount, description)
           VALUES (?,?,?,?,?,?,?,?)""",
        (jv_no, j_date, ref_type, ref_id, dr, cr, round(float(amt), 2), desc),
    )


def format_invoices_df(rows: list[sqlite3.Row], cust_map: dict[int, str], del_map: dict[int, str]) -> pd.DataFrame:
    data = []
    for r in rows:
        data.append(
            {
                "رقم الفاتورة": r["invoice_no"],
                "التاريخ": r["inv_date"],
                "العميل": cust_map.get(r["customer_id"], "عميل نقدي"),
                "المعقب": del_map.get(r["delegate_id"], "بدون معقب"),
                "الصنف": r["item_name"],
                "الكمية": r["qty"],
                "سعر الوحدة": r["unit_price"],
                "خصم الصنف": r["item_discount"],
                "خصم التعقيب": r["follow_discount"],
                "نسبة المبيعات %": r["commission_pct"],
                "قيمة النسبة": r["commission_amount"],
                "الصافي": r["net_total"],
                "طريقة الدفع": r["pay_method"],
                "مرحّل لليومية": "نعم" if r["posted_to_jv"] else "لا",
                "ملاحظات": r["notes"],
            }
        )
    return pd.DataFrame(data)


def render_printable_invoice(inv: sqlite3.Row, cust_name: str, del_name: str) -> None:
    html_doc = f"""
    <div dir="rtl" style="font-family:Tahoma,Arial,sans-serif;border:2px solid #4C1D95;border-radius:12px;padding:20px;background:#fff;">
      <div style="display:flex;justify-content:space-between;border-bottom:1px solid #e5e7eb;padding-bottom:10px;">
        <div><h2 style="margin:0;color:#4C1D95;">فاتورة مبيعات خدمات</h2><small>رقم الفاتورة: {html.escape(str(inv['invoice_no']))}</small></div>
        <div style="text-align:left;"><strong>التاريخ:</strong> {html.escape(str(inv['inv_date']))}<br/><strong>طريقة الدفع:</strong> {html.escape(str(inv['pay_method']))}</div>
      </div>
      <p><strong>العميل:</strong> {html.escape(cust_name)} | <strong>المعقب:</strong> {html.escape(del_name)}</p>
      <table style="width:100%;border-collapse:collapse;margin-top:10px;">
        <thead><tr style="background:#f5f3ff;">
          <th style="border:1px solid #ddd;padding:8px;">الصنف</th>
          <th style="border:1px solid #ddd;padding:8px;">الكمية</th>
          <th style="border:1px solid #ddd;padding:8px;">السعر</th>
          <th style="border:1px solid #ddd;padding:8px;">خصم الصنف</th>
          <th style="border:1px solid #ddd;padding:8px;">خصم التعقيب</th>
          <th style="border:1px solid #ddd;padding:8px;">الصافي</th>
        </tr></thead>
        <tbody><tr>
          <td style="border:1px solid #ddd;padding:8px;">{html.escape(str(inv['item_name']))}</td>
          <td style="border:1px solid #ddd;padding:8px;">{inv['qty']}</td>
          <td style="border:1px solid #ddd;padding:8px;">{inv['unit_price']:.2f}</td>
          <td style="border:1px solid #ddd;padding:8px;">{inv['item_discount']:.2f}</td>
          <td style="border:1px solid #ddd;padding:8px;">{inv['follow_discount']:.2f}</td>
          <td style="border:1px solid #ddd;padding:8px;"><strong>{inv['net_total']:.2f} {CURRENCY}</strong></td>
        </tr></tbody>
      </table>
      <p style="margin-top:12px;color:#374151;">نسبة المبيعات ({inv['commission_pct']:.1f}%): <strong>{inv['commission_amount']:.2f} {CURRENCY}</strong></p>
      <button onclick="window.print()" style="margin-top:10px;padding:8px 18px;background:#4C1D95;color:#fff;border:none;border-radius:8px;cursor:pointer;">طباعة الفاتورة</button>
    </div>
    """
    components.html(html_doc, height=310)


def main() -> None:
    try:
        conn = get_conn(DB_PATH)
        init_db(conn)
        if not st.session_state.get("backup_done"):
            run_daily_backup(conn, force=False)
            st.session_state["backup_done"] = True
    except Exception as exc:
        st.error(f"حدث خطأ أثناء تهيئة قاعدة البيانات: {exc}")
        st.info(f"المسار المستخدم: {DB_PATH}")
        return

    st.markdown(
        """<div class="hero-banner">
          <div class="hero-title">نظام إدارة مكتب الخدمات والمبيعات</div>
          <div class="hero-sub">لوحة تحكم • خزينة (صندوق/بنك/شبكة) • فواتير مرتبطة باليومية • عملاء ومعقبون • نسب المبيعات</div>
        </div>""",
        unsafe_allow_html=True,
    )

    if "page" not in st.session_state:
        st.session_state["page"] = "لوحة التحكم"

    pages = [
        "لوحة التحكم",
        "فاتورة مبيعات",
        "كرت الصنف والخصومات",
        "نسب المبيعات (40%)",
        "سندات قبض وصرف",
        "العملاء",
        "المعقبون",
        "شجرة الحسابات واليومية",
        "التقارير والمبيعات بتاريخ",
        "النسخ الاحتياطي",
    ]
    st.session_state["page"] = st.sidebar.radio(
        "القائمة الرئيسية",
        pages,
        index=pages.index(st.session_state["page"]),
    )
    page = st.session_state["page"]
    bals = compute_balances(conn)
    custs = conn.execute("SELECT id, name FROM customers ORDER BY name").fetchall()
    dels = conn.execute("SELECT id, name FROM delegates ORDER BY name").fetchall()
    cust_map = {r["id"]: r["name"] for r in custs}
    del_map = {r["id"]: r["name"] for r in dels}

    if page == "لوحة التحكم":
        c1, c2, c3, c4 = st.columns(4)
        for col, lbl, code in [
            (c1, "الصندوق", "1101"),
            (c2, "البنك", "1102"),
            (c3, "الشبكة", "1103"),
            (c4, "ذمم العملاء (آجل)", "1201"),
        ]:
            col.markdown(
                f'<div class="kpi-card"><div class="kpi-label">{lbl}</div><div class="kpi-val">{bals.get(code, 0.0):,.2f} {CURRENCY}</div></div>',
                unsafe_allow_html=True,
            )
        st.markdown("---")
        a1, a2, a3 = st.columns(3)
        if a1.button("الذهاب إلى التقارير", type="primary", use_container_width=True):
            st.session_state["page"] = "التقارير والمبيعات بتاريخ"
            st.rerun()
        if a2.button("إنشاء فاتورة مبيعات", use_container_width=True):
            st.session_state["page"] = "فاتورة مبيعات"
            st.rerun()
        if a3.button("سند قبض / صرف", use_container_width=True):
            st.session_state["page"] = "سندات قبض وصرف"
            st.rerun()

    elif page == "العملاء":
        st.subheader("إدارة العملاء")
        with st.form("add_cust"):
            name = st.text_input("اسم العميل")
            phone = st.text_input("الجوال")
            tax_no = st.text_input("الرقم الضريبي / الهوية")
            notes = st.text_input("ملاحظات")
            if st.form_submit_button("إضافة عميل") and name.strip():
                conn.execute(
                    "INSERT INTO customers (name, phone, tax_no, notes) VALUES (?,?,?,?)",
                    (name.strip(), phone, tax_no, notes),
                )
                conn.commit()
                st.success("تمت إضافة العميل.")
                st.rerun()
        rows = conn.execute("SELECT id, name, phone, tax_no, notes FROM customers ORDER BY id DESC").fetchall()
        if rows:
            df_c = pd.DataFrame(
                [{"الاسم": r["name"], "الجوال": r["phone"], "الرقم الضريبي/الهوية": r["tax_no"], "ملاحظات": r["notes"]} for r in rows]
            )
            st.dataframe(df_c, use_container_width=True, hide_index=True)
            cid = st.selectbox("اختر عميلًا للتعديل أو الحذف", [r["id"] for r in rows], format_func=lambda i: next(r["name"] for r in rows if r["id"] == i))
            rec = next(r for r in rows if r["id"] == cid)
            new_name = st.text_input("الاسم الجديد", value=rec["name"])
            new_phone = st.text_input("الجوال الجديد", value=rec["phone"])
            col1, col2 = st.columns(2)
            if col1.button("حفظ التعديل"):
                conn.execute("UPDATE customers SET name=?, phone=? WHERE id=?", (new_name, new_phone, cid))
                conn.commit()
                st.success("تم تحديث بيانات العميل.")
                st.rerun()
            if col2.button("حذف العميل"):
                conn.execute("DELETE FROM customers WHERE id=?", (cid,))
                conn.commit()
                st.success("تم حذف العميل.")
                st.rerun()

    elif page == "المعقبون":
        st.subheader("إدارة المعقبين")
        with st.form("add_del"):
            name = st.text_input("اسم المعقب")
            phone = st.text_input("الجوال")
            specialty = st.text_input("التخصص / الجهة")
            if st.form_submit_button("إضافة معقب") and name.strip():
                conn.execute(
                    "INSERT INTO delegates (name, phone, specialty) VALUES (?,?,?)",
                    (name.strip(), phone, specialty),
                )
                conn.commit()
                st.success("تمت إضافة المعقب.")
                st.rerun()
        rows = conn.execute("SELECT id, name, phone, specialty FROM delegates ORDER BY id DESC").fetchall()
        if rows:
            df_d = pd.DataFrame([{"اسم المعقب": r["name"], "الجوال": r["phone"], "التخصص/الجهة": r["specialty"]} for r in rows])
            st.dataframe(df_d, use_container_width=True, hide_index=True)
            did = st.selectbox("اختر معقبًا للتعديل أو الحذف", [r["id"] for r in rows], format_func=lambda i: next(r["name"] for r in rows if r["id"] == i))
            rec = next(r for r in rows if r["id"] == did)
            n_name = st.text_input("اسم المعقب الجديد", value=rec["name"])
            n_spec = st.text_input("التخصص الجديد", value=rec["specialty"])
            c1, c2 = st.columns(2)
            if c1.button("تحديث المعقب"):
                conn.execute("UPDATE delegates SET name=?, specialty=? WHERE id=?", (n_name, n_spec, did))
                conn.commit()
                st.success("تم تحديث بيانات المعقب.")
                st.rerun()
            if c2.button("حذف المعقب"):
                conn.execute("DELETE FROM delegates WHERE id=?", (did,))
                conn.commit()
                st.success("تم حذف المعقب.")
                st.rerun()

    elif page == "كرت الصنف والخصومات":
        st.subheader("كرت الصنف (إضافة / تعديل / حذف / خصم / خصم تعقيب)")
        comm_rates = [float(r["rate_pct"]) for r in conn.execute("SELECT rate_pct FROM sales_commissions WHERE active=1").fetchall()]
        default_rate = comm_rates[0] if comm_rates else 40.0

        with st.form("add_item"):
            c1, c2, c3 = st.columns(3)
            code = c1.text_input("رمز الصنف")
            name = c2.text_input("اسم الخدمة / الصنف")
            price = c3.number_input("السعر", min_value=0.0, step=10.0)
            d1, d2, d3 = st.columns(3)
            item_disc = d1.number_input("خصم الصنف", min_value=0.0, step=5.0)
            follow_disc = d2.number_input("خصم التعقيب", min_value=0.0, step=5.0)
            comm_pct = d3.number_input("نسبة المبيعات %", min_value=0.0, max_value=100.0, value=default_rate)
            if st.form_submit_button("حفظ الصنف") and code.strip() and name.strip():
                conn.execute(
                    "INSERT OR REPLACE INTO items (code, name, price, item_discount, follow_discount, commission_pct) VALUES (?,?,?,?,?,?)",
                    (code.strip(), name.strip(), price, item_disc, follow_disc, comm_pct),
                )
                conn.commit()
                st.success("تم حفظ الصنف.")
                st.rerun()

        rows = conn.execute("SELECT * FROM items ORDER BY id DESC").fetchall()
        if rows:
            df_i = pd.DataFrame(
                [
                    {
                        "الرمز": r["code"],
                        "الصنف": r["name"],
                        "السعر": r["price"],
                        "خصم الصنف": r["item_discount"],
                        "خصم التعقيب": r["follow_discount"],
                        "نسبة المبيعات %": r["commission_pct"],
                    }
                    for r in rows
                ]
            )
            st.dataframe(df_i, use_container_width=True, hide_index=True)
            iid = st.selectbox("اختر صنفًا للتعديل أو الحذف", [r["id"] for r in rows], format_func=lambda i: next(r["name"] for r in rows if r["id"] == i))
            rec = next(r for r in rows if r["id"] == iid)
            e_price = st.number_input("السعر المعدّل", value=float(rec["price"]), min_value=0.0)
            e_idisc = st.number_input("خصم الصنف المعدّل", value=float(rec["item_discount"]), min_value=0.0)
            e_fdisc = st.number_input("خصم التعقيب المعدّل", value=float(rec["follow_discount"]), min_value=0.0)
            e_comm = st.number_input("نسبة المبيعات % المعدّلة", value=float(rec["commission_pct"]), min_value=0.0, max_value=100.0)
            b1, b2 = st.columns(2)
            if b1.button("تحديث الصنف"):
                conn.execute(
                    "UPDATE items SET price=?, item_discount=?, follow_discount=?, commission_pct=? WHERE id=?",
                    (e_price, e_idisc, e_fdisc, e_comm, iid),
                )
                conn.commit()
                st.success("تم تحديث الصنف.")
                st.rerun()
            if b2.button("حذف الصنف"):
                conn.execute("DELETE FROM items WHERE id=?", (iid,))
                conn.commit()
                st.success("تم حذف الصنف.")
                st.rerun()

    elif page == "نسب المبيعات (40%)":
        st.subheader("إدارة نسب المبيعات (الافتراضي 40%)")
        with st.form("add_rate"):
            label = st.text_input("مسمى النسبة", value="نسبة المبيعات")
            rate = st.number_input("النسبة %", min_value=0.0, max_value=100.0, value=40.0)
            if st.form_submit_button("إضافة نسبة") and label.strip():
                conn.execute("INSERT INTO sales_commissions (label, rate_pct, active) VALUES (?,?,1)", (label.strip(), rate))
                conn.commit()
                st.success("تمت إضافة النسبة.")
                st.rerun()
        rows = conn.execute("SELECT * FROM sales_commissions ORDER BY id DESC").fetchall()
        if rows:
            df_r = pd.DataFrame([{"المسمى": r["label"], "النسبة %": r["rate_pct"], "الحالة": "نشط" if r["active"] else "متوقف"} for r in rows])
            st.dataframe(df_r, use_container_width=True, hide_index=True)
            rid = st.selectbox("اختر نسبة للتعديل أو الحذف", [r["id"] for r in rows], format_func=lambda i: next(f"{r['label']} ({r['rate_pct']}%)" for r in rows if r["id"] == i))
            rec = next(r for r in rows if r["id"] == rid)
            n_lbl = st.text_input("المسمى", value=rec["label"])
            n_rate = st.number_input("القيمة %", value=float(rec["rate_pct"]), min_value=0.0, max_value=100.0)
            c1, c2 = st.columns(2)
            if c1.button("حفظ تعديل النسبة"):
                conn.execute("UPDATE sales_commissions SET label=?, rate_pct=? WHERE id=?", (n_lbl, n_rate, rid))
                conn.commit()
                st.success("تم تحديث النسبة.")
                st.rerun()
            if c2.button("حذف النسبة"):
                conn.execute("DELETE FROM sales_commissions WHERE id=?", (rid,))
                conn.commit()
                st.success("تم حذف النسبة.")
                st.rerun()

    elif page == "فاتورة مبيعات":
        st.subheader("فاتورة مبيعات مرتبطة باليومية")
        items = conn.execute("SELECT * FROM items ORDER BY name").fetchall()

        with st.form("inv_form"):
            inv_no = st.text_input("رقم الفاتورة", value=f"فاتورة-{datetime.now().strftime('%Y%m%d-%H%M%S')}")
            inv_date = st.date_input("تاريخ الفاتورة", value=date.today())
            cust_id = st.selectbox("العميل", [None] + [r["id"] for r in custs], format_func=lambda x: "عميل نقدي" if x is None else cust_map[x])
            del_id = st.selectbox("المعقب", [None] + [r["id"] for r in dels], format_func=lambda x: "بدون معقب" if x is None else del_map[x])
            item_id = st.selectbox("الصنف", [r["id"] for r in items], format_func=lambda x: next(f"{r['name']} ({r['price']})" for r in items if r["id"] == x)) if items else None
            qty = st.number_input("الكمية", min_value=1.0, value=1.0)
            pay_method = st.selectbox("طريقة الدفع", PAY_METHODS)
            extra_disc = st.number_input("خصم إضافي على الفاتورة", min_value=0.0, value=0.0)
            post_jv = st.checkbox("ترحيل الفاتورة إلى اليومية", value=True)
            notes = st.text_input("ملاحظات")
            submitted = st.form_submit_button("إصدار الفاتورة", type="primary")

        if submitted and item_id is not None:
            it = next(r for r in items if r["id"] == item_id)
            gross = qty * float(it["price"])
            total_disc = float(it["item_discount"]) + float(it["follow_discount"]) + extra_disc
            net = max(0.0, gross - total_disc)
            comm_amt = round(net * (float(it["commission_pct"]) / 100.0), 2)

            conn.execute(
                """INSERT INTO invoices
                   (invoice_no, inv_date, customer_id, delegate_id, item_id, item_name, qty, unit_price,
                    item_discount, follow_discount, commission_pct, commission_amount, net_total, pay_method, posted_to_jv, notes)
                   VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                (
                    inv_no, inv_date.isoformat(), cust_id, del_id, item_id, it["name"], qty, float(it["price"]),
                    float(it["item_discount"]) + extra_disc, float(it["follow_discount"]),
                    float(it["commission_pct"]), comm_amt, net, pay_method, int(post_jv), notes,
                ),
            )
            if post_jv:
                dr_acc = METHOD_TO_ACC[pay_method]
                post_journal(conn, f"قيد-{inv_no}", inv_date.isoformat(), "فاتورة مبيعات", inv_no, dr_acc, "4101", net, f"فاتورة مبيعات {inv_no} ({pay_method})")
                if float(it["follow_discount"]) > 0:
                    post_journal(conn, f"قيد-خصم-{inv_no}", inv_date.isoformat(), "خصم تعقيب", inv_no, "5101", dr_acc, float(it["follow_discount"]), f"خصم تعقيب فاتورة {inv_no}")
                if comm_amt > 0:
                    post_journal(conn, f"قيد-عمولة-{inv_no}", inv_date.isoformat(), "نسبة مبيعات", inv_no, "5101", "2101", comm_amt, f"نسبة مبيعات {it['commission_pct']}% فاتورة {inv_no}")
            conn.commit()
            st.success(f"تم حفظ الفاتورة {inv_no} بصافي {net:.2f} {CURRENCY}")
            st.rerun()

        invs = conn.execute("SELECT * FROM invoices ORDER BY id DESC").fetchall()
        if invs:
            st.dataframe(format_invoices_df(invs, cust_map, del_map), use_container_width=True, hide_index=True)
            sel_no = st.selectbox("اختر فاتورة للطباعة", [r["invoice_no"] for r in invs])
            sel_inv = next(r for r in invs if r["invoice_no"] == sel_no)
            render_printable_invoice(
                sel_inv,
                cust_map.get(sel_inv["customer_id"], "عميل نقدي"),
                del_map.get(sel_inv["delegate_id"], "بدون معقب"),
            )

    elif page == "سندات قبض وصرف":
        st.subheader("سندات القبض والصرف")
        with st.form("v_form"):
            v_no = st.text_input("رقم السند", value=f"سند-{datetime.now().strftime('%Y%m%d-%H%M%S')}")
            kind = st.selectbox("النوع", ["قبض", "صرف"])
            v_date = st.date_input("التاريخ", value=date.today())
            party = st.text_input("الطرف")
            acc_code = st.selectbox("الحساب النقدي", ["1101", "1102", "1103"], format_func=lambda c: {"1101": "الصندوق", "1102": "البنك", "1103": "الشبكة"}[c])
            offset_code = st.selectbox("الحساب المقابل", [r["code"] for r in conn.execute("SELECT code, name FROM accounts").fetchall()])
            amt = st.number_input("المبلغ", min_value=0.0, step=10.0)
            notes = st.text_input("البيان")
            if st.form_submit_button("ترحيل السند") and amt > 0:
                conn.execute(
                    "INSERT INTO vouchers (voucher_no, kind, v_date, party, acc_code, offset_code, amount, notes, posted) VALUES (?,?,?,?,?,?,?,?,1)",
                    (v_no, kind, v_date.isoformat(), party, acc_code, offset_code, amt, notes),
                )
                dr, cr = (acc_code, offset_code) if kind == "قبض" else (offset_code, acc_code)
                post_journal(conn, f"قيد-{v_no}", v_date.isoformat(), f"سند {kind}", v_no, dr, cr, amt, f"سند {kind} {v_no} - {party}")
                conn.commit()
                st.success("تم ترحيل السند إلى اليومية.")
                st.rerun()
        vrows = conn.execute("SELECT * FROM vouchers ORDER BY id DESC").fetchall()
        if vrows:
            df_v = pd.DataFrame(
                [
                    {
                        "رقم السند": r["voucher_no"],
                        "النوع": r["kind"],
                        "التاريخ": r["v_date"],
                        "الطرف": r["party"],
                        "المبلغ": r["amount"],
                        "البيان": r["notes"],
                        "الحالة": "مرحّل" if r["posted"] else "مسودة",
                    }
                    for r in vrows
                ]
            )
            st.dataframe(df_v, use_container_width=True, hide_index=True)

    elif page == "شجرة الحسابات واليومية":
        st.subheader("شجرة الحسابات")
        accs = conn.execute("SELECT code, name, acc_type, bal_type, opening_bal FROM accounts ORDER BY code").fetchall()
        acc_df = pd.DataFrame(
            [
                {
                    "الرمز": r["code"],
                    "اسم الحساب": r["name"],
                    "النوع": r["acc_type"],
                    "طبيعة الرصيد": r["bal_type"],
                    "الرصيد الافتتاحي": r["opening_bal"],
                    "الرصيد الحالي": round(bals.get(r["code"], 0.0), 2),
                }
                for r in accs
            ]
        )
        st.dataframe(acc_df, use_container_width=True, hide_index=True)
        st.subheader("قيود اليومية")
        jvs = conn.execute("SELECT * FROM journal_entries ORDER BY id DESC").fetchall()
        if jvs:
            df_j = pd.DataFrame(
                [
                    {
                        "رقم القيد": r["jv_no"],
                        "التاريخ": r["j_date"],
                        "المرجع": r["ref_type"],
                        "رقم المرجع": r["ref_id"],
                        "مدين": r["debit_code"],
                        "دائن": r["credit_code"],
                        "المبلغ": r["amount"],
                        "البيان": r["description"],
                    }
                    for r in jvs
                ]
            )
            st.dataframe(df_j, use_container_width=True, hide_index=True)

    elif page == "التقارير والمبيعات بتاريخ":
        st.subheader("تقرير المبيعات بتاريخ")
        d1, d2 = st.columns(2)
        from_d = d1.date_input("من تاريخ", value=date.today().replace(day=1))
        to_d = d2.date_input("إلى تاريخ", value=date.today())
        pay_filter = st.multiselect("طريقة الدفع", PAY_METHODS, default=PAY_METHODS)

        rows = conn.execute(
            "SELECT * FROM invoices WHERE inv_date BETWEEN ? AND ? ORDER BY inv_date DESC, id DESC",
            (from_d.isoformat(), to_d.isoformat()),
        ).fetchall()
        filtered = [r for r in rows if r["pay_method"] in pay_filter]
        if filtered:
            df = format_invoices_df(filtered, cust_map, del_map)
            m1, m2, m3 = st.columns(3)
            m1.metric("إجمالي المبيعات الصافية", f"{df['الصافي'].sum():,.2f} {CURRENCY}")
            m2.metric("إجمالي نسب المبيعات", f"{df['قيمة النسبة'].sum():,.2f} {CURRENCY}")
            m3.metric("عدد الفواتير", len(df))
            st.dataframe(df, use_container_width=True, hide_index=True)
            st.download_button(
                "تصدير التقرير (ملف عربي)",
                df.to_csv(index=False).encode("utf-8-sig"),
                "تقرير_المبيعات.csv",
                "text/csv",
            )
        else:
            st.info("لا توجد فواتير ضمن النطاق المحدد.")

    elif page == "النسخ الاحتياطي":
        st.subheader("النسخ الاحتياطي لقاعدة البيانات")
        st.caption(f"المسار المستخدم: {DB_PATH}")
        if st.button("أخذ نسخة احتياطية الآن", type="primary"):
            p = run_daily_backup(conn, force=True)
            if p:
                st.success(f"تم الحفظ: {p.name}")
                st.download_button("تنزيل النسخة", p.read_bytes(), p.name, "application/octet-stream")
            else:
                st.error("تعذّر إنشاء النسخة الاحتياطية في المسار الحالي.")


if __name__ == "__main__":
    main()
