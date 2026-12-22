import base64
import hashlib
import hmac
import html
import os
import re
import secrets
import sqlite3
import urllib.parse
from datetime import date

import pandas as pd
import streamlit as st
import streamlit.components.v1 as components

st.set_page_config(
    page_title="منظومة إدارة المكاتب المحاسبية",
    page_icon="🏛️",
    layout="wide",
    initial_sidebar_state="expanded",
)

OFFICES: dict[str, dict[str, str]] = {
    "debt": {
        "key": "debt",
        "label": "مكتب ضمان السداد لتحصيل الديون",
        "short_switch": "مكتب الديون",
        "cr": "1010887766",
        "phone": "0500000000",
        "address": "الرياض",
        "db_env": "SADAD_DB_PATH",
        "default_db": "/tmp/sadad_guarantee_zero.db",
        "has_partners": "1",
    },
    "services": {
        "key": "services",
        "label": "مكتب وسام نظم التميز للخدمات العامة",
        "short_switch": "مكتب الخدمات",
        "cr": "1010998877",
        "phone": "0500000001",
        "address": "الرياض",
        "db_env": "WISSAM_DB_PATH",
        "default_db": "/tmp/wissam_services_zero.db",
        "has_partners": "0",
    },
}

CURRENCY = "ر.س"
KIND_AR = {"receipt": "سند قبض", "payment": "سند صرف"}
PAYMENT_TYPE_AR = {"cash": "كاش", "transfer": "تحويل بنكي", "pos": "شبكة", "credit": "آجل"}

DEFAULT_PARTNERS_SEED = [
    ("متلع سميليل سعود الميزاني المطيري", "", 33.33, 50000.0, 0.0),
    ("سامي علي سويد البديري المطيري", "", 33.33, 50000.0, 0.0),
    ("عبد الله حمد عبد العالي الجش المطيري", "", 33.34, 50000.0, 0.0),
]

BANKS_SEED = [
    ("مصرف الراجحي", "التمويل الشخصي", 0.45, 0.3333, 4000.0, 4.25, 60, 1.0, 5000.0, 2000000.0),
    ("البنك الأهلي السعودي (SNB)", "التمويل الشخصي المرابح", 0.45, 0.3333, 5000.0, 4.45, 60, 1.0, 5000.0, 2500000.0),
    ("بنك الرياض", "التمويل الشخصي", 0.45, 0.3333, 5000.0, 4.65, 60, 1.0, 5000.0, 1500000.0),
    ("مصرف الإنماء", "التمويل الشخصي", 0.45, 0.3333, 4500.0, 4.40, 60, 1.0, 5000.0, 2500000.0),
]

FINANCE_SEED = [
    ("إمكان (Emkan)", "التمويل الشخصي الفوري", 0.45, 0.3333, 4000.0, 7.90, 60, 1.0, 5000.0, 2500000.0),
    ("جيبي للتمويل (Jeby) - كاش", "تمويل كاش فوري", 0.45, 0.3333, 4000.0, 18.00, 36, 1.0, 500.0, 50000.0),
    ("جيبي للتمويل (Jeby) - شخصي", "تمويل شخصي", 0.45, 0.3333, 4000.0, 14.20, 60, 1.0, 3000.0, 300000.0),
]

SERVICES_CATALOG_SEED = [
    ("أُجور / أذر", "أُجور / أذر", 350.0, "إصدار وتحديث أُجور / أذر"),
    ("إقامة عامل", "جوازات", 650.0, "تجديد أو إصدار إقامة"),
    ("نقل كفالة", "قوى / عمالة", 1200.0, "نقل خدمات منشأة"),
    ("سجل تجاري", "تجارة", 500.0, "إصدار أو تجديد سجل"),
    ("تعقيب بلدي", "بلديات", 800.0, "متابعة رخص وموافقات"),
]

COA_SEED = [
    ("1101", "الصندوق الرئيسي", "أصول", "مدين", 0.0),
    ("1102", "البنك الرئيسي", "أصول", "مدين", 0.0),
    ("1103", "الشبكة / نقاط البيع", "أصول", "مدين", 0.0),
    ("1201", "ذمم العملاء", "أصول", "مدين", 0.0),
    ("2101", "التزامات وجهات تمويلية", "خصوم", "دائن", 0.0),
    ("2102", "مستحقات المعقبين", "خصوم", "دائن", 0.0),
    ("2103", "مستحقات نسبة الموظف", "خصوم", "دائن", 0.0),
    ("3100", "رأس المال", "حقوق ملكية", "دائن", 0.0),
    ("3200", "مسحوبات الشركاء", "حقوق ملكية", "مدين", 0.0),
    ("4101", "إيرادات الخدمات والتحصيل", "إيرادات", "دائن", 0.0),
    ("5101", "مصروفات رواتب وعمولات", "مصروفات", "مدين", 0.0),
    ("5102", "مصروفات تشغيل وإيجار", "مصروفات", "مدين", 0.0),
    ("5103", "خصم / مصروف التعقيب", "مصروفات", "مدين", 0.0),
]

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


def normalize_sa_phone(phone: str) -> str:
    digits = re.sub(r"\D+", "", str(phone or ""))
    if not digits:
        return ""
    if digits.startswith("00966"):
        digits = digits[2:]
    elif digits.startswith("05") and len(digits) == 10:
        digits = "966" + digits[1:]
    elif digits.startswith("5") and len(digits) == 9:
        digits = "966" + digits
    return digits


def build_whatsapp_url(phone: str, text: str) -> str:
    clean = normalize_sa_phone(phone)
    enc = urllib.parse.quote(text, safe="")
    return f"https://wa.me/{clean}?text={enc}" if clean else f"https://wa.me/?text={enc}"


def resolve_office_db_path(office_key: str) -> str:
    cfg = OFFICES.get(office_key, OFFICES["services"])
    return os.environ.get(cfg["db_env"], cfg["default_db"])


@st.cache_resource
def get_conn(db_path: str) -> sqlite3.Connection:
    os.makedirs(os.path.dirname(db_path) or ".", exist_ok=True)
    conn = sqlite3.connect(db_path, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn


def ensure_partner_accounts(conn: sqlite3.Connection, partner_id: int, partner_name: str) -> tuple[str, str]:
    cap_code = f"31{int(partner_id):02d}"
    draw_code = f"32{int(partner_id):02d}"
    clean_name = str(partner_name).strip()
    for code, name, bal in [
        (cap_code, f"رأس مال الشريك - {clean_name}", "دائن"),
        (draw_code, f"مسحوبات الشريك - {clean_name}", "مدين"),
    ]:
        if conn.execute("SELECT code FROM accounts WHERE code = ?", (code,)).fetchone():
            conn.execute("UPDATE accounts SET name=?, acc_type='حقوق ملكية', bal_type=? WHERE code=?", (name, bal, code))
        else:
            conn.execute(
                "INSERT INTO accounts (code, name, acc_type, bal_type, opening_bal) VALUES (?, ?, 'حقوق ملكية', ?, 0.0)",
                (code, name, bal),
            )
    conn.execute("UPDATE partners SET capital_acc_code=?, draw_acc_code=? WHERE id=?", (cap_code, draw_code, int(partner_id)))
    return cap_code, draw_code


def sync_partner_capital_journal(conn: sqlite3.Connection, partner_id: int, debit_acc_code: str = "1102", username: str = "system") -> None:
    p = conn.execute("SELECT * FROM partners WHERE id = ?", (int(partner_id),)).fetchone()
    if not p:
        return
    cap = float(p["capital"] or 0.0)
    cap_acc, _ = ensure_partner_accounts(conn, int(partner_id), str(p["name"]))
    jv_no = f"قيد-شريك-{int(partner_id):03d}"
    desc = f"إثبات رأس مال الشريك: {p['name']}"
    existing = conn.execute(
        "SELECT id FROM journal_entries WHERE source_partner_id = ? AND source_type = 'partner_capital'",
        (int(partner_id),),
    ).fetchone()
    if cap > 0:
        if existing:
            conn.execute(
                "UPDATE journal_entries SET debit_code=?, credit_code=?, amount=?, description=?, status='Posted' WHERE id=?",
                (debit_acc_code, cap_acc, cap, desc, int(existing["id"])),
            )
        else:
            conn.execute(
                "INSERT INTO journal_entries (jv_no, j_date, debit_code, credit_code, amount, description, source_type, source_partner_id, status, created_by) VALUES (?,?,?,?,?,'partner_capital',?,'Posted',?)",
                (jv_no, date.today().isoformat(), debit_acc_code, cap_acc, cap, desc, int(partner_id), username),
            )


def init_db(conn: sqlite3.Connection, office_key: str) -> None:
    cfg = OFFICES.get(office_key, OFFICES["services"])
    has_partners = cfg["has_partners"] == "1"
    cur = conn.cursor()
    cur.executescript(
        """
        CREATE TABLE IF NOT EXISTS org_settings (
            id INTEGER PRIMARY KEY CHECK (id = 1), name TEXT NOT NULL, cr_number TEXT NOT NULL,
            phone TEXT NOT NULL, address TEXT NOT NULL, mgmt_report_token TEXT NOT NULL, logo_base64 TEXT DEFAULT ''
        );
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT, username TEXT UNIQUE NOT NULL, password_hash TEXT NOT NULL,
            role TEXT NOT NULL, active INTEGER NOT NULL DEFAULT 1, must_change_pw INTEGER NOT NULL DEFAULT 0
        );
        CREATE TABLE IF NOT EXISTS accounts (
            code TEXT PRIMARY KEY, name TEXT NOT NULL, acc_type TEXT NOT NULL, bal_type TEXT NOT NULL, opening_bal REAL NOT NULL DEFAULT 0.0
        );
        CREATE TABLE IF NOT EXISTS providers (
            id INTEGER PRIMARY KEY AUTOINCREMENT, kind TEXT NOT NULL, name TEXT UNIQUE NOT NULL, product TEXT NOT NULL,
            gov_dbr REAL NOT NULL DEFAULT 0.45, priv_dbr REAL NOT NULL DEFAULT 0.3333, min_salary REAL NOT NULL DEFAULT 4000.0,
            apr REAL NOT NULL DEFAULT 5.0, max_months INTEGER NOT NULL DEFAULT 60, fee_pct REAL NOT NULL DEFAULT 1.0,
            fee_cap REAL NOT NULL DEFAULT 5000.0, max_amount REAL NOT NULL DEFAULT 1000000.0, active INTEGER NOT NULL DEFAULT 1
        );
        CREATE TABLE IF NOT EXISTS customers (
            id INTEGER PRIMARY KEY AUTOINCREMENT, code TEXT UNIQUE NOT NULL, name TEXT NOT NULL, phone TEXT NOT NULL, sector TEXT NOT NULL,
            total_debt REAL NOT NULL DEFAULT 0.0, paid_amount REAL NOT NULL DEFAULT 0.0, entry_date TEXT DEFAULT ''
        );
        CREATE TABLE IF NOT EXISTS service_items (
            id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT UNIQUE NOT NULL, category TEXT NOT NULL DEFAULT 'عام',
            default_price REAL NOT NULL DEFAULT 0.0, notes TEXT DEFAULT '', active INTEGER NOT NULL DEFAULT 1
        );
        CREATE TABLE IF NOT EXISTS sales_invoices (
            id INTEGER PRIMARY KEY AUTOINCREMENT, invoice_no TEXT UNIQUE NOT NULL, inv_date TEXT NOT NULL,
            customer_name TEXT NOT NULL, employee_name TEXT DEFAULT 'موظف المبيعات', service_name TEXT NOT NULL,
            agent_name TEXT DEFAULT '', agent_phone TEXT DEFAULT '', payment_type TEXT NOT NULL DEFAULT 'cash',
            gross_amount REAL NOT NULL DEFAULT 0.0, follow_up_deduction REAL NOT NULL DEFAULT 0.0,
            net_amount REAL NOT NULL DEFAULT 0.0, emp_pct REAL NOT NULL DEFAULT 40.0,
            emp_commission REAL NOT NULL DEFAULT 0.0, emp_withdrawn REAL NOT NULL DEFAULT 0.0,
            notes TEXT DEFAULT '', status TEXT NOT NULL DEFAULT 'Posted', created_by TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS vouchers (
            id INTEGER PRIMARY KEY AUTOINCREMENT, voucher_no TEXT UNIQUE NOT NULL, kind TEXT NOT NULL, v_date TEXT NOT NULL,
            party TEXT NOT NULL, amount REAL NOT NULL, method TEXT NOT NULL, acc_code TEXT NOT NULL, offset_code TEXT NOT NULL,
            description TEXT DEFAULT '', status TEXT NOT NULL DEFAULT 'Draft', created_by TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS journal_entries (
            id INTEGER PRIMARY KEY AUTOINCREMENT, jv_no TEXT UNIQUE NOT NULL, j_date TEXT NOT NULL,
            debit_code TEXT NOT NULL, credit_code TEXT NOT NULL, amount REAL NOT NULL, description TEXT DEFAULT '',
            service_name TEXT DEFAULT '', agent_name TEXT DEFAULT '', agent_phone TEXT DEFAULT '',
            source_type TEXT NOT NULL DEFAULT 'manual', source_voucher_id INTEGER, source_partner_id INTEGER,
            source_invoice_id INTEGER, status TEXT NOT NULL DEFAULT 'Posted', created_by TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS partners (
            id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL, phone TEXT NOT NULL, share_pct REAL NOT NULL,
            capital REAL NOT NULL DEFAULT 0.0, withdrawn REAL NOT NULL DEFAULT 0.0,
            capital_acc_code TEXT NOT NULL DEFAULT '3100', draw_acc_code TEXT NOT NULL DEFAULT '3200'
        );
        """
    )
    if cur.execute("SELECT COUNT(*) FROM org_settings").fetchone()[0] == 0:
        cur.execute(
            "INSERT INTO org_settings (id, name, cr_number, phone, address, mgmt_report_token, logo_base64) VALUES (1,?,?,?,?,?,'')",
            (cfg["label"], cfg["cr"], cfg["phone"], cfg["address"], secrets.token_urlsafe(12)),
        )
    if cur.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 0:
        cur.executemany(
            "INSERT INTO users (username, password_hash, role, active, must_change_pw) VALUES (?,?,?,1,0)",
            [("admin", hash_pw("Admin@12345"), "مدير النظام"), ("accountant", hash_pw("Accountant@12345"), "محاسب")],
        )
    existing_codes = {r["code"] for r in cur.execute("SELECT code FROM accounts").fetchall()}
    for code, name, acc_type, bal_type, opening_bal in COA_SEED:
        if code not in existing_codes:
            cur.execute("INSERT INTO accounts (code, name, acc_type, bal_type, opening_bal) VALUES (?,?,?,?,?)", (code, name, acc_type, bal_type, opening_bal))

    if has_partners:
        if cur.execute("SELECT COUNT(*) FROM providers").fetchone()[0] == 0:
            for r in BANKS_SEED:
                cur.execute("INSERT INTO providers (kind,name,product,gov_dbr,priv_dbr,min_salary,apr,max_months,fee_pct,fee_cap,max_amount,active) VALUES ('bank',?,?,?,?,?,?,?,?,?,?,1)", r)
            for r in FINANCE_SEED:
                cur.execute("INSERT INTO providers (kind,name,product,gov_dbr,priv_dbr,min_salary,apr,max_months,fee_pct,fee_cap,max_amount,active) VALUES ('finance',?,?,?,?,?,?,?,?,?,?,1)", r)
        if cur.execute("SELECT COUNT(*) FROM partners").fetchone()[0] == 0:
            for name, phone, pct, cap, wd in DEFAULT_PARTNERS_SEED:
                c = cur.execute("INSERT INTO partners (name,phone,share_pct,capital,withdrawn) VALUES (?,?,?,?,?)", (name, phone, pct, cap, wd))
                sync_partner_capital_journal(conn, int(c.lastrowid), "1102", "system")
    else:
        if cur.execute("SELECT COUNT(*) FROM service_items").fetchone()[0] == 0:
            cur.executemany("INSERT INTO service_items (name,category,default_price,notes,active) VALUES (?,?,?,?,1)", SERVICES_CATALOG_SEED)
    conn.commit()


def sync_invoice_journal(conn: sqlite3.Connection, invoice_id: int, username: str) -> None:
    inv = conn.execute("SELECT * FROM sales_invoices WHERE id=?", (int(invoice_id),)).fetchone()
    if not inv:
        return
    conn.execute("DELETE FROM journal_entries WHERE source_invoice_id=? AND source_type IN ('sales_invoice','follow_up_deduction','emp_commission_accrual')", (int(invoice_id),))
    if inv["status"] != "Posted":
        return

    pay_type = str(inv["payment_type"] or "cash")
    dr_code = {"cash": "1101", "transfer": "1102", "pos": "1103", "credit": "1201"}.get(pay_type, "1101")
    net_amt = float(inv["net_amount"] or 0.0)
    ded_amt = float(inv["follow_up_deduction"] or 0.0)
    emp_comm = float(inv["emp_commission"] or 0.0)
    svc = str(inv["service_name"] or "")
    ag_name = str(inv["agent_name"] or "")
    ag_phone = str(inv["agent_phone"] or "")
    emp_name = str(inv["employee_name"] or "موظف المبيعات")

    if net_amt > 0:
        conn.execute(
            "INSERT INTO journal_entries (jv_no,j_date,debit_code,credit_code,amount,description,service_name,agent_name,agent_phone,source_type,source_invoice_id,status,created_by) VALUES (?,?,?,?,?,?,?,?,?,'sales_invoice',?,'Posted',?)",
            (f"قيد-{inv['invoice_no']}", inv["inv_date"], dr_code, "4101", net_amt, f"فاتورة {inv['invoice_no']} ({PAYMENT_TYPE_AR.get(pay_type,pay_type)}) — {inv['customer_name']} — {svc}", svc, ag_name, ag_phone, int(invoice_id), username),
        )
    if ded_amt > 0:
        conn.execute(
            "INSERT INTO journal_entries (jv_no,j_date,debit_code,credit_code,amount,description,service_name,agent_name,agent_phone,source_type,source_invoice_id,status,created_by) VALUES (?,?,?,?,?,?,?,?,?,'follow_up_deduction',?,'Posted',?)",
            (f"قيد-تعقيب-{inv['invoice_no']}", inv["inv_date"], "5103", "2102", ded_amt, f"خصم مبلغ التعقيب — فاتورة {inv['invoice_no']} — معقب: {ag_name or '—'}", svc, ag_name, ag_phone, int(invoice_id), username),
        )
    if emp_comm > 0:
        conn.execute(
            "INSERT INTO journal_entries (jv_no,j_date,debit_code,credit_code,amount,description,service_name,agent_name,agent_phone,source_type,source_invoice_id,status,created_by) VALUES (?,?,?,?,?,?,?,?,?,'emp_commission_accrual',?,'Posted',?)",
            (f"قيد-نسبة-{inv['invoice_no']}", inv["inv_date"], "5101", "2103", emp_comm, f"نسبة الموظف ({emp_name} - {inv['emp_pct']}%) بعد خصم المعقب — فاتورة {inv['invoice_no']}", svc, ag_name, ag_phone, int(invoice_id), username),
        )


def post_employee_withdrawal_journal(conn: sqlite3.Connection, invoice_id: int, withdraw_amt: float, credit_acc: str, username: str) -> None:
    inv = conn.execute("SELECT * FROM sales_invoices WHERE id=?", (int(invoice_id),)).fetchone()
    if not inv or withdraw_amt <= 0:
        return
    tag = secrets.token_hex(3)
    conn.execute(
        "INSERT INTO journal_entries (jv_no,j_date,debit_code,credit_code,amount,description,service_name,agent_name,agent_phone,source_type,source_invoice_id,status,created_by) VALUES (?,?,?,?,?,?,?,?,?,'emp_commission_withdraw',?,'Posted',?)",
        (f"قيد-سحب-{inv['invoice_no']}-{tag}", date.today().isoformat(), "2103", credit_acc, float(withdraw_amt), f"سحب نسبة الموظف ({inv['employee_name']}) — فاتورة {inv['invoice_no']}", inv["service_name"], inv["agent_name"], inv["agent_phone"], int(invoice_id), username),
    )


def compute_balances(conn: sqlite3.Connection) -> dict[str, float]:
    bals = {r["code"]: float(r["opening_bal"]) for r in conn.execute("SELECT code, opening_bal FROM accounts")}
    btype = {r["code"]: r["bal_type"] for r in conn.execute("SELECT code, bal_type FROM accounts")}
    for j in conn.execute("SELECT debit_code, credit_code, amount FROM journal_entries WHERE status='Posted'"):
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
            html, body, [class*="css"] {{ font-family: 'Cairo', 'Tahoma', sans-serif; direction: rtl; text-align: right; font-variant-numeric: tabular-nums; }}
            .stApp {{ background: linear-gradient(180deg, #F5F3FF 0%, #EDE9FE 55%, #E6E0FA 100%); color: #0B1F33; }}
            .kingdom-banner {{ width: 100%; height: 118px; border-radius: 14px; border: 1.5px solid #A78BFA; background: url("{KINGDOM_TOWER_BANNER_URI}") center bottom / cover no-repeat; margin-bottom: 12px; }}
            [data-testid="stSidebar"] {{ background: linear-gradient(180deg, #3B0764 0%, #4C1D95 52%, #5B21B6 100%); border-left: 2px solid #A78BFA; }}
            [data-testid="stSidebar"] .stMarkdown, [data-testid="stSidebar"] label, [data-testid="stSidebar"] p {{ color: #F5F3FF !important; font-weight: 800 !important; }}
            [data-testid="stSidebar"] .stButton > button {{
                background: #FFFFFF !important;
                color: #2E1065 !important;
                border: 1.5px solid #DDD6FE !important;
                border-radius: 8px !important;
                font-weight: 900 !important;
                white-space: nowrap;
            }}
            [data-testid="stSidebar"] .stButton > button *,
            [data-testid="stSidebar"] .stButton > button p,
            [data-testid="stSidebar"] .stButton > button span {{
                color: #2E1065 !important;
                opacity: 1 !important;
                font-weight: 900 !important;
            }}
            .hdr {{ background: #FFFFFF; color: #2E1065; padding: 12px 18px; border-radius: 12px; border: 1px solid #C4B5FD; border-right: 6px solid #6D28D9; margin-bottom: 10px; display: flex; justify-content: space-between; align-items: center; gap: 12px; }}
            .kpi-row {{ display: grid; grid-template-columns: repeat(4, minmax(160px, 1fr)); gap: 12px; margin: 8px 0 14px; }}
            .kpi-card {{ border-radius: 12px; padding: 15px 18px; color: #FFFFFF; }}
            .kpi-teal {{ background: linear-gradient(135deg, #0D9488, #0F766E); }}
            .kpi-blue {{ background: linear-gradient(135deg, #0284C7, #0369A1); }}
            .kpi-navy {{ background: linear-gradient(135deg, #1E3A8A, #172554); }}
            .kpi-indigo {{ background: linear-gradient(135deg, #6D28D9, #4C1D95); }}
            .kpi-val {{ font-size: 21px; font-weight: 900; margin-top: 3px; }}
            .svc-card {{ background: #FFFFFF; border: 1.5px solid #C4B5FD; border-top: 4px solid #6D28D9; border-radius: 12px; padding: 12px; margin-bottom: 8px; }}
            .report-sheet {{ background: #FFFFFF; border: 1px solid #DDD6FE; border-radius: 12px; padding: 14px 16px; margin: 8px 0 12px; overflow-x: auto; }}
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
            elif pd.api.types.is_numeric_dtype(df[c]) and "%" not in str(c) and "نسبة" not in str(c):
                tds.append(f"<td>{float(df[c].sum()):,.2f}</td>")
            else:
                tds.append("<td>—</td>")
        tot_html = f"<tr class='total-row'>{''.join(tds)}</tr>"
    st.markdown(f"<div class='report-sheet'><table class='report-table'><thead><tr>{ths}</tr></thead><tbody>{''.join(trs)}{tot_html}</tbody></table></div>", unsafe_allow_html=True)


def render_print_button(title: str, org_row: sqlite3.Row, df: pd.DataFrame, key_suffix: str) -> None:
    ths = "".join(f"<th>{html.escape(str(c))}</th>" for c in df.columns)
    trs = "".join("<tr>" + "".join(f"<td>{html.escape(f'{v:,.2f}' if isinstance(v, float) else str(v))}</td>" for v in r) + "</tr>" for _, r in df.iterrows())
    doc = f"""<!DOCTYPE html><html lang="ar" dir="rtl"><head><meta charset="utf-8"/><style>
        body{{font-family:'Cairo',sans-serif;direction:rtl;padding:16px;}}
        table{{width:100%;border-collapse:collapse;font-size:12px;}}
        th,td{{border:1px solid #CBD5E1;padding:6px;text-align:right;}}
        th{{background:#F5F3FF;color:#2E1065;}}
        .sigs{{display:flex;justify-content:space-between;gap:30px;margin-top:28px;text-align:center;}}
        .sig{{flex:1;border-top:1.5px dashed #475569;padding-top:8px;font-weight:800;}}
    </style></head><body><h3>{html.escape(org_row['name'])} — {html.escape(title)}</h3>
    <table><thead><tr>{ths}</tr></thead><tbody>{trs}</tbody>
    <div class="sigs"><div class="sig">توقيع المحاسب</div><div class="sig">توقيع المدير</div></div></body></html>"""
    b64 = base64.b64encode(doc.encode("utf-8")).decode("ascii")
    components.html(
        f"""<div dir="rtl"><button onclick="var w=window.open('','_blank');if(w){{w.document.write(decodeURIComponent(escape(atob('{b64}'))));w.document.close();w.focus();setTimeout(function(){{w.print();}},300);}}"
        style="background:#6D28D9;color:#FFF;border:none;border-radius:8px;padding:8px 16px;font-weight:800;cursor:pointer;font-family:'Cairo',sans-serif;">🖨️ طباعة {html.escape(title)}</button></div>""",
        height=46,
    )
    st.download_button(f"⬇️ تحميل {title} (HTML)", doc.encode("utf-8"), f"{key_suffix}.html", "text/html", key=f"dl_{key_suffix}")


apply_style()
st.session_state.setdefault("office_key", "services")
st.session_state.setdefault("user", None)
st.session_state.setdefault("nav_key", "invoices")
st.session_state.setdefault("selected_svc_name", "أُجور / أذر")
st.session_state.setdefault("selected_svc_price", 350.0)

office_key = st.session_state.office_key
office_cfg = OFFICES.get(office_key, OFFICES["services"])
has_partners = office_cfg["has_partners"] == "1"

db_path = resolve_office_db_path(office_key)
conn = get_conn(db_path)
init_db(conn, office_key)
org = conn.execute("SELECT * FROM org_settings WHERE id=1").fetchone()

if st.session_state.user is None:
    st.markdown('<div class="kingdom-banner"></div>', unsafe_allow_html=True)
    picked = st.radio(
        "اختر المكتب للدخول",
        ["services", "debt"],
        index=0 if office_key == "services" else 1,
        format_func=lambda k: OFFICES[k]["label"],
        horizontal=True,
    )
    if picked != office_key:
        st.session_state.office_key = picked
        st.session_state.nav_key = "invoices" if picked == "services" else "dashboard"
        st.rerun()
    st.info("الدخول: `admin` / `Admin@12345` أو `accountant` / `Accountant@12345`")
    with st.form("login"):
        u = st.text_input("اسم المستخدم", value="admin")
        p = st.text_input("كلمة المرور", value="Admin@12345", type="password")
        if st.form_submit_button("دخول", use_container_width=True):
            row = conn.execute("SELECT * FROM users WHERE username=? AND active=1", (u.strip(),)).fetchone()
            if row and verify_pw(p, row["password_hash"]):
                st.session_state.user = dict(row)
                st.session_state.nav_key = "invoices" if office_key == "services" else "dashboard"
                st.rerun()
            else:
                st.error("بيانات الدخول غير صحيحة.")
    st.stop()

user = st.session_state.user
NAV = (
    [
        ("dashboard", "لوحة التحكم"),
        ("customers", "العملاء"),
        ("vouchers", "السندات"),
        ("journals", "القيود اليومية"),
        ("accounts", "شجرة الحسابات"),
        ("partners", "الشركاء"),
    ]
    if has_partners
    else [
        ("invoices", "فاتورة مبيعات"),
        ("dashboard", "لوحة التحكم"),
        ("customers", "العملاء"),
        ("vouchers", "السندات"),
        ("journals", "القيود اليومية"),
        ("accounts", "شجرة الحسابات"),
    ]
)

target_office = "debt" if office_key == "services" else "services"
with st.sidebar:
    st.markdown(f"<div style='font-weight:900;padding-bottom:8px;border-bottom:1px solid #A78BFA;'>{html.escape(org['name'])}</div>", unsafe_allow_html=True)
    if st.button(f"⇄ {OFFICES[target_office]['short_switch']}", key="switch_office_sb", use_container_width=True):
        st.session_state.office_key = target_office
        st.session_state.nav_key = "invoices" if target_office == "services" else "dashboard"
        st.rerun()
    for k, lbl in NAV:
        if st.button(("▸ " if st.session_state.nav_key == k else "") + lbl, key=f"nav_{k}", use_container_width=True):
            st.session_state.nav_key = k
            st.rerun()
    if st.button("تسجيل الخروج", use_container_width=True):
        st.session_state.user = None
        st.rerun()

nav = st.session_state.nav_key if st.session_state.nav_key in {k for k, _ in NAV} else NAV[0][0]
bals = compute_balances(conn)

top_l, top_r = st.columns([4, 1.3])
with top_l:
    st.markdown(
        f'<div class="hdr"><strong>{html.escape(dict(NAV)[nav])}</strong><small>{html.escape(org["name"])} — قاعدة: {html.escape(os.path.basename(db_path))}</small></div>',
        unsafe_allow_html=True,
    )
with top_r:
    if st.button(f"⇄ {OFFICES[target_office]['short_switch']}", key="switch_office_top", use_container_width=True):
        st.session_state.office_key = target_office
        st.session_state.nav_key = "invoices" if target_office == "services" else "dashboard"
        st.rerun()

if nav == "dashboard":
    st.markdown('<div class="kingdom-banner"></div>', unsafe_allow_html=True)
    rev = sum(b for k, b in bals.items() if k.startswith("4"))
    exp = sum(b for k, b in bals.items() if k.startswith("5"))
    st.markdown(
        f"""<div class="kpi-row">
            <div class="kpi-card kpi-teal"><div>الصندوق (1101)</div><div class="kpi-val">{bals.get('1101',0):,.2f} {CURRENCY}</div></div>
            <div class="kpi-card kpi-blue"><div>البنك (1102)</div><div class="kpi-val">{bals.get('1102',0):,.2f} {CURRENCY}</div></div>
            <div class="kpi-card kpi-navy"><div>الشبكة (1103)</div><div class="kpi-val">{bals.get('1103',0):,.2f} {CURRENCY}</div></div>
            <div class="kpi-card kpi-indigo"><div>صافي الربح</div><div class="kpi-val">{rev-exp:,.2f} {CURRENCY}</div></div>
        </div>""",
        unsafe_allow_html=True,
    )
    if has_partners:
        df_pt = pd.read_sql_query("SELECT name AS 'الشريك', share_pct AS 'النسبة %', capital AS 'رأس المال', withdrawn AS 'المسحوبات' FROM partners ORDER BY id", conn)
        render_table(df_pt, "لا يوجد شركاء", show_total=True)

elif nav == "invoices" and not has_partners:
    st.subheader("بطاقات الخدمات / الأصناف")
    svc_rows = conn.execute("SELECT * FROM service_items WHERE active=1 ORDER BY id ASC").fetchall()
    if svc_rows:
        cols = st.columns(min(4, len(svc_rows)))
        for idx, sr in enumerate(svc_rows):
            with cols[idx % len(cols)]:
                st.markdown(
                    f"<div class='svc-card'><b>{html.escape(sr['name'])}</b><br/><small>{html.escape(sr['category'])}</small><br/><span style='color:#0F766E;font-weight:900;'>{float(sr['default_price']):,.2f} {CURRENCY}</span></div>",
                    unsafe_allow_html=True,
                )
                if st.button(f"اختيار: {sr['name']}", key=f"pick_{sr['id']}", use_container_width=True):
                    st.session_state.selected_svc_name = str(sr["name"])
                    st.session_state.selected_svc_price = float(sr["default_price"])
                    st.rerun()

    with st.expander("إدارة الخدمات (إضافة — تعديل — حذف — طباعة)"):
        df_si = pd.read_sql_query("SELECT id, name AS 'الخدمة', category AS 'التصنيف', default_price AS 'السعر' FROM service_items ORDER BY id", conn)
        render_table(df_si, "لا توجد خدمات")
        render_print_button("قائمة الخدمات", org, df_si, "services_list")
        with st.form("si_add", clear_on_submit=True):
            a1, a2, a3 = st.columns(3)
            sn = a1.text_input("اسم الخدمة")
            sc = a2.selectbox("التصنيف", ["أُجور / أذر", "جوازات", "قوى / عمالة", "تجارة", "بلديات", "عام"])
            sp = a3.number_input("السعر", min_value=0.0, value=0.0, step=50.0)
            if st.form_submit_button("إضافة خدمة") and sn.strip():
                conn.execute("INSERT OR IGNORE INTO service_items (name,category,default_price,active) VALUES (?,?,?,1)", (sn.strip(), sc, float(sp)))
                conn.commit()
                st.rerun()
        if not df_si.empty:
            sid = st.selectbox("اختر خدمة للتعديل/الحذف", df_si["id"].tolist(), format_func=lambda i: df_si.loc[df_si["id"] == i, "الخدمة"].iloc[0])
            srow = df_si[df_si["id"] == sid].iloc[0]
            with st.form("si_edit"):
                e1, e2 = st.columns(2)
                en = e1.text_input("الاسم", value=str(srow["الخدمة"]))
                ep = e2.number_input("السعر", min_value=0.0, value=float(srow["السعر"]), step=50.0)
                if st.form_submit_button("تعديل الخدمة"):
                    conn.execute("UPDATE service_items SET name=?, default_price=? WHERE id=?", (en.strip(), float(ep), int(sid)))
                    conn.commit()
                    st.rerun()
            if st.button("حذف الخدمة", type="primary"):
                conn.execute("DELETE FROM service_items WHERE id=?", (int(sid),))
                conn.commit()
                st.rerun()

    with st.form("inv_form", clear_on_submit=True):
        c1, c2, c3, c4 = st.columns(4)
        next_no = conn.execute("SELECT COALESCE(MAX(id),0)+1 FROM sales_invoices").fetchone()[0]
        inv_no = c1.text_input("رقم الفاتورة", value=f"INV-{next_no:04d}")
        inv_date = c2.date_input("التاريخ", value=date.today())
        customer_name = c3.text_input("اسم العميل")
        pay_type = c4.selectbox("نوع الدفع", ["cash", "transfer", "pos", "credit"], format_func=lambda k: PAYMENT_TYPE_AR[k])

        c5, c6, c7, c8 = st.columns(4)
        service_name = c5.text_input("اسم الخدمة", value=st.session_state.selected_svc_name)
        emp_name = c6.text_input("اسم الموظف", value="موظف المبيعات")
        agent_name = c7.text_input("اسم المعقب")
        agent_phone = c8.text_input("جوال المعقب")

        c9, c10, c11 = st.columns(3)
        gross_amt = c9.number_input("إجمالي الخدمة", min_value=0.0, value=float(st.session_state.selected_svc_price), step=50.0)
        ded_amt = c10.number_input("خصم مبلغ التعقيب (اختياري)", min_value=0.0, value=0.0, step=50.0)
        emp_pct = c11.number_input("نسبة الموظف % (بعد خصم المعقب)", min_value=0.0, max_value=100.0, value=40.0, step=1.0)

        if st.form_submit_button("حفظ الفاتورة وترحيلها", use_container_width=True):
            if customer_name.strip() and service_name.strip() and gross_amt > 0 and ded_amt <= gross_amt:
                net_amt = round(float(gross_amt) - float(ded_amt), 2)
                emp_comm = round(net_amt * (float(emp_pct) / 100.0), 2)
                cur = conn.execute(
                    "INSERT INTO sales_invoices (invoice_no,inv_date,customer_name,employee_name,service_name,agent_name,agent_phone,payment_type,gross_amount,follow_up_deduction,net_amount,emp_pct,emp_commission,emp_withdrawn,status,created_by) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,0.0,'Posted',?)",
                    (inv_no.strip(), inv_date.isoformat(), customer_name.strip(), emp_name.strip() or "موظف المبيعات", service_name.strip(), agent_name.strip(), agent_phone.strip(), pay_type, float(gross_amt), float(ded_amt), net_amt, float(emp_pct), emp_comm, user["username"]),
                )
                sync_invoice_journal(conn, int(cur.lastrowid), user["username"])
                conn.commit()
                st.success("تم حفظ الفاتورة وترحيل القيود ونسبة 40% إلى اليومية.")
                st.rerun()

    df_inv = pd.read_sql_query("SELECT * FROM sales_invoices ORDER BY id DESC", conn)
    if not df_inv.empty:
        st.subheader("تقرير المبيعات ونسبة الموظف (في نفس الشاشة)")
        df_rep = df_inv.copy()
        df_rep["المتبقي للموظف"] = (df_rep["emp_commission"] - df_rep["emp_withdrawn"]).round(2)
        df_rep["الدفع"] = df_rep["payment_type"].map(lambda k: PAYMENT_TYPE_AR.get(k, k))
        view_cols = df_rep[["invoice_no", "inv_date", "customer_name", "employee_name", "service_name", "agent_name", "agent_phone", "الدفع", "gross_amount", "follow_up_deduction", "net_amount", "emp_pct", "emp_commission", "emp_withdrawn", "المتبقي للموظف"]].rename(
            columns={"invoice_no": "الفاتورة", "inv_date": "التاريخ", "customer_name": "العميل", "employee_name": "الموظف", "service_name": "الخدمة", "agent_name": "المعقب", "agent_phone": "جوال المعقب", "gross_amount": "الإجمالي", "follow_up_deduction": "خصم المعقب", "net_amount": "الصافي", "emp_pct": "النسبة %", "emp_commission": "مستحق النسبة", "emp_withdrawn": "المسحوب"}
        )
        render_table(view_cols, "لا توجد فواتير", show_total=True)
        render_print_button("تقرير المبيعات ونسبة الموظف", org, view_cols, "sales_emp_report")

        sel_id = st.selectbox("اختر فاتورة لتعديل نسبة الموظف أو سحب جزء/كل النسبة", df_inv["id"].tolist(), format_func=lambda i: f"{df_inv.loc[df_inv['id']==i,'invoice_no'].iloc[0]} — {df_inv.loc[df_inv['id']==i,'employee_name'].iloc[0]}")
        r = df_inv[df_inv["id"] == sel_id].iloc[0]
        rem_emp = max(0.0, float(r["emp_commission"]) - float(r["emp_withdrawn"]))
        c_ed, c_wd = st.columns(2)
        with c_ed:
            with st.form("edit_emp_pct"):
                new_pct = st.number_input("تعديل نسبة الموظف %", min_value=0.0, max_value=100.0, value=float(r["emp_pct"]), step=1.0)
                if st.form_submit_button("تعديل النسبة وإعادة الترحيل"):
                    new_comm = round(float(r["net_amount"]) * (float(new_pct) / 100.0), 2)
                    conn.execute("UPDATE sales_invoices SET emp_pct=?, emp_commission=? WHERE id=?", (float(new_pct), new_comm, int(sel_id)))
                    sync_invoice_journal(conn, int(sel_id), user["username"])
                    conn.commit()
                    st.rerun()
        with c_wd:
            with st.form("wd_emp_pct"):
                wd_amt = st.number_input("مبلغ سحب النسبة (جزئي أو كامل)", min_value=0.0, max_value=rem_emp if rem_emp > 0 else 0.0, value=rem_emp, step=50.0)
                cr_acc = st.selectbox("حساب الصرف", ["1101", "1102", "1103"], format_func=lambda c: {"1101": "الصندوق (1101)", "1102": "البنك (1102)", "1103": "الشبكة (1103)"}[c])
                if st.form_submit_button("سحب النسبة وترحيلها للحسابات") and wd_amt > 0:
                    conn.execute("UPDATE sales_invoices SET emp_withdrawn = emp_withdrawn + ? WHERE id=?", (float(wd_amt), int(sel_id)))
                    post_employee_withdrawal_journal(conn, int(sel_id), float(wd_amt), cr_acc, user["username"])
                    conn.commit()
                    st.rerun()

elif nav == "customers":
    df_c = pd.read_sql_query("SELECT code AS 'الرمز', name AS 'الاسم', phone AS 'الجوال', sector AS 'القطاع', total_debt AS 'الدين', paid_amount AS 'المدفوع' FROM customers ORDER BY id DESC", conn)
    render_table(df_c, "لا يوجد عملاء")
    with st.form("c_add_f", clear_on_submit=True):
        c1, c2, c3, c4 = st.columns(4)
        code = c1.text_input("الرمز", value=f"CL-{conn.execute('SELECT COUNT(*) FROM customers').fetchone()[0]+1:03d}")
        name = c2.text_input("الاسم")
        phone = c3.text_input("الجوال")
        sector = c4.selectbox("القطاع", ["حكومي", "خاص", "متقاعد"])
        if st.form_submit_button("إضافة عميل") and name.strip():
            conn.execute("INSERT INTO customers (code,name,phone,sector,entry_date) VALUES (?,?,?,?,?)", (code.strip(), name.strip(), phone.strip(), sector, date.today().isoformat()))
            conn.commit()
            st.rerun()

elif nav == "vouchers":
    accs = conn.execute("SELECT code, name FROM accounts ORDER BY code").fetchall()
    acc_opts = {f"{a['code']} - {a['name']}": a["code"] for a in accs}
    with st.form("v_add_f", clear_on_submit=True):
        c1, c2, c3, c4 = st.columns(4)
        kind = c1.selectbox("النوع", ["receipt", "payment"], format_func=lambda k: KIND_AR[k])
        v_no = c2.text_input("رقم السند", value=f"V-{conn.execute('SELECT COALESCE(MAX(id),0)+1 FROM vouchers').fetchone()[0]:04d}")
        party = c3.text_input("الطرف")
        amt = c4.number_input("المبلغ", min_value=0.0, step=100.0)
        c5, c6 = st.columns(2)
        acc_c = acc_opts[c5.selectbox("الحساب", list(acc_opts.keys()))]
        off_c = acc_opts[c6.selectbox("الحساب المقابل", list(acc_opts.keys()), index=min(8, len(acc_opts) - 1))]
        if st.form_submit_button("حفظ وترحيل السند") and amt > 0 and party.strip():
            cur = conn.execute("INSERT INTO vouchers (voucher_no,kind,v_date,party,amount,method,acc_code,offset_code,status,created_by) VALUES (?,?,?,?,?,'نقداً',?,?,'Posted',?)", (v_no.strip(), kind, date.today().isoformat(), party.strip(), float(amt), acc_c, off_c, user["username"]))
            vid = int(cur.lastrowid)
            v = conn.execute("SELECT * FROM vouchers WHERE id=?", (vid,)).fetchone()
            dr, cr = (v["acc_code"], v["offset_code"]) if v["kind"] == "receipt" else (v["offset_code"], v["acc_code"])
            conn.execute(
                "INSERT INTO journal_entries (jv_no,j_date,debit_code,credit_code,amount,description,source_type,source_voucher_id,status,created_by) VALUES (?,?,?,?,?,'voucher',?,'Posted',?)",
                (f"قيد-{v['voucher_no']}", v["v_date"], dr, cr, float(v["amount"]), f"سند {v['voucher_no']} — {v['party']}", vid, user["username"]),
            )
            conn.commit()
            st.rerun()
    df_v = pd.read_sql_query("SELECT voucher_no AS 'الرقم', kind AS 'النوع', v_date AS 'التاريخ', party AS 'الطرف', amount AS 'المبلغ', status AS 'الحالة' FROM vouchers ORDER BY id DESC", conn)
    render_table(df_v, "لا توجد سندات")

elif nav == "journals":
    df_j = pd.read_sql_query("SELECT jv_no AS 'القيد', j_date AS 'التاريخ', debit_code AS 'مدين', credit_code AS 'دائن', amount AS 'المبلغ', service_name AS 'الخدمة', agent_name AS 'المعقب', agent_phone AS 'جوال المعقب', description AS 'البيان' FROM journal_entries WHERE status='Posted' ORDER BY id DESC", conn)
    render_table(df_j, "لا توجد قيود", show_total=True)
    render_print_button("القيود اليومية", org, df_j, "journals_report")

elif nav == "accounts":
    df_a = pd.read_sql_query("SELECT code AS 'الحساب', name AS 'الاسم', acc_type AS 'النوع', bal_type AS 'الطبيعة' FROM accounts ORDER BY code", conn)
    df_a["الرصيد"] = df_a["الحساب"].map(lambda c: round(bals.get(c, 0.0), 2))
    render_table(df_a, "لا توجد حسابات")

elif nav == "partners" and has_partners:
    df_pt = pd.read_sql_query("SELECT name AS 'الشريك', phone AS 'الجوال', share_pct AS 'النسبة %', capital AS 'رأس المال', withdrawn AS 'المسحوبات' FROM partners ORDER BY id", conn)
    render_table(df_pt, "لا يوجد شركاء", show_total=True)
    if not df_pt.empty:
        base_url = st.text_input("رابط التطبيق الأساسي", value="http://localhost:8501")
        report_link = f"{base_url.rstrip('/')}/?report_token={org['mgmt_report_token']}"
        for _, pt in df_pt.iterrows():
            p_name = str(pt["الشريك"])
            p_phone = str(pt["الجوال"] or "")
            msg = f"مرحباً {p_name}، رابط التقرير: {report_link}"
            wa_url = build_whatsapp_url(p_phone, msg)
            st.markdown(f"- **{html.escape(p_name)}**: [إرسال واتساب]({wa_url})")
