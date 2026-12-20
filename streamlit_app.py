import hashlib
import hmac
import html
import json
import os
import secrets
import sqlite3
import urllib.parse
from datetime import date, datetime

import pandas as pd
import streamlit as st

st.set_page_config(
    page_title="مكتب ضمان السداد لتحصيل الديون",
    page_icon="🏛️",
    layout="wide",
    initial_sidebar_state="expanded",
)

DB_PATH = os.environ.get("SADAD_DB_PATH", "sadad_guarantee.db")
DEFAULT_CURRENCY = "ر.س"

DEFAULT_BANKS = [
    ("مصرف الراجحي", "التمويل الشخصي", 0.45, 0.3333, 4000.0, 4.25, 60, 1.0, 5000.0, 2000000.0),
    ("البنك الأهلي السعودي (SNB)", "التمويل الشخصي المرابح", 0.45, 0.3333, 5000.0, 4.45, 60, 1.0, 5000.0, 2500000.0),
    ("بنك الرياض", "التمويل الشخصي", 0.45, 0.3333, 5000.0, 4.65, 60, 1.0, 5000.0, 1500000.0),
    ("البنك السعودي الفرنسي", "التمويل الشخصي", 0.45, 0.3333, 6000.0, 4.75, 60, 1.0, 5000.0, 1500000.0),
    ("البنك السعودي الأول (SAB)", "التمويل الشخصي", 0.45, 0.3333, 5500.0, 4.60, 60, 1.0, 5000.0, 2000000.0),
    ("مصرف الإنماء", "التمويل الشخصي", 0.45, 0.3333, 4500.0, 4.40, 60, 1.0, 5000.0, 2000000.0),
    ("بنك البلاد", "التمويل الشخصي", 0.45, 0.3333, 4500.0, 4.35, 60, 1.0, 5000.0, 1500000.0),
    ("البنك العربي الوطني", "التمويل الشخصي", 0.45, 0.3333, 5000.0, 4.70, 60, 1.0, 5000.0, 1500000.0),
    ("بنك الجزيرة", "التمويل الشخصي", 0.45, 0.3333, 4500.0, 4.55, 60, 1.0, 5000.0, 1500000.0),
]

DEFAULT_FIN_COMPANIES = [
    ("إمكان (Emkan)", "التمويل الشخصي الفوري", 0.45, 0.3333, 4000.0, 7.90, 60, 1.0, 5000.0, 250000.0),
    ("جيني (Jeeny)", "تمويل شخصي مرن", 0.45, 0.3333, 4000.0, 8.40, 48, 1.0, 5000.0, 150000.0),
    ("تمويل الأولى", "التورق الشخصي", 0.45, 0.3333, 5000.0, 7.95, 48, 1.0, 5000.0, 300000.0),
    ("سلفة للتمويل", "تمويل ميسر", 0.45, 0.3333, 4000.0, 8.90, 36, 1.0, 5000.0, 100000.0),
]

DEFAULT_COA = [
    ("1101", "الصندوق الرئيسي", "أصول", "مدين", 50000.0),
    ("1102", "البنك الرئيسي", "أصول", "مدين", 200000.0),
    ("1103", "الشبكة / POS", "أصول", "مدين", 25000.0),
    ("1201", "ذمم العملاء", "أصول", "مدين", 0.0),
    ("2101", "التزامات وجهات تمويلية", "خصوم", "دائن", 0.0),
    ("3100", "رأس المال", "حقوق ملكية", "دائن", 275000.0),
    ("4101", "إيرادات التحصيل والتسوية", "إيرادات", "دائن", 0.0),
    ("5101", "مصروفات رواتب وعمولات", "مصروفات", "مدين", 0.0),
    ("5102", "مصروفات تشغيل وإيجار", "مصروفات", "مدين", 0.0),
]


# ==============================================================================
# الأمان وقاعدة البيانات الحقيقية (SQLite)
# ==============================================================================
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
def get_conn() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    conn = get_conn()
    cur = conn.cursor()
    cur.executescript(
        """
        CREATE TABLE IF NOT EXISTS org_settings (
            id INTEGER PRIMARY KEY CHECK (id = 1),
            name TEXT NOT NULL,
            cr_number TEXT NOT NULL,
            phone TEXT NOT NULL,
            address TEXT NOT NULL,
            manager_name TEXT NOT NULL,
            accountant_name TEXT NOT NULL,
            mgmt_report_token TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            role TEXT NOT NULL,
            active INTEGER NOT NULL DEFAULT 1,
            must_change_pw INTEGER NOT NULL DEFAULT 1,
            last_login TEXT DEFAULT ''
        );

        CREATE TABLE IF NOT EXISTS accounts (
            code TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            acc_type TEXT NOT NULL,
            bal_type TEXT NOT NULL,
            opening_bal REAL NOT NULL DEFAULT 0.0
        );

        CREATE TABLE IF NOT EXISTS customers (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            code TEXT UNIQUE NOT NULL,
            name TEXT NOT NULL,
            phone TEXT NOT NULL,
            sector TEXT NOT NULL,
            salary REAL NOT NULL DEFAULT 0.0,
            installments REAL NOT NULL DEFAULT 0.0,
            obligations REAL NOT NULL DEFAULT 0.0,
            simah TEXT NOT NULL DEFAULT 'منتظم',
            total_debt REAL NOT NULL DEFAULT 0.0,
            paid_amount REAL NOT NULL DEFAULT 0.0,
            notes TEXT DEFAULT ''
        );

        CREATE TABLE IF NOT EXISTS providers (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            kind TEXT NOT NULL, -- 'bank' | 'finance'
            name TEXT UNIQUE NOT NULL,
            product TEXT NOT NULL,
            gov_dbr REAL NOT NULL DEFAULT 0.45,
            priv_dbr REAL NOT NULL DEFAULT 0.3333,
            min_salary REAL NOT NULL DEFAULT 4000.0,
            apr REAL NOT NULL DEFAULT 5.0,
            max_months INTEGER NOT NULL DEFAULT 60,
            fee_pct REAL NOT NULL DEFAULT 1.0,
            fee_cap REAL NOT NULL DEFAULT 5000.0,
            max_amount REAL NOT NULL DEFAULT 1000000.0,
            active INTEGER NOT NULL DEFAULT 1
        );

        CREATE TABLE IF NOT EXISTS vouchers (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            voucher_no TEXT UNIQUE NOT NULL,
            kind TEXT NOT NULL, -- 'receipt' | 'payment'
            v_date TEXT NOT NULL,
            party TEXT NOT NULL,
            amount REAL NOT NULL,
            method TEXT NOT NULL,
            acc_code TEXT NOT NULL,
            offset_code TEXT NOT NULL,
            description TEXT DEFAULT '',
            status TEXT NOT NULL DEFAULT 'Draft', -- 'Draft' | 'Posted' | 'Cancelled'
            created_by TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS journal_entries (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            jv_no TEXT UNIQUE NOT NULL,
            j_date TEXT NOT NULL,
            debit_code TEXT NOT NULL,
            credit_code TEXT NOT NULL,
            amount REAL NOT NULL,
            description TEXT DEFAULT '',
            status TEXT NOT NULL DEFAULT 'Posted',
            created_by TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS partners (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            phone TEXT NOT NULL,
            share_pct REAL NOT NULL,
            capital REAL NOT NULL DEFAULT 0.0,
            withdrawn REAL NOT NULL DEFAULT 0.0
        );

        CREATE TABLE IF NOT EXISTS assessments (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            created_at TEXT NOT NULL,
            customer_name TEXT NOT NULL,
            sector TEXT NOT NULL,
            simah TEXT NOT NULL,
            salary REAL NOT NULL,
            obligations REAL NOT NULL,
            dbr_pct REAL NOT NULL,
            available_installment REAL NOT NULL,
            provider_kind TEXT NOT NULL,
            provider_name TEXT NOT NULL,
            product TEXT NOT NULL,
            requested_amount REAL NOT NULL,
            max_eligible_amount REAL NOT NULL,
            approved_estimate REAL NOT NULL,
            months INTEGER NOT NULL,
            apr REAL NOT NULL,
            monthly_installment REAL NOT NULL,
            admin_fee REAL NOT NULL,
            total_profit REAL NOT NULL,
            total_repayment REAL NOT NULL,
            net_received REAL NOT NULL,
            eligible INTEGER NOT NULL,
            reason TEXT NOT NULL
        );
        """
    )

    if cur.execute("SELECT COUNT(*) FROM org_settings").fetchone()[0] == 0:
        cur.execute(
            "INSERT INTO org_settings (id, name, cr_number, phone, address, manager_name, accountant_name, mgmt_report_token) VALUES (1, ?, ?, ?, ?, ?, ?, ?)",
            ("مكتب ضمان السداد لتحصيل الديون", "1010887766", "0500000000", "الرياض - حي العليا", "المدير العام", "المحاسب المعتمد", secrets.token_urlsafe(12)),
        )

    if cur.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 0:
        cur.executemany(
            "INSERT INTO users (username, password_hash, role, active, must_change_pw) VALUES (?, ?, ?, 1, ?)",
            [
                ("admin", hash_pw("Admin@12345"), "Admin", 1),
                ("accountant", hash_pw("Accountant@12345"), "Accountant", 1),
            ],
        )

    if cur.execute("SELECT COUNT(*) FROM accounts").fetchone()[0] == 0:
        cur.executemany("INSERT INTO accounts (code, name, acc_type, bal_type, opening_bal) VALUES (?, ?, ?, ?, ?)", DEFAULT_COA)

    if cur.execute("SELECT COUNT(*) FROM providers").fetchone()[0] == 0:
        for row in DEFAULT_BANKS:
            cur.execute(
                "INSERT INTO providers (kind, name, product, gov_dbr, priv_dbr, min_salary, apr, max_months, fee_pct, fee_cap, max_amount, active) VALUES ('bank', ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1)",
                row,
            )
        for row in DEFAULT_FIN_COMPANIES:
            cur.execute(
                "INSERT INTO providers (kind, name, product, gov_dbr, priv_dbr, min_salary, apr, max_months, fee_pct, fee_cap, max_amount, active) VALUES ('finance', ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1)",
                row,
            )

    if cur.execute("SELECT COUNT(*) FROM partners").fetchone()[0] == 0:
        cur.executemany(
            "INSERT INTO partners (name, phone, share_pct, capital, withdrawn) VALUES (?, ?, ?, ?, ?)",
            [
                ("الشريك الأول", "0501111111", 40.0, 110000.0, 0.0),
                ("الشريك الثاني", "0502222222", 30.0, 82500.0, 0.0),
                ("الشريك الثالث", "0503333333", 30.0, 82500.0, 0.0),
            ],
        )

    if cur.execute("SELECT COUNT(*) FROM customers").fetchone()[0] == 0:
        cur.execute(
            "INSERT INTO customers (code, name, phone, sector, salary, installments, obligations, simah, total_debt, paid_amount, notes) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            ("CL-001", "سالم فهد الدوسري", "0554443322", "حكومي", 16000.0, 2200.0, 500.0, "منتظم", 120000.0, 30000.0, "ملف تسوية نشط"),
        )
    conn.commit()


def compute_account_balances() -> dict[str, float]:
    conn = get_conn()
    bals = {r["code"]: float(r["opening_bal"]) for r in conn.execute("SELECT code, opening_bal FROM accounts")}
    acc_meta = {r["code"]: r["bal_type"] for r in conn.execute("SELECT code, bal_type FROM accounts")}

    def apply_entry(dr: str, cr: str, amt: float) -> None:
        if dr in bals:
            bals[dr] += amt if acc_meta.get(dr) == "مدين" else -amt
        if cr in bals:
            bals[cr] += amt if acc_meta.get(cr) == "دائن" else -amt

    for v in conn.execute("SELECT kind, amount, acc_code, offset_code FROM vouchers WHERE status = 'Posted'"):
        dr, cr = (v["acc_code"], v["offset_code"]) if v["kind"] == "receipt" else (v["offset_code"], v["acc_code"])
        apply_entry(dr, cr, float(v["amount"]))

    for j in conn.execute("SELECT debit_code, credit_code, amount FROM journal_entries WHERE status = 'Posted'"):
        apply_entry(j["debit_code"], j["credit_code"], float(j["amount"]))

    return bals


# ==============================================================================
# محرك الأهلية والتمويل (حسب ضوابط البنوك وشركات التمويل السعودية)
# ==============================================================================
def assess_financing(
    customer_name: str,
    sector: str,
    simah: str,
    salary: float,
    installments: float,
    obligations: float,
    requested_amount: float,
    months: int,
    provider: sqlite3.Row,
) -> dict:
    total_obl = float(installments) + float(obligations)
    dbr_limit = float(provider["gov_dbr"]) if sector in ("حكومي", "متقاعد") else float(provider["priv_dbr"])
    max_installment = float(salary) * dbr_limit
    available_installment = max(0.0, max_installment - total_obl)
    dbr_pct = (total_obl / float(salary) * 100.0) if salary > 0 else 0.0

    eff_months = max(1, min(int(months), int(provider["max_months"])))
    monthly_rate = (float(provider["apr"]) / 100.0) / 12.0
    factor = ((1.0 - (1.0 + monthly_rate) ** (-eff_months)) / monthly_rate) if monthly_rate > 0 else float(eff_months)
    max_eligible_amount = available_installment * factor

    reasons = []
    if float(salary) < float(provider["min_salary"]):
        reasons.append(f"الراتب أقل من الحد الأدنى للجهة ({provider['min_salary']:,.0f} {DEFAULT_CURRENCY})")
    if simah == "متعثر":
        reasons.append("السجل الائتماني في سمة متعثر")
    if available_installment <= 0:
        reasons.append(f"تجاوز حد نسبة التحمل المسموح ({dbr_limit*100:.2f}%)")
    if float(requested_amount) > float(provider["max_amount"]):
        reasons.append(f"المبلغ المطلوب يتجاوز سقف الجهة ({provider['max_amount']:,.0f} {DEFAULT_CURRENCY})")

    eligible = len(reasons) == 0
    approved_estimate = min(float(requested_amount), max_eligible_amount, float(provider["max_amount"])) if eligible else 0.0
    monthly_installment = (approved_estimate / factor) if (factor > 0 and approved_estimate > 0) else 0.0
    admin_fee = min(approved_estimate * float(provider["fee_pct"]) / 100.0, float(provider["fee_cap"]))
    total_repayment = monthly_installment * eff_months
    total_profit = max(0.0, total_repayment - approved_estimate)
    net_received = max(0.0, approved_estimate - admin_fee)

    return {
        "created_at": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "customer_name": customer_name,
        "sector": sector,
        "simah": simah,
        "salary": round(float(salary), 2),
        "obligations": round(total_obl, 2),
        "dbr_pct": round(dbr_pct, 2),
        "dbr_limit_pct": round(dbr_limit * 100.0, 2),
        "available_installment": round(available_installment, 2),
        "provider_kind": "بنك" if provider["kind"] == "bank" else "شركة تمويل",
        "provider_name": provider["name"],
        "product": provider["product"],
        "requested_amount": round(float(requested_amount), 2),
        "max_eligible_amount": round(max_eligible_amount, 2),
        "approved_estimate": round(approved_estimate, 2),
        "months": eff_months,
        "apr": float(provider["apr"]),
        "monthly_installment": round(monthly_installment, 2),
        "admin_fee": round(admin_fee, 2),
        "total_profit": round(total_profit, 2),
        "total_repayment": round(total_repayment, 2),
        "net_received": round(net_received, 2),
        "eligible": 1 if eligible else 0,
        "status_text": "مؤهل" if eligible else "غير مؤهل",
        "reason": "مستوفٍ لشروط الأهلية ونسبة التحمل (تقديري وليس عرضاً نهائياً)" if eligible else " | ".join(reasons),
    }


def apply_style() -> None:
    st.markdown(
        """
        <style>
            @import url('https://fonts.googleapis.com/css2?family=IBM+Plex+Sans+Arabic:wght@400;500;600;700&display=swap');
            html, body, [class*="css"] {
                font-family: 'IBM Plex Sans Arabic', sans-serif;
                direction: rtl;
                text-align: right;
                font-variant-numeric: tabular-nums;
            }
            .stApp { background: #F4F6F9; color: #0F2942; }
            .hdr {
                background: #0F2942;
                color: #FFFFFF;
                padding: 14px 20px;
                border-radius: 6px;
                border-bottom: 3px solid #B68D2C;
                margin-bottom: 14px;
            }
            .rpt-box {
                background: #FFFFFF;
                color: #0F172A;
                border: 2px solid #0F2942;
                border-radius: 6px;
                padding: 18px;
                margin-top: 10px;
            }
            @media print {
                [data-testid="stSidebar"], .stButton, .stDownloadButton, header, footer { display: none !important; }
                .stApp { background: #FFFFFF !important; }
            }
        </style>
        """,
        unsafe_allow_html=True,
    )


init_db()
apply_style()
conn = get_conn()
org = conn.execute("SELECT * FROM org_settings WHERE id = 1").fetchone()

# ==============================================================================
# رابط الإدارة المباشر لرؤية التقارير (قراءة فقط عبر ?report_token=...)
# ==============================================================================
qp_token = st.query_params.get("report_token", "")
if qp_token and hmac.compare_digest(str(qp_token), org["mgmt_report_token"]):
    st.markdown(f'<div class="hdr"><h3 style="margin:0;">{html.escape(org["name"])} — بوابة تقارير الإدارة (قراءة فقط)</h3></div>', unsafe_allow_html=True)
    bals = compute_account_balances()
    rev = sum(b for k, b in bals.items() if k.startswith("4"))
    exp = sum(b for k, b in bals.items() if k.startswith("5"))
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("الصندوق", f"{bals.get('1101', 0):,.2f} {DEFAULT_CURRENCY}")
    c2.metric("البنك", f"{bals.get('1102', 0):,.2f} {DEFAULT_CURRENCY}")
    c3.metric("الشبكة", f"{bals.get('1103', 0):,.2f} {DEFAULT_CURRENCY}")
    c4.metric("صافي الربح", f"{rev - exp:,.2f} {DEFAULT_CURRENCY}")
    st.subheader("العملاء والمديونيات")
    st.dataframe(pd.read_sql_query("SELECT code, name, sector, salary, total_debt, paid_amount, (total_debt - paid_amount) AS remaining FROM customers", conn), use_container_width=True)
    st.subheader("سجل كشوف الأهلية")
    st.dataframe(pd.read_sql_query("SELECT created_at, customer_name, provider_name, status_text, approved_estimate, monthly_installment, dbr_pct FROM assessments ORDER BY id DESC", conn), use_container_width=True)
    st.subheader("أرصدة الحسابات")
    df_acc = pd.read_sql_query("SELECT code, name, acc_type, opening_bal FROM accounts ORDER BY code", conn)
    df_acc["current_balance"] = df_acc["code"].map(lambda c: round(bals.get(c, 0.0), 2))
    st.dataframe(df_acc, use_container_width=True)
    st.stop()

# ==============================================================================
# شاشة الدخول
# ==============================================================================
st.session_state.setdefault("user", None)
if st.session_state.user is None:
    st.markdown(f'<div class="hdr"><h3 style="margin:0;">🏛️ {html.escape(org["name"])}</h3><small>س.ت: {html.escape(org["cr_number"])} | قاعدة بيانات SQLite: {html.escape(DB_PATH)}</small></div>', unsafe_allow_html=True)
    st.info("الدخول الأولي: `admin` / `Admin@12345` أو `accountant` / `Accountant@12345` (يُنصح بتغيير كلمة المرور بعد أول دخول).")
    with st.form("login"):
        u = st.text_input("اسم المستخدم", value="admin")
        p = st.text_input("كلمة المرور", value="Admin@12345", type="password")
        if st.form_submit_button("دخول", use_container_width=True):
            row = conn.execute("SELECT * FROM users WHERE username = ? AND active = 1", (u.strip(),)).fetchone()
            if row and verify_pw(p, row["password_hash"]):
                conn.execute("UPDATE users SET last_login = ? WHERE id = ?", (datetime.now().strftime("%Y-%m-%d %H:%M"), row["id"]))
                conn.commit()
                st.session_state.user = dict(row)
                st.rerun()
            else:
                st.error("بيانات الدخول غير صحيحة أو الحساب معطل.")
    st.stop()

user = st.session_state.user
if user.get("must_change_pw"):
    st.warning("يجب تغيير كلمة المرور المؤقتة من هنا قبل المتابعة.")
    with st.form("force_pw"):
        cur_p = st.text_input("كلمة المرور الحالية", type="password")
        new_p = st.text_input("كلمة المرور الجديدة (8 أحرف على الأقل)", type="password")
        cnf_p = st.text_input("تأكيد كلمة المرور", type="password")
        if st.form_submit_button("حفظ كلمة المرور"):
            if verify_pw(cur_p, user["password_hash"]) and new_p == cnf_p and len(new_p) >= 8:
                nh = hash_pw(new_p)
                conn.execute("UPDATE users SET password_hash = ?, must_change_pw = 0 WHERE id = ?", (nh, user["id"]))
                conn.commit()
                st.session_state.user = None
                st.success("تم التغيير؛ سجل الدخول مجدداً.")
                st.rerun()
            else:
                st.error("تحقق من كلمة المرور الحالية والتطابق والطول.")
    st.stop()

# ==============================================================================
# القائمة الرئيسية
# ==============================================================================
NAV = [
    ("dashboard", "📊 لوحة التحكم"),
    ("customers", "👥 العملاء (إضافة/تعديل/حذف)"),
    ("eligibility", "🧮 كشف أهلية التمويل"),
    ("providers", "🏦 البنوك وشركات التمويل"),
    ("vouchers", "🧾 السندات (قبض/صرف)"),
    ("journals", "📒 القيود اليومية"),
    ("accounts", "🌳 شجرة الحسابات والتقارير"),
    ("partners", "🤝 الشركاء"),
    ("users", "👤 المستخدمون"),
    ("settings", "⚙️ الإعدادات ورابط الإدارة"),
]

with st.sidebar:
    st.markdown(f"### 🏛️ {org['name']}")
    st.caption(f"المستخدم: **{user['username']}** ({user['role']})")
    nav = st.radio("القائمة", [k for k, _ in NAV], format_func=lambda k: dict(NAV)[k])
    if st.button("🚪 تسجيل الخروج", use_container_width=True):
        st.session_state.user = None
        st.rerun()

bals = compute_account_balances()
st.markdown(f'<div class="hdr"><h3 style="margin:0;">{html.escape(dict(NAV)[nav])}</h3><small>{html.escape(org["name"])}</small></div>', unsafe_allow_html=True)

# ==============================================================================
# 1. لوحة التحكم
# ==============================================================================
if nav == "dashboard":
    rev = sum(b for k, b in bals.items() if k.startswith("4"))
    exp = sum(b for k, b in bals.items() if k.startswith("5"))
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("الصندوق (1101)", f"{bals.get('1101', 0):,.2f} {DEFAULT_CURRENCY}")
    c2.metric("البنك (1102)", f"{bals.get('1102', 0):,.2f} {DEFAULT_CURRENCY}")
    c3.metric("الشبكة (1103)", f"{bals.get('1103', 0):,.2f} {DEFAULT_CURRENCY}")
    c4.metric("صافي الربح", f"{rev - exp:,.2f} {DEFAULT_CURRENCY}")
    st.subheader("آخر كشوف الأهلية")
    st.dataframe(pd.read_sql_query("SELECT id, created_at, customer_name, provider_name, status_text, approved_estimate, monthly_installment FROM assessments ORDER BY id DESC LIMIT 15", conn), use_container_width=True)

# ==============================================================================
# 2. العملاء (إضافة / تعديل / حذف)
# ==============================================================================
elif nav == "customers":
    df_c = pd.read_sql_query("SELECT * FROM customers ORDER BY id DESC", conn)
    st.dataframe(df_c, use_container_width=True)

    t_add, t_edit, t_del = st.tabs(["➕ إضافة عميل", "✏️ تعديل عميل", "🗑️ حذف عميل"])
    with t_add:
        with st.form("c_add", clear_on_submit=True):
            c1, c2, c3, c4 = st.columns(4)
            code = c1.text_input("الرمز", value=f"CL-{conn.execute('SELECT COUNT(*) FROM customers').fetchone()[0]+1:03d}")
            name = c2.text_input("الاسم")
            phone = c3.text_input("الجوال")
            sector = c4.selectbox("القطاع", ["حكومي", "خاص", "متقاعد"])
            c5, c6, c7, c8 = st.columns(4)
            sal = c5.number_input("الراتب", min_value=0.0, step=500.0)
            inst = c6.number_input("الأقساط", min_value=0.0, step=200.0)
            obl = c7.number_input("التزامات أخرى", min_value=0.0, step=200.0)
            simah = c8.selectbox("سمة", ["منتظم", "متأخر بسيط", "متعثر"])
            debt = st.number_input("إجمالي الدين", min_value=0.0, step=1000.0)
            notes = st.text_input("ملاحظات")
            if st.form_submit_button("حفظ") and name.strip():
                conn.execute("INSERT INTO customers (code, name, phone, sector, salary, installments, obligations, simah, total_debt, paid_amount, notes) VALUES (?,?,?,?,?,?,?,?,?,0,?)", (code.strip(), name.strip(), phone.strip(), sector, sal, inst, obl, simah, debt, notes.strip()))
                conn.commit()
                st.rerun()
    with t_edit:
        if not df_c.empty:
            cid = st.selectbox("اختر العميل", df_c["id"].tolist(), format_func=lambda i: df_c.loc[df_c["id"] == i, "name"].iloc[0])
            row = df_c[df_c["id"] == cid].iloc[0]
            with st.form("c_edit"):
                name = st.text_input("الاسم", value=row["name"])
                sal = st.number_input("الراتب", value=float(row["salary"]))
                inst = st.number_input("الأقساط", value=float(row["installments"]))
                obl = st.number_input("التزامات أخرى", value=float(row["obligations"]))
                debt = st.number_input("إجمالي الدين", value=float(row["total_debt"]))
                paid = st.number_input("المسدد", value=float(row["paid_amount"]))
                if st.form_submit_button("تحديث"):
                    conn.execute("UPDATE customers SET name=?, salary=?, installments=?, obligations=?, total_debt=?, paid_amount=? WHERE id=?", (name.strip(), sal, inst, obl, debt, paid, int(cid)))
                    conn.commit()
                    st.rerun()
    with t_del:
        if not df_c.empty:
            did = st.selectbox("اختر العميل للحذف", df_c["id"].tolist(), format_func=lambda i: f"{df_c.loc[df_c['id']==i,'code'].iloc[0]} - {df_c.loc[df_c['id']==i,'name'].iloc[0]}", key="cdel")
            if st.button("تأكيد الحذف", type="primary"):
                conn.execute("DELETE FROM customers WHERE id=?", (int(did),))
                conn.commit()
                st.rerun()

# ==============================================================================
# 3. كشف أهلية التمويل (مؤهل / غير مؤهل + بنوك وشركات + تقرير مفصل)
# ==============================================================================
elif nav == "eligibility":
    banks = conn.execute("SELECT * FROM providers WHERE kind='bank' AND active=1 ORDER BY name").fetchall()
    fins = conn.execute("SELECT * FROM providers WHERE kind='finance' AND active=1 ORDER BY name").fetchall()
    custs = conn.execute("SELECT * FROM customers ORDER BY name").fetchall()
    cust_map = {f"{c['code']} - {c['name']}": c for c in custs}

    with st.form("elig_form"):
        c1, c2, c3 = st.columns(3)
        c_pick = c1.selectbox("اختيار عميل (اختياري)", ["إدخال يدوي"] + list(cust_map.keys()))
        base_c = cust_map.get(c_pick)
        cname = c2.text_input("اسم العميل", value=base_c["name"] if base_c else "عميل جديد")
        sector = c3.selectbox("القطاع", ["حكومي", "خاص", "متقاعد"], index=["حكومي", "خاص", "متقاعد"].index(base_c["sector"]) if base_c else 0)

        c4, c5, c6, c7 = st.columns(4)
        salary = c4.number_input("الراتب الشهري", min_value=0.0, value=float(base_c["salary"]) if base_c else 15000.0, step=500.0)
        installments = c5.number_input("الأقساط القائمة", min_value=0.0, value=float(base_c["installments"]) if base_c else 2000.0, step=200.0)
        obligations = c6.number_input("التزامات أخرى", min_value=0.0, value=float(base_c["obligations"]) if base_c else 0.0, step=200.0)
        simah = c7.selectbox("سمة", ["منتظم", "متأخر بسيط", "متعثر"])

        c8, c9, c10 = st.columns(3)
        req_amt = c8.number_input("المبلغ المطلوب", min_value=0.0, value=150000.0, step=5000.0)
        months = c9.slider("المدة (أشهر)", 12, 60, 48, 6)
        ptype = c10.radio("نوع الجهة", ["بنك", "شركة تمويل"], horizontal=True)

        pool = banks if ptype == "بنك" else fins
        p_map = {f"{p['name']} — {p['product']} (APR {p['apr']}%)": p for p in pool}
        p_pick = st.selectbox("الجهة التمويلية", list(p_map.keys()))
        compare_all = st.checkbox("عرض مقارنة مع جميع البنوك وشركات التمويل النشطة", value=True)

        if st.form_submit_button("احتساب كشف الأهلية وحفظه", use_container_width=True):
            chosen_p = p_map[p_pick]
            res = assess_financing(cname.strip() or "عميل", sector, simah, salary, installments, obligations, req_amt, months, chosen_p)
            conn.execute(
                """INSERT INTO assessments (created_at, customer_name, sector, simah, salary, obligations, dbr_pct, available_installment,
                   provider_kind, provider_name, product, requested_amount, max_eligible_amount, approved_estimate, months, apr,
                   monthly_installment, admin_fee, total_profit, total_repayment, net_received, eligible, reason)
                   VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                (
                    res["created_at"], res["customer_name"], res["sector"], res["simah"], res["salary"], res["obligations"],
                    res["dbr_pct"], res["available_installment"], res["provider_kind"], res["provider_name"], res["product"],
                    res["requested_amount"], res["max_eligible_amount"], res["approved_estimate"], res["months"], res["apr"],
                    res["monthly_installment"], res["admin_fee"], res["total_profit"], res["total_repayment"], res["net_received"],
                    res["eligible"], res["reason"],
                ),
            )
            conn.commit()
            st.session_state["last_assessment"] = res
            if compare_all:
                all_p = list(banks) + list(fins)
                st.session_state["last_comparison"] = [
                    assess_financing(cname.strip() or "عميل", sector, simah, salary, installments, obligations, req_amt, months, p)
                    for p in all_p
                ]

    if "last_assessment" in st.session_state:
        r = st.session_state["last_assessment"]
        badge = "✅ مؤهل" if r["eligible"] else "❌ غير مؤهل"
        st.markdown(
            f"""
            <div class="rpt-box">
                <h4 style="margin:0;">{html.escape(org['name'])} — تقرير كشف أهلية التمويل: {badge}</h4>
                <hr/>
                <p><strong>العميل:</strong> {html.escape(r['customer_name'])} | <strong>القطاع:</strong> {r['sector']} | <strong>سمة:</strong> {r['simah']}</p>
                <p><strong>الراتب:</strong> {r['salary']:,.2f} | <strong>الالتزامات:</strong> {r['obligations']:,.2f} | <strong>نسبة التحمل:</strong> {r['dbr_pct']}% (الحد: {r['dbr_limit_pct']}%) | <strong>القسط المتاح:</strong> {r['available_installment']:,.2f}</p>
                <p><strong>الجهة:</strong> {r['provider_kind']} — {html.escape(r['provider_name'])} ({html.escape(r['product'])}) | <strong>APR:</strong> {r['apr']}% | <strong>المدة:</strong> {r['months']} شهر</p>
                <p><strong>المطلوب:</strong> {r['requested_amount']:,.2f} | <strong>الحد الأقصى التقديري:</strong> {r['max_eligible_amount']:,.2f} | <strong>التمويل المقدر:</strong> {r['approved_estimate']:,.2f}</p>
                <p><strong>القسط الشهري:</strong> {r['monthly_installment']:,.2f} | <strong>الرسوم الإدارية:</strong> {r['admin_fee']:,.2f} | <strong>إجمالي الربح:</strong> {r['total_profit']:,.2f} | <strong>إجمالي السداد:</strong> {r['total_repayment']:,.2f} | <strong>صافي النازل:</strong> {r['net_received']:,.2f}</p>
                <p><strong>النتيجة:</strong> {html.escape(r['reason'])}</p>
            </div>
            """,
            unsafe_allow_html=True,
        )
        df_single = pd.DataFrame([r])
        st.download_button("⬇️ تصدير التقرير CSV", df_single.to_csv(index=False).encode("utf-8-sig"), "eligibility_report.csv", "text/csv")

    if "last_comparison" in st.session_state:
        st.subheader("مقارنة البنوك وشركات التمويل")
        df_cmp = pd.DataFrame(st.session_state["last_comparison"])[["provider_kind", "provider_name", "status_text", "apr", "available_installment", "approved_estimate", "monthly_installment", "net_received"]]
        st.dataframe(df_cmp, use_container_width=True)

# ==============================================================================
# 4. البنوك وشركات التمويل (CRUD كامل)
# ==============================================================================
elif nav == "providers":
    df_p = pd.read_sql_query("SELECT * FROM providers ORDER BY kind, name", conn)
    st.dataframe(df_p, use_container_width=True)
    t1, t2, t3 = st.tabs(["➕ إضافة جهة", "✏️ تعديل جهة", "🗑️ حذف جهة"])
    with t1:
        with st.form("p_add"):
            kind = st.selectbox("النوع", ["bank", "finance"], format_func=lambda k: "بنك" if k == "bank" else "شركة تمويل")
            name = st.text_input("اسم الجهة")
            prod = st.text_input("المنتج", value="التمويل الشخصي")
            c1, c2, c3, c4 = st.columns(4)
            min_s = c1.number_input("الحد الأدنى للراتب", value=4500.0)
            apr = c2.number_input("APR %", value=4.5)
            max_m = c3.number_input("أقصى مدة (أشهر)", value=60)
            max_a = c4.number_input("الحد الأقصى للمبلغ", value=1500000.0)
            if st.form_submit_button("حفظ") and name.strip():
                conn.execute("INSERT INTO providers (kind, name, product, min_salary, apr, max_months, max_amount, active) VALUES (?,?,?,?,?,?,?,1)", (kind, name.strip(), prod.strip(), min_s, apr, int(max_m), max_a))
                conn.commit()
                st.rerun()
    with t2:
        if not df_p.empty:
            pid = st.selectbox("اختر جهة", df_p["id"].tolist(), format_func=lambda i: df_p.loc[df_p["id"] == i, "name"].iloc[0], key="ped")
            row = df_p[df_p["id"] == pid].iloc[0]
            with st.form("p_edit"):
                apr = st.number_input("APR %", value=float(row["apr"]), key="pe_apr")
                min_s = st.number_input("الحد الأدنى للراتب", value=float(row["min_salary"]), key="pe_min")
                act = st.checkbox("نشط", value=bool(row["active"]))
                if st.form_submit_button("تحديث"):
                    conn.execute("UPDATE providers SET apr=?, min_salary=?, active=? WHERE id=?", (apr, min_s, 1 if act else 0, int(pid)))
                    conn.commit()
                    st.rerun()
    with t3:
        if not df_p.empty:
            did = st.selectbox("اختر جهة للحذف", df_p["id"].tolist(), format_func=lambda i: df_p.loc[df_p["id"] == i, "name"].iloc[0], key="pdel")
            if st.button("حذف الجهة", key="pdel_btn"):
                conn.execute("DELETE FROM providers WHERE id=?", (int(did),))
                conn.commit()
                st.rerun()

# ==============================================================================
# 5. السندات (قبض / صرف — CRUD + ترحيل)
# ==============================================================================
elif nav == "vouchers":
    accs = conn.execute("SELECT code, name FROM accounts ORDER BY code").fetchall()
    acc_opts = {f"{a['code']} - {a['name']}": a["code"] for a in accs}
    df_v = pd.read_sql_query("SELECT * FROM vouchers ORDER BY id DESC", conn)
    st.dataframe(df_v, use_container_width=True)

    t1, t2, t3 = st.tabs(["➕ إضافة سند", "✏️ تعديل / ترحيل / إلغاء", "🗑️ حذف مسودة"])
    with t1:
        with st.form("v_add", clear_on_submit=True):
            c1, c2, c3, c4 = st.columns(4)
            kind = c1.selectbox("النوع", ["receipt", "payment"], format_func=lambda k: "سند قبض" if k == "receipt" else "سند صرف")
            v_no = c2.text_input("رقم السند", value=f"{'RV' if kind=='receipt' else 'PV'}-{conn.execute('SELECT COUNT(*) FROM vouchers').fetchone()[0]+1:04d}")
            party = c3.text_input("العميل / المستفيد")
            amt = c4.number_input("المبلغ", min_value=0.0, step=100.0)
            c5, c6, c7 = st.columns(3)
            method = c5.selectbox("الطريقة", ["نقداً", "تحويل بنكي", "شبكة / POS"])
            acc_c = acc_opts[c6.selectbox("حساب الصندوق/البنك/الشبكة", list(acc_opts.keys()))]
            off_c = acc_opts[c7.selectbox("الحساب المقابل", list(acc_opts.keys()), index=min(6, len(acc_opts) - 1))]
            desc = st.text_input("البيان")
            status = st.selectbox("الحالة", ["Draft", "Posted"])
            if st.form_submit_button("حفظ السند") and amt > 0 and party.strip():
                conn.execute("INSERT INTO vouchers (voucher_no, kind, v_date, party, amount, method, acc_code, offset_code, description, status, created_by) VALUES (?,?,?,?,?,?,?,?,?,?,?)", (v_no.strip(), kind, date.today().isoformat(), party.strip(), amt, method, acc_c, off_c, desc.strip(), status, user["username"]))
                conn.commit()
                st.rerun()
    with t2:
        if not df_v.empty:
            vid = st.selectbox("اختر سنداً", df_v["id"].tolist(), format_func=lambda i: df_v.loc[df_v["id"] == i, "voucher_no"].iloc[0], key="ved")
            row = df_v[df_v["id"] == vid].iloc[0]
            with st.form("v_edit"):
                amt = st.number_input("المبلغ", value=float(row["amount"]), key="ve_amt")
                desc = st.text_input("البيان", value=row["description"] or "", key="ve_desc")
                status = st.selectbox("الحالة", ["Draft", "Posted", "Cancelled"], index=["Draft", "Posted", "Cancelled"].index(row["status"]))
                if st.form_submit_button("تحديث السند"):
                    conn.execute("UPDATE vouchers SET amount=?, description=?, status=? WHERE id=?", (amt, desc.strip(), status, int(vid)))
                    conn.commit()
                    st.rerun()
    with t3:
        drafts = df_v[df_v["status"] == "Draft"] if not df_v.empty else pd.DataFrame()
        if not drafts.empty:
            did = st.selectbox("اختر مسودة للحذف", drafts["id"].tolist(), format_func=lambda i: drafts.loc[drafts["id"] == i, "voucher_no"].iloc[0], key="vdel")
            if st.button("حذف المسودة", key="vdel_btn"):
                conn.execute("DELETE FROM vouchers WHERE id=? AND status='Draft'", (int(did),))
                conn.commit()
                st.rerun()

# ==============================================================================
# 6. القيود اليومية (CRUD كامل)
# ==============================================================================
elif nav == "journals":
    accs = conn.execute("SELECT code, name FROM accounts ORDER BY code").fetchall()
    acc_opts = {f"{a['code']} - {a['name']}": a["code"] for a in accs}
    df_j = pd.read_sql_query("SELECT * FROM journal_entries ORDER BY id DESC", conn)
    st.dataframe(df_j, use_container_width=True)
    with st.form("j_add", clear_on_submit=True):
        c1, c2, c3, c4 = st.columns(4)
        jv_no = c1.text_input("رقم القيد", value=f"JV-{conn.execute('SELECT COUNT(*) FROM journal_entries').fetchone()[0]+1:04d}")
        dr = acc_opts[c2.selectbox("مدين", list(acc_opts.keys()))]
        cr = acc_opts[c3.selectbox("دائن", list(acc_opts.keys()), index=min(5, len(acc_opts) - 1))]
        amt = c4.number_input("المبلغ", min_value=0.0, step=100.0)
        desc = st.text_input("البيان")
        if st.form_submit_button("إضافة وترحيل قيد") and amt > 0 and dr != cr:
            conn.execute("INSERT INTO journal_entries (jv_no, j_date, debit_code, credit_code, amount, description, status, created_by) VALUES (?,?,?,?,?,?,'Posted',?)", (jv_no.strip(), date.today().isoformat(), dr, cr, amt, desc.strip(), user["username"]))
            conn.commit()
            st.rerun()
    if not df_j.empty:
        jid = st.selectbox("حذف قيد", df_j["id"].tolist(), format_func=lambda i: df_j.loc[df_j["id"] == i, "jv_no"].iloc[0], key="jdel")
        if st.button("حذف القيد المحدد"):
            conn.execute("DELETE FROM journal_entries WHERE id=?", (int(jid),))
            conn.commit()
            st.rerun()

# ==============================================================================
# 7. شجرة الحسابات والتقارير
# ==============================================================================
elif nav == "accounts":
    df_a = pd.read_sql_query("SELECT * FROM accounts ORDER BY code", conn)
    df_a["current_balance"] = df_a["code"].map(lambda c: round(bals.get(c, 0.0), 2))
    st.dataframe(df_a, use_container_width=True)
    with st.form("a_add"):
        c1, c2, c3, c4, c5 = st.columns(5)
        code = c1.text_input("الكود")
        name = c2.text_input("الاسم")
        atype = c3.selectbox("النوع", ["أصول", "خصوم", "حقوق ملكية", "إيرادات", "مصروفات"])
        btype = c4.selectbox("الطبيعة", ["مدين", "دائن"])
        open_b = c5.number_input("رصيد افتتاحي", value=0.0)
        if st.form_submit_button("إضافة/تحديث حساب") and code.strip() and name.strip():
            conn.execute("INSERT OR REPLACE INTO accounts (code, name, acc_type, bal_type, opening_bal) VALUES (?,?,?,?,?)", (code.strip(), name.strip(), atype, btype, open_b))
            conn.commit()
            st.rerun()
    st.download_button("⬇️ تصدير ميزان المراجعة CSV", df_a.to_csv(index=False).encode("utf-8-sig"), "trial_balance.csv", "text/csv")

# ==============================================================================
# 8. الشركاء (CRUD كامل)
# ==============================================================================
elif nav == "partners":
    df_pt = pd.read_sql_query("SELECT * FROM partners ORDER BY id", conn)
    st.dataframe(df_pt, use_container_width=True)
    with st.form("pt_add"):
        c1, c2, c3, c4 = st.columns(4)
        name = c1.text_input("اسم الشريك")
        phone = c2.text_input("الجوال")
        pct = c3.number_input("النسبة %", min_value=0.0, max_value=100.0, value=10.0)
        cap = c4.number_input("رأس المال", min_value=0.0, step=5000.0)
        if st.form_submit_button("إضافة شريك") and name.strip():
            conn.execute("INSERT INTO partners (name, phone, share_pct, capital, withdrawn) VALUES (?,?,?,?,0)", (name.strip(), phone.strip(), pct, cap))
            conn.commit()
            st.rerun()
    if not df_pt.empty:
        pid = st.selectbox("حذف شريك", df_pt["id"].tolist(), format_func=lambda i: df_pt.loc[df_pt["id"] == i, "name"].iloc[0])
        if st.button("حذف الشريك"):
            conn.execute("DELETE FROM partners WHERE id=?", (int(pid),))
            conn.commit()
            st.rerun()

# ==============================================================================
# 9. المستخدمون (CRUD كامل)
# ==============================================================================
elif nav == "users":
    if user["role"] != "Admin":
        st.error("للمدير فقط.")
    else:
        df_u = pd.read_sql_query("SELECT id, username, role, active, must_change_pw, last_login FROM users ORDER BY id", conn)
        st.dataframe(df_u, use_container_width=True)
        with st.form("u_add"):
            c1, c2, c3 = st.columns(3)
            nu = c1.text_input("مستخدم جديد")
            npw = c2.text_input("كلمة مرور", type="password")
            nrole = c3.selectbox("الدور", ["Accountant", "Admin"])
            if st.form_submit_button("إضافة مستخدم") and nu.strip() and len(npw) >= 8:
                conn.execute("INSERT INTO users (username, password_hash, role, active, must_change_pw) VALUES (?,?,?,1,1)", (nu.strip(), hash_pw(npw), nrole))
                conn.commit()
                st.rerun()
        uid = st.selectbox("تعديل/حذف مستخدم", df_u["id"].tolist(), format_func=lambda i: df_u.loc[df_u["id"] == i, "username"].iloc[0])
        c1, c2 = st.columns(2)
        if c1.button("تبديل التفعيل"):
            conn.execute("UPDATE users SET active = CASE WHEN active = 1 THEN 0 ELSE 1 END WHERE id=?", (int(uid),))
            conn.commit()
            st.rerun()
        if c2.button("حذف المستخدم") and int(uid) != int(user["id"]):
            conn.execute("DELETE FROM users WHERE id=?", (int(uid),))
            conn.commit()
            st.rerun()

# ==============================================================================
# 10. الإعدادات ورابط الإدارة المباشر للتقارير
# ==============================================================================
elif nav == "settings":
    with st.form("org_upd"):
        name = st.text_input("اسم المكتب", value=org["name"])
        cr = st.text_input("السجل التجاري", value=org["cr_number"])
        phone = st.text_input("الجوال", value=org["phone"])
        addr = st.text_input("العنوان", value=org["address"])
        mgr = st.text_input("اسم المدير", value=org["manager_name"])
        acc = st.text_input("اسم المحاسب", value=org["accountant_name"])
        if st.form_submit_button("حفظ إعدادات المكتب"):
            conn.execute("UPDATE org_settings SET name=?, cr_number=?, phone=?, address=?, manager_name=?, accountant_name=? WHERE id=1", (name.strip(), cr.strip(), phone.strip(), addr.strip(), mgr.strip(), acc.strip()))
            conn.commit()
            st.rerun()

    st.subheader("رابط الإدارة المباشر لرؤية التقارير (قراءة فقط)")
    st.code(f"?report_token={org['mgmt_report_token']}")
    if st.button("تجديد رابط الإدارة"):
        conn.execute("UPDATE org_settings SET mgmt_report_token=? WHERE id=1", (secrets.token_urlsafe(12),))
        conn.commit()
        st.rerun()
