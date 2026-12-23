import base64
import html
import os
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


def resolve_db_paths() -> tuple[str, Path]:
    env_db = os.environ.get("SERVICES_DB_PATH")
    candidates = []
    if env_db:
        candidates.append(Path(env_db))
    base_dir = Path(__file__).resolve().parent
    candidates.append(base_dir / "data" / "services_office.db")
    candidates.append(Path("/tmp/services_office_data/services_office.db"))

    for db_file in candidates:
        try:
            db_file.parent.mkdir(parents=True, exist_ok=True)
            probe = db_file.parent / ".write_probe"
            probe.write_text("ok", encoding="utf-8")
            probe.unlink(missing_ok=True)
            bdir = db_file.parent / "backups"
            bdir.mkdir(parents=True, exist_ok=True)
            return str(db_file), bdir
        except Exception:
            continue
    return "/tmp/services_office.db", Path("/tmp/services_office_backups")


DB_PATH, BACKUP_DIR = resolve_db_paths()

BANNER_SVG = """<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 1440 210' preserveAspectRatio='xMidYMax slice'>
  <defs>
    <linearGradient id='sky' x1='0' y1='0' x2='1' y2='1'>
      <stop offset='0%' stop-color='#1E0B3B'/>
      <stop offset='50%' stop-color='#4C1D95'/>
      <stop offset='100%' stop-color='#7E22CE'/>
    </linearGradient>
    <linearGradient id='gold' x1='0' y1='0' x2='1' y2='0'>
      <stop offset='0%' stop-color='#CA8A04' stop-opacity='0.15'/>
      <stop offset='50%' stop-color='#FDE047' stop-opacity='0.98'/>
      <stop offset='100%' stop-color='#CA8A04' stop-opacity='0.15'/>
    </linearGradient>
    <radialGradient id='glow' cx='50%' cy='65%' r='45%'>
      <stop offset='0%' stop-color='#FDE047' stop-opacity='0.22'/>
      <stop offset='100%' stop-color='#4C1D95' stop-opacity='0'/>
    </radialGradient>
  </defs>
  <rect width='1440' height='210' fill='url(#sky)'/>
  <rect width='1440' height='210' fill='url(#glow)'/>
  <g fill='#EDE9FE' fill-opacity='0.12'>
    <rect x='90' y='125' width='65' height='85' rx='4'/>
    <rect x='170' y='98' width='78' height='112' rx='4'/>
    <rect x='264' y='140' width='60' height='70' rx='4'/>
    <rect x='1116' y='132' width='68' height='78' rx='4'/>
    <rect x='1198' y='102' width='80' height='108' rx='4'/>
    <rect x='1292' y='138' width='64' height='72' rx='4'/>
  </g>
  <path d='M652 210 L680 135 L704 58 L719 14 L720 6 L721 14 L736 58 L760 135 L788 210 Z' fill='#F5F3FF' fill-opacity='0.92' stroke='url(#gold)' stroke-width='2.2'/>
  <path d='M686 116 Q720 62 754 116 Q720 88 686 116 Z' fill='#2E1065' fill-opacity='0.65'/>
  <line x1='0' y1='208' x2='1440' y2='208' stroke='url(#gold)' stroke-width='3'/>
</svg>"""
BANNER_URI = "data:image/svg+xml;base64," + base64.b64encode(BANNER_SVG.encode("utf-8")).decode("ascii")

st.markdown(
    f"""
    <style>
      @import url('https://fonts.googleapis.com/css2?family=Cairo:wght@400;600;700;800&display=swap');
      html, body, .stApp {{
        direction: rtl;
        text-align: right;
        font-family: 'Cairo', Tahoma, Arial, sans-serif;
        background: radial-gradient(circle at top right, #f5f3ff 0%, #f8fafc 45%, #eef2ff 100%);
      }}
      section[data-testid="stSidebar"] {{
        direction: rtl;
        text-align: right;
        background: linear-gradient(180deg, #1e0b3b 0%, #2e1065 55%, #17092e 100%);
        border-left: 2px solid rgba(253, 224, 71, 0.35);
      }}
      section[data-testid="stSidebar"] * {{
        color: #f5f3ff !important;
      }}
      section[data-testid="stSidebar"] .stRadio > div {{
        gap: 6px;
      }}
      section[data-testid="stSidebar"] .stRadio label {{
        background: rgba(255, 255, 255, 0.06);
        border: 1px solid rgba(253, 224, 71, 0.16);
        border-radius: 10px;
        padding: 8px 12px;
        margin: 0;
        transition: all 0.2s ease;
      }}
      section[data-testid="stSidebar"] .stRadio label:hover {{
        background: rgba(253, 224, 71, 0.16);
        border-color: rgba(253, 224, 71, 0.55);
      }}
      .hero-box {{
        background: url('{BANNER_URI}') center/cover no-repeat;
        border-radius: 18px;
        padding: 26px 30px;
        color: #fff;
        border: 1.5px solid rgba(253, 224, 71, 0.55);
        box-shadow: 0 14px 32px rgba(46, 16, 101, 0.22);
        margin-bottom: 18px;
      }}
      .hero-badge {{
        display: inline-block;
        background: rgba(253, 224, 71, 0.18);
        border: 1px solid rgba(253, 224, 71, 0.65);
        color: #fef08a;
        font-size: 12px;
        font-weight: 700;
        padding: 3px 12px;
        border-radius: 999px;
        margin-bottom: 8px;
      }}
      .hero-title {{ font-size: 28px; font-weight: 800; margin: 0; text-shadow: 0 2px 10px rgba(0,0,0,0.35); }}
      .hero-sub {{ font-size: 14px; color: #ede9fe; margin-top: 6px; }}
      .kpi-card {{
        background: linear-gradient(145deg, #ffffff 0%, #faf5ff 100%);
        border: 1px solid #e9d5ff;
        border-top: 4px solid #4c1d95;
        border-radius: 16px;
        padding: 16px 18px;
        box-shadow: 0 8px 20px rgba(76, 29, 149, 0.06);
      }}
      .kpi-card.gold {{ border-top-color: #eab308; }}
      .kpi-label {{ font-size: 13px; color: #6b7280; font-weight: 700; }}
      .kpi-val {{ font-size: 23px; font-weight: 800; color: #1e1b4b; margin-top: 6px; }}
      .section-card {{
        background: #ffffff;
        border: 1px solid #e5e7eb;
        border-radius: 16px;
        padding: 18px 20px;
        box-shadow: 0 6px 18px rgba(15, 23, 42, 0.04);
        margin-bottom: 14px;
      }}
      .stButton > button, .stFormSubmitButton > button {{
        border-radius: 10px !important;
        font-weight: 700 !important;
        height: 44px;
      }}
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
            "INSERT INTO sales_commissions (label, rate_pct, active) VALUES ('نسبة المبيعات الأساسية', 40.0, 1)"
        )
    if conn.execute("SELECT COUNT(*) FROM items").fetchone()[0] == 0:
        conn.execute(
            "INSERT INTO items (code, name, price, item_discount, follow_discount, commission_pct) VALUES ('SRV-01', 'تعقيب ومعاملة عامة', 250.0, 0.0, 0.0, 40.0)"
        )
    conn.commit()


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


def post_journal(conn: sqlite3.Connection, jv_no: str, j_date: str, ref_type: str, ref_id: str, dr: str, cr: str, amt: float, desc: str) -> None:
    if amt <= 0:
        return
    conn.execute(
        """INSERT OR REPLACE INTO journal_entries
           (jv_no, j_date, ref_type, ref_id, debit_code, credit_code, amount, description)
           VALUES (?,?,?,?,?,?,?,?)""",
        (jv_no, j_date, ref_type, ref_id, dr, cr, round(float(amt), 2), desc),
    )


def run_backup(conn: sqlite3.Connection, force: bool = False) -> Path | None:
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


def render_printable_invoice(inv: sqlite3.Row, cust_name: str, del_name: str) -> None:
    doc = f"""
    <div dir="rtl" style="font-family:'Cairo',Tahoma,sans-serif;border:2px solid #4c1d95;border-radius:16px;padding:22px;background:#fff;">
      <div style="display:flex;justify-content:space-between;align-items:center;border-bottom:2px solid #eab308;padding-bottom:12px;">
        <div>
          <h2 style="margin:0;color:#2e1065;">فاتورة مبيعات خدمات</h2>
          <div style="color:#6b7280;font-size:13px;">رقم الفاتورة: {html.escape(str(inv['invoice_no']))}</div>
        </div>
        <div style="text-align:left;font-size:13px;">
          <div><strong>التاريخ:</strong> {html.escape(str(inv['inv_date']))}</div>
          <div><strong>طريقة الدفع:</strong> {html.escape(str(inv['pay_method']))}</div>
        </div>
      </div>
      <div style="margin:12px 0;font-size:14px;">
        <strong>العميل:</strong> {html.escape(cust_name)} &nbsp;|&nbsp; <strong>المعقب:</strong> {html.escape(del_name)}
      </div>
      <table style="width:100%;border-collapse:collapse;font-size:13px;">
        <thead>
          <tr style="background:#f5f3ff;color:#2e1065;">
            <th style="border:1px solid #ddd6fe;padding:9px;">الصنف</th>
            <th style="border:1px solid #ddd6fe;padding:9px;">الكمية</th>
            <th style="border:1px solid #ddd6fe;padding:9px;">سعر الوحدة</th>
            <th style="border:1px solid #ddd6fe;padding:9px;">خصم الصنف</th>
            <th style="border:1px solid #ddd6fe;padding:9px;">خصم التعقيب</th>
            <th style="border:1px solid #ddd6fe;padding:9px;">الصافي</th>
          </tr>
        </thead>
        <tbody>
          <tr>
            <td style="border:1px solid #e5e7eb;padding:9px;">{html.escape(str(inv['item_name']))}</td>
            <td style="border:1px solid #e5e7eb;padding:9px;">{inv['qty']}</td>
            <td style="border:1px solid #e5e7eb;padding:9px;">{inv['unit_price']:,.2f}</td>
            <td style="border:1px solid #e5e7eb;padding:9px;">{inv['item_discount']:,.2f}</td>
            <td style="border:1px solid #e5e7eb;padding:9px;">{inv['follow_discount']:,.2f}</td>
            <td style="border:1px solid #e5e7eb;padding:9px;"><strong>{inv['net_total']:,.2f} {CURRENCY}</strong></td>
          </tr>
        </tbody>
      </table>
      <div style="display:flex;justify-content:space-between;align-items:center;margin-top:14px;">
        <div style="font-size:13px;color:#374151;">نسبة المبيعات ({inv['commission_pct']:.1f}%): <strong>{inv['commission_amount']:,.2f} {CURRENCY}</strong></div>
        <button onclick="window.print()" style="padding:9px 20px;background:#4c1d95;color:#fde047;border:none;border-radius:10px;font-weight:700;cursor:pointer;">طباعة الفاتورة</button>
      </div>
    </div>
    """
    components.html(doc, height=330)


def main() -> None:
    conn = get_conn(DB_PATH)
    init_db(conn)
    if not st.session_state.get("backup_checked"):
        run_backup(conn, force=False)
        st.session_state["backup_checked"] = True

    st.markdown(
        """<div class="hero-box">
          <div class="hero-badge">نظام محاسبي متكامل لمكاتب الخدمات</div>
          <div class="hero-title">نظام إدارة مكتب الخدمات والمبيعات</div>
          <div class="hero-sub">لوحة تحكم • الصندوق والبنك والشبكة • فواتير مرتبطة باليومية • كرت الصنف والخصومات • عملاء ومعقبون</div>
        </div>""",
        unsafe_allow_html=True,
    )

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
    if "nav_page" not in st.session_state:
        st.session_state["nav_page"] = pages[0]

    with st.sidebar:
        st.markdown("### 🏛️ القائمة الرئيسية")
        choice = st.radio("اختر القسم", pages, index=pages.index(st.session_state["nav_page"]), label_visibility="collapsed")
        if choice != st.session_state["nav_page"]:
            st.session_state["nav_page"] = choice
            st.rerun()

    page = st.session_state["nav_page"]
    bals = compute_balances(conn)
    custs = conn.execute("SELECT * FROM customers ORDER BY id DESC").fetchall()
    dels = conn.execute("SELECT * FROM delegates ORDER BY id DESC").fetchall()
    items = conn.execute("SELECT * FROM items ORDER BY id DESC").fetchall()
    cust_map = {r["id"]: r["name"] for r in custs}
    del_map = {r["id"]: r["name"] for r in dels}

    if page == "لوحة التحكم":
        total_sales = conn.execute("SELECT COALESCE(SUM(net_total), 0) FROM invoices").fetchone()[0]
        c1, c2, c3, c4, c5 = st.columns(5)
        cards = [
            (c1, "الصندوق", bals.get("1101", 0.0), ""),
            (c2, "البنك", bals.get("1102", 0.0), ""),
            (c3, "الشبكة", bals.get("1103", 0.0), ""),
            (c4, "ذمم العملاء (آجل)", bals.get("1201", 0.0), ""),
            (c5, "إجمالي المبيعات", float(total_sales), "gold"),
        ]
        for col, lbl, val, extra in cards:
            col.markdown(
                f'<div class="kpi-card {extra}"><div class="kpi-label">{lbl}</div><div class="kpi-val">{val:,.2f} {CURRENCY}</div></div>',
                unsafe_allow_html=True,
            )

        st.markdown("<br>", unsafe_allow_html=True)
        b1, b2, b3, b4 = st.columns(4)
        if b1.button("📊 التقارير والمبيعات", type="primary", use_container_width=True):
            st.session_state["nav_page"] = "التقارير والمبيعات بتاريخ"
            st.rerun()
        if b2.button("🧾 فاتورة مبيعات", use_container_width=True):
            st.session_state["nav_page"] = "فاتورة مبيعات"
            st.rerun()
        if b3.button("💳 سند قبض / صرف", use_container_width=True):
            st.session_state["nav_page"] = "سندات قبض وصرف"
            st.rerun()
        if b4.button("🏷️ كرت الصنف", use_container_width=True):
            st.session_state["nav_page"] = "كرت الصنف والخصومات"
            st.rerun()

        st.markdown('<div class="section-card"><strong>آخر الفواتير المسجلة</strong></div>', unsafe_allow_html=True)
        last_invs = conn.execute("SELECT invoice_no, inv_date, item_name, pay_method, net_total FROM invoices ORDER BY id DESC LIMIT 8").fetchall()
        if last_invs:
            st.dataframe(
                pd.DataFrame([{"رقم الفاتورة": r["invoice_no"], "التاريخ": r["inv_date"], "الصنف": r["item_name"], "الدفع": r["pay_method"], "الصافي": r["net_total"]} for r in last_invs]),
                use_container_width=True,
                hide_index=True,
            )
        else:
            st.info("لا توجد فواتير بعد. ابدأ بإضافة صنف في «كرت الصنف والخصومات» أو إصدار فاتورة مباشرة.")

    elif page == "فاتورة مبيعات":
        st.subheader("فاتورة مبيعات (إضافة صنف + تسعير حر + خصومات + ترحيل لليومية)")
        default_rate = float(conn.execute("SELECT COALESCE((SELECT rate_pct FROM sales_commissions WHERE active=1 ORDER BY id DESC LIMIT 1), 40.0)").fetchone()[0])

        with st.expander("➕ إضافة صنف سريع داخل الفاتورة (اختياري)", expanded=len(items) == 0):
            with st.form("quick_item_form"):
                q1, q2, q3 = st.columns(3)
                q_code = q1.text_input("رمز الصنف", value=f"خدمة-{datetime.now().strftime('%H%M%S')}")
                q_name = q2.text_input("اسم الصنف / الخدمة")
                q_price = q3.number_input("السعر الافتراضي", min_value=0.0, value=200.0, step=10.0)
                if st.form_submit_button("حفظ الصنف السريع") and q_name.strip():
                    conn.execute(
                        "INSERT OR REPLACE INTO items (code, name, price, item_discount, follow_discount, commission_pct) VALUES (?,?,?,?,?,?)",
                        (q_code.strip(), q_name.strip(), q_price, 0.0, 0.0, default_rate),
                    )
                    conn.commit()
                    st.success("تمت إضافة الصنف.")
                    st.rerun()

        items = conn.execute("SELECT * FROM items ORDER BY id DESC").fetchall()
        item_options = [None] + [r["id"] for r in items]
        selected_item_id = st.selectbox(
            "اختر صنفًا من الكرت (أو اتركه «إدخال يدوي»)",
            item_options,
            format_func=lambda x: "إدخال يدوي مباشر" if x is None else next(f"{r['name']} — {r['price']:.2f} {CURRENCY}" for r in items if r["id"] == x),
        )
        base_item = next((r for r in items if r["id"] == selected_item_id), None)

        with st.form("invoice_create_form"):
            r1, r2, r3 = st.columns(3)
            inv_no = r1.text_input("رقم الفاتورة", value=f"فاتورة-{datetime.now().strftime('%Y%m%d-%H%M%S')}")
            inv_date = r2.date_input("تاريخ الفاتورة", value=date.today())
            pay_method = r3.selectbox("طريقة الدفع", PAY_METHODS)

            r4, r5, r6 = st.columns(3)
            cust_id = r4.selectbox("العميل", [None] + [r["id"] for r in custs], format_func=lambda x: "عميل نقدي" if x is None else cust_map[x])
            del_id = r5.selectbox("المعقب", [None] + [r["id"] for r in dels], format_func=lambda x: "بدون معقب" if x is None else del_map[x])
            item_name = r6.text_input("اسم الصنف في الفاتورة", value=base_item["name"] if base_item else "")

            r7, r8, r9 = st.columns(3)
            qty = r7.number_input("الكمية", min_value=1.0, value=1.0, step=1.0)
            unit_price = r8.number_input("سعر الوحدة", min_value=0.0, value=float(base_item["price"]) if base_item else 100.0, step=10.0)
            comm_pct = r9.number_input("نسبة المبيعات %", min_value=0.0, max_value=100.0, value=float(base_item["commission_pct"]) if base_item else default_rate, step=1.0)

            r10, r11, r12 = st.columns(3)
            item_disc = r10.number_input("خصم الصنف", min_value=0.0, value=float(base_item["item_discount"]) if base_item else 0.0, step=5.0)
            follow_disc = r11.number_input("خصم التعقيب", min_value=0.0, value=float(base_item["follow_discount"]) if base_item else 0.0, step=5.0)
            post_jv = r12.checkbox("ترحيل إلى اليومية تلقائيًا", value=True)

            notes = st.text_input("ملاحظات الفاتورة")
            if st.form_submit_button("إصدار الفاتورة وترحيلها", type="primary"):
                final_name = item_name.strip() or "خدمة عامة"
                gross = qty * unit_price
                net = max(0.0, gross - item_disc - follow_disc)
                comm_amt = round(net * (comm_pct / 100.0), 2)

                conn.execute(
                    """INSERT INTO invoices
                       (invoice_no, inv_date, customer_id, delegate_id, item_id, item_name, qty, unit_price,
                        item_discount, follow_discount, commission_pct, commission_amount, net_total, pay_method, posted_to_jv, notes)
                       VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                    (inv_no, inv_date.isoformat(), cust_id, del_id, selected_item_id, final_name, qty, unit_price, item_disc, follow_disc, comm_pct, comm_amt, net, pay_method, int(post_jv), notes),
                )
                if post_jv:
                    dr_acc = METHOD_TO_ACC[pay_method]
                    post_journal(conn, f"قيد-{inv_no}", inv_date.isoformat(), "فاتورة مبيعات", inv_no, dr_acc, "4101", net, f"فاتورة {inv_no} - {final_name} ({pay_method})")
                    if follow_disc > 0:
                        post_journal(conn, f"قيد-خصم-{inv_no}", inv_date.isoformat(), "خصم تعقيب", inv_no, "5101", dr_acc, follow_disc, f"خصم تعقيب فاتورة {inv_no}")
                    if comm_amt > 0:
                        post_journal(conn, f"قيد-عمولة-{inv_no}", inv_date.isoformat(), "نسبة مبيعات", inv_no, "5101", "2101", comm_amt, f"نسبة مبيعات {comm_pct}% فاتورة {inv_no}")
                conn.commit()
                st.success(f"تم إصدار الفاتورة {inv_no} بصافي {net:,.2f} {CURRENCY}")
                st.rerun()

        invs = conn.execute("SELECT * FROM invoices ORDER BY id DESC").fetchall()
        if invs:
            st.dataframe(
                pd.DataFrame(
                    [
                        {
                            "رقم الفاتورة": r["invoice_no"],
                            "التاريخ": r["inv_date"],
                            "العميل": cust_map.get(r["customer_id"], "عميل نقدي"),
                            "المعقب": del_map.get(r["delegate_id"], "بدون معقب"),
                            "الصنف": r["item_name"],
                            "الكمية": r["qty"],
                            "السعر": r["unit_price"],
                            "خصم الصنف": r["item_discount"],
                            "خصم التعقيب": r["follow_discount"],
                            "نسبة %": r["commission_pct"],
                            "الصافي": r["net_total"],
                            "الدفع": r["pay_method"],
                        }
                        for r in invs
                    ]
                ),
                use_container_width=True,
                hide_index=True,
            )
            sel_no = st.selectbox("اختر فاتورة للطباعة", [r["invoice_no"] for r in invs])
            sel_inv = next(r for r in invs if r["invoice_no"] == sel_no)
            render_printable_invoice(sel_inv, cust_map.get(sel_inv["customer_id"], "عميل نقدي"), del_map.get(sel_inv["delegate_id"], "بدون معقب"))

    elif page == "كرت الصنف والخصومات":
        st.subheader("كرت الصنف (إضافة / تعديل / حذف / خصم / خصم تعقيب)")
        with st.form("item_add_form"):
            c1, c2, c3 = st.columns(3)
            code = c1.text_input("رمز الصنف", value=f"SRV-{datetime.now().strftime('%H%M%S')}")
            name = c2.text_input("اسم الخدمة / الصنف")
            price = c3.number_input("السعر", min_value=0.0, value=150.0, step=10.0)
            c4, c5, c6 = st.columns(3)
            item_disc = c4.number_input("خصم الصنف", min_value=0.0, value=0.0, step=5.0)
            follow_disc = c5.number_input("خصم التعقيب", min_value=0.0, value=0.0, step=5.0)
            comm_pct = c6.number_input("نسبة المبيعات %", min_value=0.0, max_value=100.0, value=40.0, step=1.0)
            if st.form_submit_button("إضافة صنف للكرت", type="primary") and name.strip():
                conn.execute(
                    "INSERT OR REPLACE INTO items (code, name, price, item_discount, follow_discount, commission_pct) VALUES (?,?,?,?,?,?)",
                    (code.strip(), name.strip(), price, item_disc, follow_disc, comm_pct),
                )
                conn.commit()
                st.success("تم حفظ الصنف.")
                st.rerun()

        if items:
            st.dataframe(
                pd.DataFrame(
                    [{"الرمز": r["code"], "الصنف": r["name"], "السعر": r["price"], "خصم الصنف": r["item_discount"], "خصم التعقيب": r["follow_discount"], "نسبة المبيعات %": r["commission_pct"]} for r in items]
                ),
                use_container_width=True,
                hide_index=True,
            )
            sel_id = st.selectbox("تعديل أو حذف صنف", [r["id"] for r in items], format_func=lambda i: next(f"{r['code']} - {r['name']}" for r in items if r["id"] == i))
            rec = next(r for r in items if r["id"] == sel_id)
            with st.form("item_edit_form"):
                e1, e2, e3 = st.columns(3)
                e_name = e1.text_input("اسم الصنف", value=rec["name"])
                e_price = e2.number_input("السعر", value=float(rec["price"]), min_value=0.0)
                e_comm = e3.number_input("نسبة المبيعات %", value=float(rec["commission_pct"]), min_value=0.0, max_value=100.0)
                e4, e5 = st.columns(2)
                e_idisc = e4.number_input("خصم الصنف", value=float(rec["item_discount"]), min_value=0.0)
                e_fdisc = e5.number_input("خصم التعقيب", value=float(rec["follow_discount"]), min_value=0.0)
                s1, s2 = st.columns(2)
                if s1.form_submit_button("حفظ التعديلات"):
                    conn.execute("UPDATE items SET name=?, price=?, item_discount=?, follow_discount=?, commission_pct=? WHERE id=?", (e_name, e_price, e_idisc, e_fdisc, e_comm, sel_id))
                    conn.commit()
                    st.rerun()
                if s2.form_submit_button("حذف الصنف"):
                    conn.execute("DELETE FROM items WHERE id=?", (sel_id,))
                    conn.commit()
                    st.rerun()

    elif page == "نسب المبيعات (40%)":
        st.subheader("إدارة نسب المبيعات (إضافة / تعديل / حذف)")
        with st.form("rate_add_form"):
            r1, r2 = st.columns(2)
            label = r1.text_input("مسمى النسبة", value="نسبة المبيعات")
            rate = r2.number_input("النسبة %", min_value=0.0, max_value=100.0, value=40.0, step=1.0)
            if st.form_submit_button("إضافة نسبة", type="primary") and label.strip():
                conn.execute("INSERT INTO sales_commissions (label, rate_pct, active) VALUES (?,?,1)", (label.strip(), rate))
                conn.commit()
                st.rerun()
        rates = conn.execute("SELECT * FROM sales_commissions ORDER BY id DESC").fetchall()
        if rates:
            st.dataframe(pd.DataFrame([{"المسمى": r["label"], "النسبة %": r["rate_pct"]} for r in rates]), use_container_width=True, hide_index=True)
            rid = st.selectbox("اختر نسبة للتعديل أو الحذف", [r["id"] for r in rates], format_func=lambda i: next(f"{r['label']} ({r['rate_pct']}%)" for r in rates if r["id"] == i))
            rec = next(r for r in rates if r["id"] == rid)
            with st.form("rate_edit_form"):
                n_lbl = st.text_input("المسمى", value=rec["label"])
                n_rate = st.number_input("القيمة %", value=float(rec["rate_pct"]), min_value=0.0, max_value=100.0)
                c1, c2 = st.columns(2)
                if c1.form_submit_button("تحديث النسبة"):
                    conn.execute("UPDATE sales_commissions SET label=?, rate_pct=? WHERE id=?", (n_lbl, n_rate, rid))
                    conn.commit()
                    st.rerun()
                if c2.form_submit_button("حذف النسبة"):
                    conn.execute("DELETE FROM sales_commissions WHERE id=?", (rid,))
                    conn.commit()
                    st.rerun()

    elif page == "المعقبون":
        st.subheader("إدارة المعقبين (إضافة / تعديل / حذف)")
        with st.form("del_add_form"):
            d1, d2, d3 = st.columns(3)
            name = d1.text_input("اسم المعقب")
            phone = d2.text_input("الجوال")
            spec = d3.text_input("التخصص / الجهة")
            if st.form_submit_button("إضافة معقب", type="primary") and name.strip():
                conn.execute("INSERT INTO delegates (name, phone, specialty) VALUES (?,?,?)", (name.strip(), phone, spec))
                conn.commit()
                st.success("تمت إضافة المعقب.")
                st.rerun()
        if dels:
            st.dataframe(pd.DataFrame([{"الاسم": r["name"], "الجوال": r["phone"], "التخصص": r["specialty"]} for r in dels]), use_container_width=True, hide_index=True)
            did = st.selectbox("اختر معقبًا", [r["id"] for r in dels], format_func=lambda i: next(r["name"] for r in dels if r["id"] == i))
            rec = next(r for r in dels if r["id"] == did)
            with st.form("del_edit_form"):
                n1, n2, n3 = st.columns(3)
                n_name = n1.text_input("الاسم", value=rec["name"])
                n_phone = n2.text_input("الجوال", value=rec["phone"])
                n_spec = n3.text_input("التخصص", value=rec["specialty"])
                c1, c2 = st.columns(2)
                if c1.form_submit_button("حفظ التعديل"):
                    conn.execute("UPDATE delegates SET name=?, phone=?, specialty=? WHERE id=?", (n_name, n_phone, n_spec, did))
                    conn.commit()
                    st.rerun()
                if c2.form_submit_button("حذف المعقب"):
                    conn.execute("DELETE FROM delegates WHERE id=?", (did,))
                    conn.commit()
                    st.rerun()

    elif page == "العملاء":
        st.subheader("إدارة العملاء (إضافة / تعديل / حذف)")
        with st.form("cust_add_form"):
            c1, c2, c3 = st.columns(3)
            name = c1.text_input("اسم العميل")
            phone = c2.text_input("الجوال")
            tax_no = c3.text_input("الرقم الضريبي / الهوية")
            if st.form_submit_button("إضافة عميل", type="primary") and name.strip():
                conn.execute("INSERT INTO customers (name, phone, tax_no) VALUES (?,?,?)", (name.strip(), phone, tax_no))
                conn.commit()
                st.success("تمت إضافة العميل.")
                st.rerun()
        if custs:
            st.dataframe(pd.DataFrame([{"الاسم": r["name"], "الجوال": r["phone"], "الرقم الضريبي/الهوية": r["tax_no"]} for r in custs]), use_container_width=True, hide_index=True)
            cid = st.selectbox("اختر عميلًا", [r["id"] for r in custs], format_func=lambda i: next(r["name"] for r in custs if r["id"] == i))
            rec = next(r for r in custs if r["id"] == cid)
            with st.form("cust_edit_form"):
                n1, n2, n3 = st.columns(3)
                n_name = n1.text_input("الاسم", value=rec["name"])
                n_phone = n2.text_input("الجوال", value=rec["phone"])
                n_tax = n3.text_input("الرقم الضريبي/الهوية", value=rec["tax_no"])
                c1, c2 = st.columns(2)
                if c1.form_submit_button("حفظ التعديل"):
                    conn.execute("UPDATE customers SET name=?, phone=?, tax_no=? WHERE id=?", (n_name, n_phone, n_tax, cid))
                    conn.commit()
                    st.rerun()
                if c2.form_submit_button("حذف العميل"):
                    conn.execute("DELETE FROM customers WHERE id=?", (cid,))
                    conn.commit()
                    st.rerun()

    elif page == "سندات قبض وصرف":
        st.subheader("سندات القبض والصرف")
        accs_all = conn.execute("SELECT code, name FROM accounts ORDER BY code").fetchall()
        acc_names = {r["code"]: f"{r['code']} - {r['name']}" for r in accs_all}
        with st.form("voucher_form"):
            v1, v2, v3 = st.columns(3)
            v_no = v1.text_input("رقم السند", value=f"سند-{datetime.now().strftime('%Y%m%d-%H%M%S')}")
            kind = v2.selectbox("نوع السند", ["قبض", "صرف"])
            v_date = v3.date_input("التاريخ", value=date.today())
            v4, v5, v6 = st.columns(3)
            party = v4.text_input("الطرف (عميل / معقب / جهة)")
            acc_code = v5.selectbox("الخزينة", ["1101", "1102", "1103"], format_func=lambda c: {"1101": "الصندوق", "1102": "البنك", "1103": "الشبكة"}[c])
            offset_code = v6.selectbox("الحساب المقابل", [r["code"] for r in accs_all], format_func=lambda c: acc_names[c])
            amt = st.number_input("المبلغ", min_value=0.0, step=10.0)
            notes = st.text_input("البيان")
            if st.form_submit_button("ترحيل السند", type="primary") and amt > 0:
                conn.execute("INSERT INTO vouchers (voucher_no, kind, v_date, party, acc_code, offset_code, amount, notes, posted) VALUES (?,?,?,?,?,?,?,?,1)", (v_no, kind, v_date.isoformat(), party, acc_code, offset_code, amt, notes))
                dr, cr = (acc_code, offset_code) if kind == "قبض" else (offset_code, acc_code)
                post_journal(conn, f"قيد-{v_no}", v_date.isoformat(), f"سند {kind}", v_no, dr, cr, amt, f"سند {kind} {v_no} - {party}")
                conn.commit()
                st.success("تم ترحيل السند.")
                st.rerun()
        vrows = conn.execute("SELECT * FROM vouchers ORDER BY id DESC").fetchall()
        if vrows:
            st.dataframe(pd.DataFrame([{"رقم السند": r["voucher_no"], "النوع": r["kind"], "التاريخ": r["v_date"], "الطرف": r["party"], "المبلغ": r["amount"], "البيان": r["notes"]} for r in vrows]), use_container_width=True, hide_index=True)

    elif page == "شجرة الحسابات واليومية":
        st.subheader("شجرة الحسابات")
        accs = conn.execute("SELECT * FROM accounts ORDER BY code").fetchall()
        st.dataframe(
            pd.DataFrame([{"الرمز": r["code"], "الحساب": r["name"], "النوع": r["acc_type"], "الطبيعة": r["bal_type"], "الرصيد الحالي": round(bals.get(r["code"], 0.0), 2)} for r in accs]),
            use_container_width=True,
            hide_index=True,
        )
        st.subheader("قيود اليومية")
        jvs = conn.execute("SELECT * FROM journal_entries ORDER BY id DESC").fetchall()
        if jvs:
            st.dataframe(pd.DataFrame([{"رقم القيد": r["jv_no"], "التاريخ": r["j_date"], "المرجع": r["ref_type"], "مدين": r["debit_code"], "دائن": r["credit_code"], "المبلغ": r["amount"], "البيان": r["description"]} for r in jvs]), use_container_width=True, hide_index=True)

    elif page == "التقارير والمبيعات بتاريخ":
        st.subheader("تقرير المبيعات بتاريخ")
        d1, d2, d3 = st.columns(3)
        from_d = d1.date_input("من تاريخ", value=date.today().replace(day=1))
        to_d = d2.date_input("إلى تاريخ", value=date.today())
        pay_filter = d3.multiselect("طرق الدفع", PAY_METHODS, default=PAY_METHODS)
        rows = conn.execute("SELECT * FROM invoices WHERE inv_date BETWEEN ? AND ? ORDER BY id DESC", (from_d.isoformat(), to_d.isoformat())).fetchall()
        filtered = [r for r in rows if r["pay_method"] in pay_filter]
        if filtered:
            df = pd.DataFrame([{"رقم الفاتورة": r["invoice_no"], "التاريخ": r["inv_date"], "العميل": cust_map.get(r["customer_id"], "عميل نقدي"), "المعقب": del_map.get(r["delegate_id"], "بدون معقب"), "الصنف": r["item_name"], "الدفع": r["pay_method"], "الصافي": r["net_total"], "نسبة المبيعات": r["commission_amount"]} for r in filtered])
            m1, m2, m3 = st.columns(3)
            m1.metric("إجمالي المبيعات الصافية", f"{df['الصافي'].sum():,.2f} {CURRENCY}")
            m2.metric("إجمالي نسب المبيعات", f"{df['نسبة المبيعات'].sum():,.2f} {CURRENCY}")
            m3.metric("عدد الفواتير", len(df))
            st.dataframe(df, use_container_width=True, hide_index=True)
            st.download_button("تصدير التقرير CSV", df.to_csv(index=False).encode("utf-8-sig"), "تقرير_المبيعات.csv", "text/csv")
        else:
            st.info("لا توجد فواتير ضمن الفترة المحددة.")

    elif page == "النسخ الاحتياطي":
        st.subheader("النسخ الاحتياطي")
        st.caption(f"المسار الحالي: {DB_PATH}")
        if st.button("أخذ نسخة احتياطية الآن", type="primary"):
            out = run_backup(conn, force=True)
            if out:
                st.success(f"تم الحفظ: {out.name}")
                st.download_button("تنزيل النسخة", out.read_bytes(), out.name, "application/octet-stream")


if __name__ == "__main__":
    main()
