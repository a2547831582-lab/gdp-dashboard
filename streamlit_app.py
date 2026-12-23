import base64
import hashlib
import hmac
import html
import os
import secrets
import sqlite3
from datetime import date

import pandas as pd
import streamlit as st
import streamlit.components.v1 as components

st.set_page_config(
    page_title="مكتب وسام نظم التميز للخدمات العامة",
    page_icon="🏛️",
    layout="wide",
    initial_sidebar_state="expanded",
)

DB_PATH = os.environ.get("WISSAM_DB_PATH", "/tmp/wissam_services_v2.db")
CURRENCY = "ر.س"

PAY_LABELS = {
    "pos": "شبكة",
    "cash": "كاش",
    "credit": "آجل",
    "transfer": "تحويل",
}
PAY_DR_ACC = {
    "pos": "1103",
    "cash": "1101",
    "credit": "1201",
    "transfer": "1102",
}
KIND_LABELS = {"receipt": "سند قبض", "payment": "سند صرف"}

KINGDOM_TOWER_BANNER_SVG = """<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 1400 220' preserveAspectRatio='xMidYMax slice'>
  <defs>
    <linearGradient id='bgSky' x1='0' y1='0' x2='1' y2='0'>
      <stop offset='0%' stop-color='#2E1065'/>
      <stop offset='50%' stop-color='#4C1D95'/>
      <stop offset='100%' stop-color='#6D28D9'/>
    </linearGradient>
    <linearGradient id='towerFill' x1='0' y1='0' x2='0' y2='1'>
      <stop offset='0%' stop-color='#F5F3FF' stop-opacity='0.95'/>
      <stop offset='100%' stop-color='#A78BFA' stop-opacity='0.55'/>
    </linearGradient>
    <linearGradient id='goldRim' x1='0' y1='0' x2='1' y2='0'>
      <stop offset='0%' stop-color='#EAB308' stop-opacity='0.15'/>
      <stop offset='50%' stop-color='#FDE047' stop-opacity='0.95'/>
      <stop offset='100%' stop-color='#EAB308' stop-opacity='0.15'/>
    </linearGradient>
  </defs>
  <rect width='1400' height='220' fill='url(#bgSky)'/>
  <g fill='#DDD6FE' fill-opacity='0.18'>
    <rect x='110' y='138' width='56' height='82' rx='3'/>
    <rect x='180' y='115' width='68' height='105' rx='3'/>
    <rect x='1082' y='108' width='72' height='112' rx='3'/>
    <rect x='1168' y='145' width='58' height='75' rx='3'/>
  </g>
  <g fill='url(#towerFill)' stroke='url(#goldRim)' stroke-width='2'>
    <path d='M632 220 L656 155 L678 92 L693 34 L700 4 L707 34 L722 92 L744 155 L768 220 Z'/>
  </g>
  <line x1='0' y1='218' x2='1400' y2='218' stroke='url(#goldRim)' stroke-width='2.5'/>
</svg>"""
KINGDOM_TOWER_BANNER_URI = "data:image/svg+xml;base64," + base64.b64encode(
    KINGDOM_TOWER_BANNER_SVG.encode("utf-8")
).decode("ascii")

COA_SEED = [
    ("1101", "الصندوق الرئيسي", "أصول", "مدين", 0.0),
    ("1102", "البنك الرئيسي", "أصول", "مدين", 0.0),
    ("1103", "الشبكة / نقاط البيع", "أصول", "مدين", 0.0),
    ("1201", "ذمم العملاء", "أصول", "مدين", 0.0),
    ("2102", "مستحقات المعقبين", "خصوم", "دائن", 0.0),
    ("2103", "مستحقات نسبة الموظف", "خصوم", "دائن", 0.0),
    ("4101", "إيرادات الخدمات", "إيرادات", "دائن", 0.0),
    ("5101", "مصروفات رواتب وعمولات", "مصروفات", "مدين", 0.0),
    ("5102", "مصروفات تشغيل وإيجار", "مصروفات", "مدين", 0.0),
    ("5103", "خصم / مصروف التعقيب", "مصروفات", "مدين", 0.0),
]

ITEMS_SEED = [
    ("أُجور / أذر", "أُجور / أذر", 350.0, "إصدار وتحديث أُجور / أذر"),
    ("إقامة عامل", "جوازات", 650.0, "تجديد أو إصدار إقامة"),
    ("نقل كفالة", "قوى / عمالة", 1200.0, "نقل خدمات منشأة"),
    ("سجل تجاري", "تجارة", 500.0, "إصدار أو تجديد سجل"),
]

AGENTS_SEED = [
    ("بدون معقب", "", 0.0, "معقب افتراضي"),
    ("معقب الجوازات", "0500000011", 100.0, "متابعة المعاملات الحكومية"),
]


def hash_pw(pw: str, salt: str | None = None) -> str:
    salt = salt or secrets.token_hex(8)
    dk = hashlib.pbkdf2_hmac("sha256", pw.encode("utf-8"), salt.encode("utf-8"), 150_000)
    return f"{salt}${dk.hex()}"


def verify_pw(pw: str, stored: str) -> bool:
    if "$" not in stored:
        return hmac.compare_digest(pw, stored)
    salt, digest = stored.split("$", 1)
    cand = hashlib.pbkdf2_hmac("sha256", pw.encode("utf-8"), salt.encode("utf-8"), 150_000).hex()
    return hmac.compare_digest(cand, digest)


@st.cache_resource
def get_conn(db_path: str) -> sqlite3.Connection:
    os.makedirs(os.path.dirname(db_path) or ".", exist_ok=True)
    conn = sqlite3.connect(db_path, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn


def ensure_columns(conn: sqlite3.Connection, table: str, cols_sql: dict[str, str]) -> None:
    info = conn.execute(f"PRAGMA table_info({table})").fetchall()
    if not info:
        return
    existing = {r["name"] for r in info}
    for col, typedef in cols_sql.items():
        if col not in existing:
            conn.execute(f"ALTER TABLE {table} ADD COLUMN {col} {typedef}")


def init_db(conn: sqlite3.Connection) -> None:
    cur = conn.cursor()
    cur.executescript(
        """
        CREATE TABLE IF NOT EXISTS org_settings (
            id INTEGER PRIMARY KEY CHECK (id = 1),
            name TEXT NOT NULL,
            cr_number TEXT NOT NULL,
            phone TEXT NOT NULL,
            address TEXT NOT NULL,
            mgmt_report_token TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            role TEXT NOT NULL,
            active INTEGER NOT NULL DEFAULT 1
        );
        CREATE TABLE IF NOT EXISTS accounts (
            code TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            acc_type TEXT NOT NULL,
            bal_type TEXT NOT NULL,
            opening_bal REAL NOT NULL DEFAULT 0.0
        );
        CREATE TABLE IF NOT EXISTS service_cards (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT UNIQUE NOT NULL,
            category TEXT NOT NULL DEFAULT 'عام',
            default_price REAL NOT NULL DEFAULT 0.0,
            notes TEXT DEFAULT ''
        );
        CREATE TABLE IF NOT EXISTS agents (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT UNIQUE NOT NULL,
            phone TEXT DEFAULT '',
            default_fee REAL NOT NULL DEFAULT 0.0,
            notes TEXT DEFAULT ''
        );
        CREATE TABLE IF NOT EXISTS sales_invoices (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            invoice_no TEXT UNIQUE NOT NULL,
            inv_date TEXT NOT NULL,
            customer_name TEXT NOT NULL,
            payment_method TEXT NOT NULL DEFAULT 'pos',
            service_name TEXT NOT NULL,
            agent_name TEXT DEFAULT 'بدون معقب',
            tracking_mode TEXT NOT NULL DEFAULT 'تعقب',
            gross_amount REAL NOT NULL DEFAULT 0.0,
            agent_fee REAL NOT NULL DEFAULT 0.0,
            net_sales REAL NOT NULL DEFAULT 0.0,
            emp_pct REAL NOT NULL DEFAULT 40.0,
            emp_deduction REAL NOT NULL DEFAULT 0.0,
            net_after_emp REAL NOT NULL DEFAULT 0.0,
            notes TEXT DEFAULT '',
            created_by TEXT NOT NULL DEFAULT 'admin'
        );
        CREATE TABLE IF NOT EXISTS vouchers (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            voucher_no TEXT UNIQUE NOT NULL,
            kind TEXT NOT NULL,
            v_date TEXT NOT NULL,
            party TEXT NOT NULL,
            amount REAL NOT NULL,
            acc_code TEXT NOT NULL,
            offset_code TEXT NOT NULL,
            description TEXT DEFAULT '',
            created_by TEXT NOT NULL DEFAULT 'admin'
        );
        CREATE TABLE IF NOT EXISTS journal_entries (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            jv_no TEXT UNIQUE NOT NULL,
            j_date TEXT NOT NULL,
            debit_code TEXT NOT NULL,
            credit_code TEXT NOT NULL,
            amount REAL NOT NULL,
            description TEXT DEFAULT '',
            source_type TEXT NOT NULL DEFAULT 'manual',
            source_ref_id INTEGER,
            created_by TEXT NOT NULL DEFAULT 'admin'
        );
        """
    )

    ensure_columns(
        conn,
        "sales_invoices",
        {
            "invoice_no": "TEXT DEFAULT ''",
            "inv_date": "TEXT DEFAULT ''",
            "customer_name": "TEXT DEFAULT ''",
            "payment_method": "TEXT NOT NULL DEFAULT 'pos'",
            "service_name": "TEXT NOT NULL DEFAULT ''",
            "agent_name": "TEXT DEFAULT 'بدون معقب'",
            "tracking_mode": "TEXT NOT NULL DEFAULT 'تعقب'",
            "gross_amount": "REAL NOT NULL DEFAULT 0.0",
            "agent_fee": "REAL NOT NULL DEFAULT 0.0",
            "net_sales": "REAL NOT NULL DEFAULT 0.0",
            "emp_pct": "REAL NOT NULL DEFAULT 40.0",
            "emp_deduction": "REAL NOT NULL DEFAULT 0.0",
            "net_after_emp": "REAL NOT NULL DEFAULT 0.0",
            "notes": "TEXT DEFAULT ''",
            "created_by": "TEXT NOT NULL DEFAULT 'admin'",
        },
    )

    if cur.execute("SELECT COUNT(*) FROM org_settings").fetchone()[0] == 0:
        cur.execute(
            "INSERT INTO org_settings (id,name,cr_number,phone,address,mgmt_report_token) VALUES (1,?,?,?,?,?)",
            ("مكتب وسام نظم التميز للخدمات العامة", "1010998877", "0500000001", "الرياض", secrets.token_urlsafe(12)),
        )
    if cur.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 0:
        cur.executemany(
            "INSERT INTO users (username,password_hash,role,active) VALUES (?,?,?,1)",
            [
                ("wissam_admin", hash_pw("Wissam@12345"), "مدير مكتب وسام"),
                ("wissam_acc", hash_pw("Acc@12345"), "محاسب مكتب وسام"),
            ],
        )
    existing_codes = {r["code"] for r in cur.execute("SELECT code FROM accounts").fetchall()}
    for code, name, acc_type, bal_type, opening_bal in COA_SEED:
        if code not in existing_codes:
            cur.execute("INSERT INTO accounts VALUES (?,?,?,?,?)", (code, name, acc_type, bal_type, opening_bal))
    if cur.execute("SELECT COUNT(*) FROM service_cards").fetchone()[0] == 0:
        cur.executemany("INSERT INTO service_cards (name,category,default_price,notes) VALUES (?,?,?,?)", ITEMS_SEED)
    if cur.execute("SELECT COUNT(*) FROM agents").fetchone()[0] == 0:
        cur.executemany("INSERT INTO agents (name,phone,default_fee,notes) VALUES (?,?,?,?)", AGENTS_SEED)
    conn.commit()


def sync_invoice_entries(conn: sqlite3.Connection, invoice_id: int, username: str) -> None:
    inv = conn.execute("SELECT * FROM sales_invoices WHERE id=?", (int(invoice_id),)).fetchone()
    if not inv:
        return
    conn.execute("DELETE FROM journal_entries WHERE source_type='invoice' AND source_ref_id=?", (int(invoice_id),))
    dr_acc = PAY_DR_ACC.get(str(inv["payment_method"] or "pos"), "1103")
    net_sales = float(inv["net_sales"] or 0.0)
    agent_fee = float(inv["agent_fee"] or 0.0)
    emp_ded = float(inv["emp_deduction"] or 0.0)

    if net_sales > 0:
        conn.execute(
            "INSERT INTO journal_entries (jv_no,j_date,debit_code,credit_code,amount,description,source_type,source_ref_id,created_by) VALUES (?,?,?,?,?,'invoice',?,?)",
            (f"قيد-{inv['invoice_no']}", inv["inv_date"], dr_acc, "4101", net_sales, f"فاتورة {inv['invoice_no']} — {inv['customer_name']} — {inv['service_name']}", int(invoice_id), username),
        )
    if agent_fee > 0 and str(inv["tracking_mode"]) == "تعقب":
        conn.execute(
            "INSERT INTO journal_entries (jv_no,j_date,debit_code,credit_code,amount,description,source_type,source_ref_id,created_by) VALUES (?,?,?,?,?,'invoice',?,?)",
            (f"قيد-معقب-{inv['invoice_no']}", inv["inv_date"], "5103", "2102", agent_fee, f"خصم معقب ({inv['agent_name']}) — فاتورة {inv['invoice_no']}", int(invoice_id), username),
        )
    if emp_ded > 0:
        conn.execute(
            "INSERT INTO journal_entries (jv_no,j_date,debit_code,credit_code,amount,description,source_type,source_ref_id,created_by) VALUES (?,?,?,?,?,'invoice',?,?)",
            (f"قيد-40%-{inv['invoice_no']}", inv["inv_date"], "5101", "2103", emp_ded, f"خصم نسبة 40% من صافي المبيعات — فاتورة {inv['invoice_no']}", int(invoice_id), username),
        )


def compute_balances(conn: sqlite3.Connection) -> dict[str, float]:
    bals = {r["code"]: float(r["opening_bal"]) for r in conn.execute("SELECT code, opening_bal FROM accounts")}
    btype = {r["code"]: r["bal_type"] for r in conn.execute("SELECT code, bal_type FROM accounts")}
    for j in conn.execute("SELECT debit_code, credit_code, amount FROM journal_entries"):
        dr, cr, amt = j["debit_code"], j["credit_code"], float(j["amount"])
        if dr in bals:
            bals[dr] += amt if btype.get(dr) == "مدين" else -amt
        if cr in bals:
            bals[cr] += amt if btype.get(cr) == "دائن" else -amt
    return bals


def apply_style() -> None:
    st.markdown(
        f"""
        <style>
            @import url('https://fonts.googleapis.com/css2?family=Cairo:wght@600;700;800;900&display=swap');
            html, body, [class*="css"] {{
                font-family: 'Cairo', 'Tahoma', sans-serif;
                direction: rtl;
                text-align: right;
                font-variant-numeric: tabular-nums;
            }}
            .stApp {{
                background: linear-gradient(180deg, #F5F3FF 0%, #EDE9FE 55%, #E6E0FA 100%);
                color: #0B1F33;
            }}
            .kingdom-banner {{
                width: 100%;
                height: 112px;
                border-radius: 14px;
                border: 1.5px solid #A78BFA;
                background: url("{KINGDOM_TOWER_BANNER_URI}") center bottom / cover no-repeat;
                margin-bottom: 12px;
            }}
            [data-testid="stSidebar"] {{
                background: linear-gradient(180deg, #3B0764 0%, #4C1D95 52%, #5B21B6 100%);
                border-left: 2px solid #A78BFA;
            }}
            [data-testid="stSidebar"] .stMarkdown, [data-testid="stSidebar"] label, [data-testid="stSidebar"] p {{
                color: #F5F3FF !important;
                font-weight: 800 !important;
            }}
            [data-testid="stSidebar"] .stButton > button {{
                background: #FFFFFF !important;
                color: #2E1065 !important;
                border-radius: 8px !important;
                font-weight: 900 !important;
            }}
            [data-testid="stSidebar"] .stButton > button * {{
                color: #2E1065 !important;
                font-weight: 900 !important;
            }}
            .hdr {{
                width: 100%;
                direction: rtl;
                background: #FFFFFF;
                color: #2E1065;
                padding: 14px 20px;
                border-radius: 14px;
                border: 1.5px solid #A78BFA;
                border-right: 7px solid #6D28D9;
                margin-bottom: 14px;
                display: flex;
                justify-content: space-between;
                align-items: center;
                gap: 14px;
                box-shadow: 0 2px 10px rgba(76, 29, 149, 0.08);
            }}
            .hdr strong {{ font-size: 18px; font-weight: 900; color: #2E1065; }}
            .hdr small {{ font-size: 13px; font-weight: 700; color: #5B21B6; }}
            .card-box {{
                background: #FFFFFF;
                border: 1.5px solid #C4B5FD;
                border-top: 4px solid #6D28D9;
                border-radius: 12px;
                padding: 12px;
                margin-bottom: 8px;
            }}
            .report-sheet {{
                background: #FFFFFF;
                border: 1px solid #DDD6FE;
                border-radius: 12px;
                padding: 14px 16px;
                margin: 8px 0 12px;
                overflow-x: auto;
            }}
            .report-table {{ width: 100%; border-collapse: collapse; font-size: 13px; }}
            .report-table thead th {{ background: #F5F3FF; color: #2E1065; padding: 9px 10px; border-bottom: 2px solid #A78BFA; text-align: right; }}
            .report-table tbody td {{ padding: 8px 10px; border-bottom: 1px solid #EDE9FE; text-align: right; }}
            .report-table tbody tr.total-row td {{ background: #EDE9FE; font-weight: 900; border-top: 2px solid #7C3AED; }}
        </style>
        """,
        unsafe_allow_html=True,
    )


def render_table(df: pd.DataFrame, empty_msg: str = "لا توجد بيانات", show_total: bool = False) -> None:
    if df.empty:
        st.info(empty_msg)
        return
    ths = "".join(f"<th>{html.escape(str(c))}</th>" for c in df.columns)
    trs = ["<tr>" + "".join(f"<td>{html.escape(f'{v:,.2f}' if isinstance(v, float) else str(v))}</td>" for v in r) + "</tr>" for _, r in df.iterrows()]
    tot_html = ""
    if show_total:
        tds = []
        for i, c in enumerate(df.columns):
            if i == 0:
                tds.append("<td>الإجمالي</td>")
            elif pd.api.types.is_numeric_dtype(df[c]) and "%" not in str(c):
                tds.append(f"<td>{float(df[c].sum()):,.2f}</td>")
            else:
                tds.append("<td>—</td>")
        tot_html = f"<tr class='total-row'>{''.join(tds)}</tr>"
    st.markdown(f"<div class='report-sheet'><table class='report-table'><thead><tr>{ths}</tr></thead><tbody>{''.join(trs)}{tot_html}</tbody></table></div>", unsafe_allow_html=True)


def render_print_html(title: str, org_name: str, df: pd.DataFrame, key_suffix: str) -> None:
    if df.empty:
        return
    ths = "".join(f"<th>{html.escape(str(c))}</th>" for c in df.columns)
    trs = "".join("<tr>" + "".join(f"<td>{html.escape(f'{v:,.2f}' if isinstance(v, float) else str(v))}</td>" for v in r) + "</tr>" for _, r in df.iterrows())
    doc = f"""<!DOCTYPE html><html lang="ar" dir="rtl"><head><meta charset="utf-8"/><style>
        body{{font-family:'Cairo',sans-serif;direction:rtl;padding:18px;}}
        table{{width:100%;border-collapse:collapse;font-size:12px;}}
        th,td{{border:1px solid #CBD5E1;padding:6px;text-align:right;}}
        th{{background:#F5F3FF;color:#2E1065;}}
        .sigs{{display:flex;justify-content:space-between;gap:36px;margin-top:32px;text-align:center;}}
        .sig{{flex:1;border-top:1.5px dashed #475569;padding-top:8px;font-weight:800;}}
    </style></head><body><h3>{html.escape(org_name)} — {html.escape(title)}</h3>
    <table><thead><tr>{ths}</tr></thead><tbody>{trs}</tbody></table>
    <div class="sigs"><div class="sig">توقيع المحاسب</div><div class="sig">توقيع المدير</div></div></body></html>"""
    b64 = base64.b64encode(doc.encode("utf-8")).decode("ascii")
    components.html(
        f"""<div dir="rtl"><button onclick="var w=window.open('','_blank');if(w){{w.document.write(decodeURIComponent(escape(atob('{b64}'))));w.document.close();w.focus();setTimeout(function(){{w.print();}},300);}}"
        style="background:#6D28D9;color:#FFF;border:none;border-radius:8px;padding:8px 18px;font-weight:800;cursor:pointer;font-family:'Cairo',sans-serif;">🖨️ طباعة {html.escape(title)}</button></div>""",
        height=46,
    )
    st.download_button(f"⬇️ تحميل {title}", doc.encode("utf-8"), f"{key_suffix}.html", "text/html", key=f"dl_{key_suffix}")


apply_style()
st.session_state.setdefault("user", None)
st.session_state.setdefault("readonly_mgmt", False)
st.session_state.setdefault("nav_key", "sales")
st.session_state.setdefault("picked_service", "أُجور / أذر")
st.session_state.setdefault("picked_price", 350.0)

conn = get_conn(DB_PATH)
init_db(conn)
org = conn.execute("SELECT * FROM org_settings WHERE id=1").fetchone()

qp = st.query_params
token = str(qp.get("report_token", "") or "").strip()
mode = str(qp.get("mode", "") or "").strip().lower()
if token and hmac.compare_digest(token, str(org["mgmt_report_token"] or "")) and mode in {"readonly", "view", "ro", "1", "true"}:
    st.session_state.readonly_mgmt = True
    st.session_state.user = {"username": "mgmt_readonly", "role": "تصفح فقط"}

readonly_mgmt = bool(st.session_state.readonly_mgmt)
if readonly_mgmt:
    st.info("وضع الإدارة: تصفح فقط (غير مسموح بالتعديل أو الإضافة أو الحذف).")
    st.markdown("<style>.stForm button, [data-testid='stFormSubmitButton'] button { display: none !important; }</style>", unsafe_allow_html=True)

if st.session_state.user is None:
    st.markdown('<div class="kingdom-banner"></div>', unsafe_allow_html=True)
    st.info("دخول مكتب وسام: `wissam_admin` / `Wissam@12345` أو `wissam_acc` / `Acc@12345`")
    with st.form("wissam_login"):
        u = st.text_input("اسم المستخدم", value="wissam_admin")
        p = st.text_input("كلمة المرور", value="Wissam@12345", type="password")
        if st.form_submit_button("دخول مكتب وسام", use_container_width=True):
            row = conn.execute("SELECT * FROM users WHERE username=? AND active=1", (u.strip(),)).fetchone()
            if row and verify_pw(p, row["password_hash"]):
                st.session_state.user = dict(row)
                st.session_state.readonly_mgmt = False
                st.rerun()
            else:
                st.error("بيانات الدخول غير صحيحة.")
    st.stop()

user = st.session_state.user
NAV = [
    ("sales", "شاشة المبيعات"),
    ("cards", "كرت الصنف"),
    ("agents", "شاشة المعقب"),
    ("sales_report", "تقرير المبيعات"),
    ("vouchers", "سند قبض / سند صرف"),
    ("accounts", "شجرة الحسابات"),
    ("journals", "القيود اليومية"),
]

with st.sidebar:
    st.markdown(f"<div style='font-weight:900;padding-bottom:8px;border-bottom:1px solid #A78BFA;'>{html.escape(org['name'])}</div>", unsafe_allow_html=True)
    for k, lbl in NAV:
        if st.button(("▸ " if st.session_state.nav_key == k else "") + lbl, key=f"nav_{k}", use_container_width=True):
            st.session_state.nav_key = k
            st.rerun()
    if st.button("تسجيل الخروج", use_container_width=True):
        st.session_state.user = None
        st.session_state.readonly_mgmt = False
        st.rerun()

nav = st.session_state.nav_key if st.session_state.nav_key in {k for k, _ in NAV} else "sales"
bals = compute_balances(conn)
st.markdown(
    f'<div class="hdr"><strong>{html.escape(dict(NAV)[nav])}</strong><small>{html.escape(org["name"])} — {html.escape(os.path.basename(DB_PATH))}</small></div>',
    unsafe_allow_html=True,
)

cards = conn.execute("SELECT * FROM service_cards ORDER BY id ASC").fetchall()
agents = conn.execute("SELECT * FROM agents ORDER BY id ASC").fetchall()
card_map = {c["name"]: float(c["default_price"]) for c in cards}
agent_map = {a["name"]: float(a["default_fee"]) for a in agents}

if nav == "sales":
    if not readonly_mgmt:
        with st.form("sale_create", clear_on_submit=True):
            c1, c2, c3, c4 = st.columns(4)
            next_no = conn.execute("SELECT COALESCE(MAX(id),0)+1 FROM sales_invoices").fetchone()[0]
            inv_no = c1.text_input("رقم الفاتورة", value=f"WS-{next_no:04d}")
            inv_date = c2.date_input("التاريخ", value=date.today())
            customer_name = c3.text_input("اسم العميل")
            pay_method = c4.selectbox("وسيلة الدفع", ["pos", "cash", "credit", "transfer"], format_func=lambda k: PAY_LABELS[k])

            c5, c6, c7 = st.columns(3)
            svc_opts = list(card_map.keys()) or ["أُجور / أذر"]
            service_name = c5.selectbox("الصنف / الخدمة (من القائمة)", svc_opts, index=svc_opts.index(st.session_state.picked_service) if st.session_state.picked_service in svc_opts else 0)
            ag_opts = list(agent_map.keys()) or ["بدون معقب"]
            agent_name = c6.selectbox("المعقب (من القائمة)", ag_opts)
            tracking_mode = c7.selectbox("حالة التعقب", ["تعقب", "من غير تعقيب"])

            c8, c9, c10 = st.columns(3)
            gross_amt = c8.number_input("إجمالي الفاتورة", min_value=0.0, value=float(card_map.get(service_name, st.session_state.picked_price)), step=50.0)
            agent_fee = c9.number_input("سعر المعقب (يُخصم من الإجمالي)", min_value=0.0, value=float(agent_map.get(agent_name, 0.0)), step=25.0)
            notes = c10.text_input("ملاحظات")

            if st.form_submit_button("إضافة وترحيل الفاتورة", use_container_width=True):
                if customer_name.strip() and gross_amt > 0:
                    eff_fee = float(agent_fee) if tracking_mode == "تعقب" else 0.0
                    net_sales = max(0.0, round(float(gross_amt) - eff_fee, 2))
                    emp_ded = round(net_sales * 0.40, 2)
                    net_after_emp = round(net_sales - emp_ded, 2)
                    cur = conn.execute(
                        """INSERT INTO sales_invoices
                           (invoice_no,inv_date,customer_name,payment_method,service_name,agent_name,tracking_mode,
                            gross_amount,agent_fee,net_sales,emp_pct,emp_deduction,net_after_emp,notes,created_by)
                           VALUES (?,?,?,?,?,?,?,?,?,?,40.0,?,?,?,?)""",
                        (inv_no.strip(), inv_date.isoformat(), customer_name.strip(), pay_method, service_name, agent_name, tracking_mode, float(gross_amt), eff_fee, net_sales, emp_ded, net_after_emp, notes.strip(), user["username"]),
                    )
                    sync_invoice_entries(conn, int(cur.lastrowid), user["username"])
                    conn.commit()
                    st.rerun()

    df_inv = pd.read_sql_query("SELECT * FROM sales_invoices ORDER BY id DESC", conn)
    if not df_inv.empty:
        df_view = df_inv[["invoice_no", "inv_date", "customer_name", "payment_method", "service_name", "agent_name", "tracking_mode", "gross_amount", "agent_fee", "net_sales", "emp_deduction", "net_after_emp"]].copy()
        df_view["payment_method"] = df_view["payment_method"].map(lambda k: PAY_LABELS.get(k, k))
        df_view.columns = ["الفاتورة", "التاريخ", "العميل", "الدفع", "الصنف", "المعقب", "التعقب", "الإجمالي", "خصم المعقب", "صافي المبيعات", "خصم 40%", "بعد النسبة"]
        render_table(df_view, "لا توجد فواتير", show_total=True)
        render_print_html("فواتير المبيعات", org["name"], df_view, "wissam_sales")

        if not readonly_mgmt:
            sel_id = st.selectbox("اختر فاتورة للتعديل أو الحذف", df_inv["id"].tolist(), format_func=lambda i: f"{df_inv.loc[df_inv['id']==i,'invoice_no'].iloc[0]} — {df_inv.loc[df_inv['id']==i,'customer_name'].iloc[0]}")
            row = df_inv[df_inv["id"] == sel_id].iloc[0]
            with st.form("sale_edit"):
                e1, e2, e3, e4 = st.columns(4)
                e_cust = e1.text_input("العميل", value=str(row["customer_name"]))
                pm_list = ["pos", "cash", "credit", "transfer"]
                cur_pm = str(row["payment_method"]) if str(row["payment_method"]) in pm_list else "pos"
                e_pay = e2.selectbox("الدفع", pm_list, index=pm_list.index(cur_pm), format_func=lambda k: PAY_LABELS[k])
                e_gross = e3.number_input("الإجمالي", min_value=0.0, value=float(row["gross_amount"]), step=50.0)
                e_fee = e4.number_input("سعر المعقب", min_value=0.0, value=float(row["agent_fee"]), step=25.0)
                if st.form_submit_button("حفظ التعديل"):
                    eff_fee = float(e_fee) if str(row["tracking_mode"]) == "تعقب" else 0.0
                    net_sales = max(0.0, round(float(e_gross) - eff_fee, 2))
                    emp_ded = round(net_sales * 0.40, 2)
                    net_after_emp = round(net_sales - emp_ded, 2)
                    conn.execute(
                        "UPDATE sales_invoices SET customer_name=?,payment_method=?,gross_amount=?,agent_fee=?,net_sales=?,emp_deduction=?,net_after_emp=? WHERE id=?",
                        (e_cust.strip(), e_pay, float(e_gross), eff_fee, net_sales, emp_ded, net_after_emp, int(sel_id)),
                    )
                    sync_invoice_entries(conn, int(sel_id), user["username"])
                    conn.commit()
                    st.rerun()
            if st.button("حذف الفاتورة المحددة", type="primary"):
                conn.execute("DELETE FROM journal_entries WHERE source_type='invoice' AND source_ref_id=?", (int(sel_id),))
                conn.execute("DELETE FROM sales_invoices WHERE id=?", (int(sel_id),))
                conn.commit()
                st.rerun()

elif nav == "cards":
    if cards:
        cols = st.columns(min(4, len(cards)))
        for i, c in enumerate(cards):
            with cols[i % len(cols)]:
                st.markdown(f"<div class='card-box'><b>{html.escape(c['name'])}</b><br/><small>{html.escape(c['category'])}</small><br/><b>{float(c['default_price']):,.2f} {CURRENCY}</b></div>", unsafe_allow_html=True)
                if not readonly_mgmt and st.button(f"اختيار للفاتورة: {c['name']}", key=f"pick_{c['id']}", use_container_width=True):
                    st.session_state.picked_service = str(c["name"])
                    st.session_state.picked_price = float(c["default_price"])
                    st.session_state.nav_key = "sales"
                    st.rerun()
    df_c = pd.read_sql_query("SELECT id, name AS 'الصنف', category AS 'التصنيف', default_price AS 'السعر', notes AS 'ملاحظات' FROM service_cards ORDER BY id", conn)
    render_table(df_c, "لا توجد أصناف")
    render_print_html("كرت الأصناف", org["name"], df_c, "wissam_cards")
    if not readonly_mgmt:
        with st.form("card_add", clear_on_submit=True):
            a1, a2, a3 = st.columns(3)
            n = a1.text_input("اسم الصنف")
            cat = a2.selectbox("التصنيف", ["أُجور / أذر", "جوازات", "قوى / عمالة", "تجارة", "عام"])
            pr = a3.number_input("السعر الافتراضي", min_value=0.0, step=50.0)
            if st.form_submit_button("إضافة كرت صنف") and n.strip():
                conn.execute("INSERT OR IGNORE INTO service_cards (name,category,default_price) VALUES (?,?,?)", (n.strip(), cat, float(pr)))
                conn.commit()
                st.rerun()
        if not df_c.empty:
            cid = st.selectbox("تعديل/حذف صنف", df_c["id"].tolist(), format_func=lambda i: df_c.loc[df_c["id"] == i, "الصنف"].iloc[0])
            cr = df_c[df_c["id"] == cid].iloc[0]
            with st.form("card_edit"):
                e1, e2 = st.columns(2)
                en = e1.text_input("الاسم", value=str(cr["الصنف"]))
                ep = e2.number_input("السعر", min_value=0.0, value=float(cr["السعر"]), step=50.0)
                if st.form_submit_button("تعديل الصنف"):
                    conn.execute("UPDATE service_cards SET name=?, default_price=? WHERE id=?", (en.strip(), float(ep), int(cid)))
                    conn.commit()
                    st.rerun()
            if st.button("حذف الصنف", type="primary"):
                conn.execute("DELETE FROM service_cards WHERE id=?", (int(cid),))
                conn.commit()
                st.rerun()

elif nav == "agents":
    df_ag = pd.read_sql_query("SELECT id, name AS 'المعقب', phone AS 'الجوال', default_fee AS 'السعر الافتراضي', notes AS 'ملاحظات' FROM agents ORDER BY id", conn)
    render_table(df_ag, "لا يوجد معقبون")
    render_print_html("قائمة المعقبين", org["name"], df_ag, "wissam_agents")
    if not readonly_mgmt:
        with st.form("ag_add", clear_on_submit=True):
            a1, a2, a3 = st.columns(3)
            n = a1.text_input("اسم المعقب")
            ph = a2.text_input("الجوال")
            fee = a3.number_input("السعر الافتراضي", min_value=0.0, step=25.0)
            if st.form_submit_button("إضافة معقب") and n.strip():
                conn.execute("INSERT OR IGNORE INTO agents (name,phone,default_fee) VALUES (?,?,?)", (n.strip(), ph.strip(), float(fee)))
                conn.commit()
                st.rerun()
        if not df_ag.empty:
            aid = st.selectbox("تعديل/حذف معقب", df_ag["id"].tolist(), format_func=lambda i: df_ag.loc[df_ag["id"] == i, "المعقب"].iloc[0])
            ar = df_ag[df_ag["id"] == aid].iloc[0]
            with st.form("ag_edit"):
                e1, e2, e3 = st.columns(3)
                en = e1.text_input("الاسم", value=str(ar["المعقب"]))
                eph = e2.text_input("الجوال", value=str(ar["الجوال"]))
                efee = e3.number_input("السعر", min_value=0.0, value=float(ar["السعر الافتراضي"]), step=25.0)
                if st.form_submit_button("تعديل المعقب"):
                    conn.execute("UPDATE agents SET name=?, phone=?, default_fee=? WHERE id=?", (en.strip(), eph.strip(), float(efee), int(aid)))
                    conn.commit()
                    st.rerun()
            if st.button("حذف المعقب", type="primary"):
                conn.execute("DELETE FROM agents WHERE id=?", (int(aid),))
                conn.commit()
                st.rerun()

elif nav == "sales_report":
    f1, f2 = st.columns(2)
    d1 = f1.date_input("من تاريخ", value=date.today().replace(day=1))
    d2 = f2.date_input("إلى تاريخ", value=date.today())
    df_r = pd.read_sql_query(
        """SELECT invoice_no AS 'الفاتورة', inv_date AS 'التاريخ', customer_name AS 'العميل',
                  payment_method AS 'الدفع', service_name AS 'الصنف', agent_name AS 'المعقب',
                  tracking_mode AS 'التعقب', gross_amount AS 'الإجمالي', agent_fee AS 'خصم المعقب',
                  net_sales AS 'صافي المبيعات', emp_deduction AS 'خصم 40%', net_after_emp AS 'بعد النسبة'
           FROM sales_invoices WHERE inv_date BETWEEN ? AND ? ORDER BY inv_date DESC, id DESC""",
        conn,
        params=(d1.isoformat(), d2.isoformat()),
    )
    if not df_r.empty:
        df_r["الدفع"] = df_r["الدفع"].map(lambda k: PAY_LABELS.get(k, k))
    render_table(df_r, "لا توجد مبيعات في هذا النطاق", show_total=True)
    render_print_html("تقرير المبيعات", org["name"], df_r, "wissam_report")

elif nav == "vouchers":
    accs = conn.execute("SELECT code, name FROM accounts ORDER BY code").fetchall()
    acc_opts = {f"{a['code']} - {a['name']}": a["code"] for a in accs}
    if not readonly_mgmt:
        with st.form("v_form", clear_on_submit=True):
            c1, c2, c3, c4 = st.columns(4)
            kind = c1.selectbox("النوع", ["receipt", "payment"], format_func=lambda k: KIND_LABELS[k])
            v_no = c2.text_input("رقم السند", value=f"V-{conn.execute('SELECT COALESCE(MAX(id),0)+1 FROM vouchers').fetchone()[0]:04d}")
            party = c3.text_input("الطرف")
            amt = c4.number_input("المبلغ", min_value=0.0, step=100.0)
            c5, c6 = st.columns(2)
            a_code = acc_opts[c5.selectbox("الحساب", list(acc_opts.keys()))]
            o_code = acc_opts[c6.selectbox("الحساب المقابل", list(acc_opts.keys()), index=min(6, len(acc_opts) - 1))]
            if st.form_submit_button("حفظ وترحيل السند") and amt > 0 and party.strip():
                cur = conn.execute("INSERT INTO vouchers (voucher_no,kind,v_date,party,amount,acc_code,offset_code,created_by) VALUES (?,?,?,?,?,?,?,?)", (v_no.strip(), kind, date.today().isoformat(), party.strip(), float(amt), a_code, o_code, user["username"]))
                vid = int(cur.lastrowid)
                dr, cr = (a_code, o_code) if kind == "receipt" else (o_code, a_code)
                conn.execute("INSERT INTO journal_entries (jv_no,j_date,debit_code,credit_code,amount,description,source_type,source_ref_id,created_by) VALUES (?,?,?,?,?,'voucher',?,?)", (f"قيد-{v_no.strip()}", date.today().isoformat(), dr, cr, float(amt), f"سند {v_no.strip()} — {party.strip()}", vid, user["username"]))
                conn.commit()
                st.rerun()
    df_v = pd.read_sql_query("SELECT voucher_no AS 'الرقم', kind AS 'النوع', v_date AS 'التاريخ', party AS 'الطرف', amount AS 'المبلغ' FROM vouchers ORDER BY id DESC", conn)
    if not df_v.empty:
        df_v["النوع"] = df_v["النوع"].map(lambda k: KIND_LABELS.get(k, k))
    render_table(df_v, "لا توجد سندات", show_total=True)

elif nav == "accounts":
    df_a = pd.read_sql_query("SELECT code AS 'الحساب', name AS 'الاسم', acc_type AS 'النوع', bal_type AS 'الطبيعة' FROM accounts ORDER BY code", conn)
    df_a["الرصيد"] = df_a["الحساب"].map(lambda c: round(bals.get(c, 0.0), 2))
    render_table(df_a, "لا توجد حسابات")

elif nav == "journals":
    df_j = pd.read_sql_query("SELECT jv_no AS 'القيد', j_date AS 'التاريخ', debit_code AS 'مدين', credit_code AS 'دائن', amount AS 'المبلغ', description AS 'البيان' FROM journal_entries ORDER BY id DESC", conn)
    render_table(df_j, "لا توجد قيود", show_total=True)
