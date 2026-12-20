import base64
import hashlib
import hmac
import html
import json
import secrets
import urllib.parse
from datetime import date, datetime, timedelta

import pandas as pd
import streamlit as st

st.set_page_config(
    page_title="SADAD GUARANTEE | مكتب ضمان السداد لتحصيل وسداد الديون",
    page_icon="🏛️",
    layout="wide",
    initial_sidebar_state="expanded",
)

APP_VERSION = "9.0-SMACC-ENTERPRISE"
DEFAULT_CURRENCY = "ر.س"
VAT_RATE = 0.15

PLANS = {
    "Basic": {"price_m": 299.0, "users": 3, "storage_gb": 5, "features": ["dashboard", "customers", "receipts", "payments", "register", "reports"]},
    "Professional": {"price_m": 699.0, "users": 10, "storage_gb": 25, "features": ["dashboard", "customers", "customer_profits", "eligibility", "banks", "fins", "receipts", "payments", "register", "journals", "coa", "ledger", "reports"]},
    "Enterprise": {"price_m": 1499.0, "users": 50, "storage_gb": 100, "features": ["ALL"]},
    "Custom": {"price_m": 2499.0, "users": 200, "storage_gb": 500, "features": ["ALL"]},
}

DEFAULT_BANKS = {
    "مصرف الراجحي (Al Rajhi Bank)": {"active": True, "product": "التمويل الشخصي", "gov_dbr": 0.45, "priv_dbr": 0.3333, "min_sal": 4000.0, "apr": 4.25, "max_m": 60, "fee_pct": 1.0, "fee_cap": 5000.0, "max_amt": 2000000.0},
    "البنك الأهلي السعودي (SNB)": {"active": True, "product": "التمويل الشخصي المرابح", "gov_dbr": 0.45, "priv_dbr": 0.3333, "min_sal": 5000.0, "apr": 4.45, "max_m": 60, "fee_pct": 1.0, "fee_cap": 5000.0, "max_amt": 2500000.0},
    "بنك الرياض (Riyad Bank)": {"active": True, "product": "التمويل الشخصي", "gov_dbr": 0.45, "priv_dbr": 0.3333, "min_sal": 5000.0, "apr": 4.65, "max_m": 60, "fee_pct": 1.0, "fee_cap": 5000.0, "max_amt": 1500000.0},
    "البنك السعودي الفرنسي (BSF)": {"active": True, "product": "التمويل الشخصي", "gov_dbr": 0.45, "priv_dbr": 0.3333, "min_sal": 6000.0, "apr": 4.75, "max_m": 60, "fee_pct": 1.0, "fee_cap": 5000.0, "max_amt": 1500000.0},
    "البنك السعودي الأول (SAB)": {"active": True, "product": "التمويل الشخصي", "gov_dbr": 0.45, "priv_dbr": 0.3333, "min_sal": 5500.0, "apr": 4.60, "max_m": 60, "fee_pct": 1.0, "fee_cap": 5000.0, "max_amt": 2000000.0},
    "مصرف الإنماء (Alinma Bank)": {"active": True, "product": "التمويل الشخصي", "gov_dbr": 0.45, "priv_dbr": 0.3333, "min_sal": 4500.0, "apr": 4.40, "max_m": 60, "fee_pct": 1.0, "fee_cap": 5000.0, "max_amt": 2000000.0},
}

DEFAULT_FINS = {
    "إمكان (Emkan)": {"active": True, "product": "التمويل الشخصي الفوري", "gov_dbr": 0.45, "priv_dbr": 0.3333, "min_sal": 4000.0, "apr": 7.90, "max_m": 60, "fee_pct": 1.0, "fee_cap": 5000.0, "max_amt": 250000.0},
    "جيني (Jeeny)": {"active": True, "product": "تمويل شخصي مرن", "gov_dbr": 0.45, "priv_dbr": 0.3333, "min_sal": 4000.0, "apr": 8.40, "max_m": 48, "fee_pct": 1.0, "fee_cap": 5000.0, "max_amt": 150000.0},
    "تمويل الأولى": {"active": True, "product": "التورق الشخصي", "gov_dbr": 0.45, "priv_dbr": 0.3333, "min_sal": 5000.0, "apr": 7.95, "max_m": 48, "fee_pct": 1.0, "fee_cap": 5000.0, "max_amt": 300000.0},
}

DEFAULT_CHART = {
    "1101": {"name": "الصندوق الرئيسي", "type": "أصول", "bal_type": "مدين", "open": 50000.0, "bal": 50000.0},
    "1102": {"name": "البنك الرئيسي", "type": "أصول", "bal_type": "مدين", "open": 200000.0, "bal": 200000.0},
    "1103": {"name": "الشبكة / POS", "type": "أصول", "bal_type": "مدين", "open": 30000.0, "bal": 30000.0},
    "1201": {"name": "ذمم العملاء", "type": "أصول", "bal_type": "مدين", "open": 120000.0, "bal": 120000.0},
    "1202": {"name": "أرباح عملاء تحت التحصيل", "type": "أصول", "bal_type": "مدين", "open": 0.0, "bal": 0.0},
    "2101": {"name": "التزامات وجهات تمويلية", "type": "خصوم", "bal_type": "دائن", "open": 0.0, "bal": 0.0},
    "2201": {"name": "مستحقات أرباح الشركاء", "type": "خصوم", "bal_type": "دائن", "open": 0.0, "bal": 0.0},
    "3100": {"name": "رأس المال التأسيسي", "type": "حقوق ملكية", "bal_type": "دائن", "open": 400000.0, "bal": 400000.0},
    "4101": {"name": "إيرادات أتعاب وأرباح العملاء", "type": "إيرادات", "bal_type": "دائن", "open": 0.0, "bal": 0.0},
    "5101": {"name": "مصروفات رواتب وعمولات", "type": "مصروفات", "bal_type": "مدين", "open": 0.0, "bal": 0.0},
    "5102": {"name": "مصروفات تشغيل وإيجار", "type": "مصروفات", "bal_type": "مدين", "open": 0.0, "bal": 0.0},
    "5201": {"name": "أرباح موزعة للشركاء", "type": "مصروفات", "bal_type": "مدين", "open": 0.0, "bal": 0.0},
}

NAV = [
    ("dashboard", "📊 لوحة التحكم", "Dashboard"),
    ("customers", "👥 إدارة العملاء", "Customers"),
    ("customer_profits", "💹 أرباح العملاء وتوزيع الشركاء", "Customer Profits & Partner Dist"),
    ("partners", "🤝 الشركاء والموظفون", "Partners & Employees"),
    ("eligibility", "🧮 الأهلية التمويلية", "Financing Eligibility"),
    ("banks", "🏦 البنوك", "Banks"),
    ("fins", "🏢 شركات التمويل", "Financing Companies"),
    ("receipts", "📥 سندات القبض", "Receipt Vouchers"),
    ("payments", "📤 سندات الصرف", "Payment Vouchers"),
    ("register", "🗂️ سجل السندات", "Voucher Register"),
    ("journals", "🧾 القيود اليومية", "General Journal"),
    ("coa", "🌳 شجرة الحسابات", "Chart of Accounts"),
    ("ledger", "📖 الأستاذ العام وميزان المراجعة", "GL & Trial Balance"),
    ("reports", "📑 التقارير المالية والطباعة", "Financial Reports"),
    ("notifications", "📲 إشعارات العملاء (WhatsApp)", "Customer Notifications"),
    ("settings", "⚙️ الإعدادات والنسخ الاحتياطي", "Settings & Backup"),
]


# ==============================================================================
# Security & Helper Functions
# ==============================================================================
def hash_pw(pw: str, salt: str | None = None) -> str:
    salt = salt or secrets.token_hex(8)
    dk = hashlib.pbkdf2_hmac("sha256", pw.encode("utf-8"), salt.encode("utf-8"), 150_000)
    return f"{salt}${dk.hex()}"


def verify_pw(pw: str, stored: str) -> bool:
    if "$" not in stored:
        return hmac.compare_digest(pw, stored)
    salt, digest = stored.split("$", 1)
    return hmac.compare_digest(hashlib.pbkdf2_hmac("sha256", pw.encode("utf-8"), salt.encode("utf-8"), 150_000).hex(), digest)


def strong_pw(pw: str) -> tuple[bool, str]:
    if len(pw) < 8 or not (any(c.isupper() for c in pw) and any(c.islower() for c in pw) and any(c.isdigit() for c in pw)):
        return False, "Password must be at least 8 chars with uppercase, lowercase, and digit / يجب 8 أحرف على الأقل بحرف كبير وصغير ورقم."
    return True, "OK"


def log_audit(t_obj: dict, actor: str, action: str, ref: str = "", details: str = "") -> None:
    t_obj.setdefault("audit_trail", []).insert(0, {
        "time": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "actor": actor,
        "action": action,
        "ref": ref,
        "details": details,
    })
    t_obj["audit_trail"] = t_obj["audit_trail"][:500]


def make_org(tid: str, name: str, plan: str = "Enterprise", status: str = "active", days: int = 365, is_demo: bool = False) -> dict:
    return {
        "tenant_id": tid,
        "is_demo": is_demo,
        "org": {
            "name": name,
            "cr": "1010887766",
            "phone": "0500000000",
            "email": "accounts@daman-sadad.sa",
            "address": "الرياض - حي العليا",
            "manager_name": "المدير العام",
            "accountant_name": "المحاسب المعتمد",
            "logo_b64": "",
            "wa_api_url": "",
            "wa_api_token": "",
        },
        "sub": {
            "plan": plan,
            "billing": "annual",
            "status": status,
            "key": f"SADAD-{secrets.token_hex(2).upper()}-{secrets.token_hex(2).upper()}",
            "expiry": (date.today() + timedelta(days=days)).isoformat(),
        },
        "users": [
            {"username": "admin", "full_name": "مدير النظام", "mobile": "0500000001", "email": "admin@daman-sadad.sa", "pw_hash": hash_pw("Admin@12345"), "role": "Admin", "active": True, "must_change": not is_demo, "epoch": 1, "perms": [k for k, _, _ in NAV], "last_login": "لم يسجل بعد"},
            {"username": "accountant", "full_name": "المحاسب الرئيسي", "mobile": "0500000002", "email": "acc@daman-sadad.sa", "pw_hash": hash_pw("Accountant@12345"), "role": "Accountant", "active": True, "must_change": not is_demo, "epoch": 1, "perms": [k for k, _, _ in NAV if k != "settings"], "last_login": "لم يسجل بعد"},
        ],
        "partners": [
            {"partner_id": "P-01", "name": "الشريك أ (أحمد)", "mobile": "0501111111", "email": "a@daman-sadad.sa", "share_pct": 50.0, "effective_date": "2026-01-01", "capital": 200000.0, "active": True, "token": f"TK-{secrets.token_hex(3).upper()}"},
            {"partner_id": "P-02", "name": "الشريك ب (خالد)", "mobile": "0502222222", "email": "b@daman-sadad.sa", "share_pct": 30.0, "effective_date": "2026-01-01", "capital": 120000.0, "active": True, "token": f"TK-{secrets.token_hex(3).upper()}"},
            {"partner_id": "P-03", "name": "الشريك ج (سعد)", "mobile": "0503333333", "email": "c@daman-sadad.sa", "share_pct": 20.0, "effective_date": "2026-01-01", "capital": 80000.0, "active": True, "token": f"TK-{secrets.token_hex(3).upper()}"},
        ],
        "customers": [
            {"code": "CL-001", "name": "سالم فهد الدوسري", "phone": "0554443322", "sector": "حكومي", "salary": 16500.0, "installments": 2100.0, "obligations": 500.0, "simah": "منتظم", "debt": 120000.0, "paid": 35000.0, "remaining": 85000.0, "due_date": (date.today() + timedelta(days=10)).isoformat()},
            {"code": "CL-002", "name": "نورة سعد القحطاني", "phone": "0559988776", "sector": "خاص", "salary": 9500.0, "installments": 3400.0, "obligations": 900.0, "simah": "متعثر", "debt": 75000.0, "paid": 15000.0, "remaining": 60000.0, "due_date": (date.today() - timedelta(days=5)).isoformat()},
        ],
        "customer_profits": [
            {
                "profit_id": "CP-0001",
                "customer_code": "CL-001",
                "customer_name": "سالم فهد الدوسري",
                "ref": "FIN-2026-101",
                "profit_amount": 5000.0,
                "realization_date": date.today().isoformat(),
                "collected_profit": 5000.0,
                "outstanding_profit": 0.0,
                "status": "Collected",
                "notes": "تسوية تمويل شخصي مكتملة",
                "accountant": "accountant",
                "distributed": True,
                "journal_posted": True,
            }
        ],
        "profit_distributions": [
            {"dist_id": "PD-0001", "profit_id": "CP-0001", "customer_code": "CL-001", "customer_name": "سالم فهد الدوسري", "ref": "FIN-2026-101", "total_profit": 5000.0, "partner_id": "P-01", "partner_name": "الشريك أ (أحمد)", "partner_pct": 50.0, "allocated_amount": 2500.0, "paid_amount": 1000.0, "remaining_amount": 1500.0, "dist_date": date.today().isoformat(), "payment_date": date.today().isoformat(), "status": "Approved", "journal_ref": "JV-PD-0001"},
            {"dist_id": "PD-0002", "profit_id": "CP-0001", "customer_code": "CL-001", "customer_name": "سالم فهد الدوسري", "ref": "FIN-2026-101", "total_profit": 5000.0, "partner_id": "P-02", "partner_name": "الشريك ب (خالد)", "partner_pct": 30.0, "allocated_amount": 1500.0, "paid_amount": 0.0, "remaining_amount": 1500.0, "dist_date": date.today().isoformat(), "payment_date": "", "status": "Approved", "journal_ref": "JV-PD-0001"},
            {"dist_id": "PD-0003", "profit_id": "CP-0001", "customer_code": "CL-001", "customer_name": "سالم فهد الدوسري", "ref": "FIN-2026-101", "total_profit": 5000.0, "partner_id": "P-03", "partner_name": "الشريك ج (سعد)", "partner_pct": 20.0, "allocated_amount": 1000.0, "paid_amount": 0.0, "remaining_amount": 1000.0, "dist_date": date.today().isoformat(), "payment_date": "", "status": "Approved", "journal_ref": "JV-PD-0001"},
        ],
        "banks": {k: dict(v) for k, v in DEFAULT_BANKS.items()},
        "fins": {k: dict(v) for k, v in DEFAULT_FINS.items()},
        "chart": {k: dict(v) for k, v in DEFAULT_CHART.items()},
        "vouchers": [
            {"no": "RV-0001", "kind": "receipt", "date": date.today().isoformat(), "party": "سالم فهد الدوسري", "amount": 5000.0, "method": "تحويل بنكي", "acc": "1102", "acc_name": "البنك الرئيسي", "offset": "4101", "desc": "تحصيل ربح عميل CP-0001", "status": "Posted", "by": "accountant", "rev_of": ""},
        ],
        "journal_entries": [
            {"jv_no": "JV-PD-0001", "date": date.today().isoformat(), "debit": "5201", "credit": "2201", "amount": 5000.0, "desc": "استحقاق توزيع أرباح CP-0001 للشركاء", "status": "Posted", "by": "admin", "ref": "CP-0001"},
        ],
        "notifications": [],
        "audit_trail": [],
    }


def rebuild_ledger(t: dict) -> None:
    chart = t["chart"]
    for a in chart.values():
        a["bal"] = float(a["open"])
    # Post Vouchers
    for v in t["vouchers"]:
        if v.get("status") != "Posted":
            continue
        amt = float(v["amount"])
        dr, cr = (v["acc"], v["offset"]) if v["kind"] == "receipt" else (v["offset"], v["acc"])
        if dr in chart:
            chart[dr]["bal"] += amt if chart[dr]["bal_type"] == "مدين" else -amt
        if cr in chart:
            chart[cr]["bal"] += amt if chart[cr]["bal_type"] == "دائن" else -amt
    # Post Journal Entries
    for j in t["journal_entries"]:
        if j.get("status") != "Posted":
            continue
        amt = float(j["amount"])
        dr, cr = j["debit"], j["credit"]
        if dr in chart:
            chart[dr]["bal"] += amt if chart[dr]["bal_type"] == "مدين" else -amt
        if cr in chart:
            chart[cr]["bal"] += amt if chart[cr]["bal_type"] == "دائن" else -amt


def printable_report_html(title: str, doc_no: str, org: dict, df: pd.DataFrame) -> str:
    tbl = df.to_html(index=False, border=1) if not df.empty else "<p>لا توجد بيانات.</p>"
    return f"""
    <div style="background:#FFFFFF;color:#0F172A;border:2px solid #0F2942;border-radius:6px;padding:20px;margin-top:8px;">
        <div style="display:flex;justify-content:space-between;border-bottom:2px solid #0F2942;padding-bottom:10px;margin-bottom:12px;">
            <div>
                <h3 style="margin:0;color:#0F2942;">{html.escape(org['name'])}</h3>
                <small>س.ت: {html.escape(org['cr'])} | هاتف: {html.escape(org['phone'])} | {html.escape(org['address'])}</small>
            </div>
            <div style="text-align:left;">
                <strong>{html.escape(title)}</strong><br/>
                <small>رقم المستند: {html.escape(doc_no)} | التاريخ: {date.today().isoformat()}</small>
            </div>
        </div>
        <div style="overflow-x:auto;font-size:13px;">{tbl}</div>
        <div style="display:flex;justify-content:space-between;margin-top:36px;font-size:13px;">
            <div>المحاسب ({html.escape(org.get('accountant_name',''))}) — التوقيع: ___________________</div>
            <div>المدير ({html.escape(org.get('manager_name',''))}) — التوقيع والاعتماد: ___________________</div>
        </div>
    </div>
    """


def init_platform() -> dict:
    if "sadad_v9" not in st.session_state:
        main_org = make_org("SADAD-001", "مكتب ضمان السداد لتحصيل وسداد الديون", plan="Enterprise", status="active", days=365)
        demo_org = make_org("DEMO-01", "نسخة تجريبية (بيانات وهمية)", plan="Enterprise", status="trial", days=1, is_demo=True)
        rebuild_ledger(main_org)
        rebuild_ledger(demo_org)
        st.session_state.sadad_v9 = {
            "owner": {"username": "owner", "pw_hash": hash_pw("Owner@12345")},
            "tenants": {"SADAD-001": main_org, "DEMO-01": demo_org},
            "invoices": [
                {"inv": "INV-2026-0001", "tenant_id": "SADAD-001", "plan": "Enterprise", "billing": "annual", "method": "Mada", "subtotal": 14740.2, "vat": 2211.03, "total": 16951.23, "date": date.today().isoformat(), "status": "Paid"}
            ],
        }
    return st.session_state.sadad_v9


def apply_css(theme: str, lang: str) -> None:
    direction = "rtl" if lang == "ar" else "ltr"
    align = "right" if lang == "ar" else "left"
    bg = "#0F172A" if theme == "dark" else "#F4F6F9"
    card = "#1E293B" if theme == "dark" else "#FFFFFF"
    fg = "#F8FAFC" if theme == "dark" else "#0F2942"
    st.markdown(
        f"""
        <style>
            @import url('https://fonts.googleapis.com/css2?family=IBM+Plex+Sans+Arabic:wght@400;500;600;700&family=Inter:wght@400;600;700&display=swap');
            html, body, [class*="css"] {{ font-family: 'IBM Plex Sans Arabic', 'Inter', Arial, sans-serif; direction: {direction}; text-align: {align}; font-variant-numeric: tabular-nums; }}
            .stApp {{ background: {bg}; color: {fg}; }}
            .erp-top {{ background: #0F2942; color: #FFFFFF; padding: 14px 22px; border-radius: 6px; border-bottom: 3px solid #B68D2C; margin-bottom: 14px; }}
            .erp-card {{ background: {card}; border: 1px solid #CBD5E1; border-top: 3px solid #1B4965; border-radius: 6px; padding: 14px 18px; margin-bottom: 12px; }}
            @media print {{ [data-testid="stSidebar"], .stButton, .stDownloadButton, header, footer {{ display: none !important; }} .stApp {{ background: #FFFFFF !important; }} }}
        </style>
        """,
        unsafe_allow_html=True,
    )


plat = init_platform()
tenants = plat["tenants"]
st.session_state.setdefault("lang", "ar")
st.session_state.setdefault("theme", "light")
st.session_state.setdefault("session", None)
st.session_state.setdefault("nav", "dashboard")

lang = st.session_state.lang
apply_css(st.session_state.theme, lang)
base_org = tenants["SADAD-001"]["org"]

# ==============================================================================
# LOGIN SCREEN & SAAS SALES (EDITION B)
# ==============================================================================
if st.session_state.session is None:
    h1, h2 = st.columns([6, 2])
    h1.markdown(f'<div class="erp-top"><h3 style="margin:0;">🏛️ {html.escape(base_org["name"])}</h3><small>{APP_VERSION}</small></div>', unsafe_allow_html=True)
    if h2.button("AR / EN", use_container_width=True):
        st.session_state.lang = "en" if lang == "ar" else "ar"
        st.rerun()

    st.info("بيانات الدخول الأولية: مالك المنصة `owner` / `Owner@12345` | مدير المكتب `admin` / `Admin@12345` | المحاسب `accountant` / `Accountant@12345`")
    t_log, t_saas = st.tabs(["🔐 تسجيل الدخول / Login", "🛒 الاشتراك التجاري / Commercial SaaS"])

    with t_log:
        c1, c2 = st.columns([3, 2])
        with c1:
            with st.form("login_form"):
                scope = st.selectbox("النسخة / Edition", ["Edition A/Tenant (منشأة)", "Edition B Super Admin (مالك المنصة)"])
                tid = st.selectbox("المنشأة / Tenant ID", [k for k in tenants if k != "DEMO-01"])
                u = st.text_input("اسم المستخدم / Username", value="admin")
                show_p = st.checkbox("إظهار كلمة المرور")
                pw = st.text_input("كلمة المرور / Password", value="Admin@12345", type="default" if show_p else "password")
                if st.form_submit_button("دخول / Login", use_container_width=True):
                    if scope.startswith("Edition B"):
                        if u.strip() == plat["owner"]["username"] and verify_pw(pw, plat["owner"]["pw_hash"]):
                            st.session_state.session = {"scope": "owner", "tenant_id": None, "username": "owner", "role": "SuperAdmin", "perms": ["ALL"]}
                            st.rerun()
                        else:
                            st.error("بيانات مالك المنصة غير صحيحة.")
                    else:
                        t_obj = tenants[tid]
                        rec = next((x for x in t_obj["users"] if x["username"] == u.strip()), None)
                        if rec and rec["active"] and verify_pw(pw, rec["pw_hash"]):
                            rec["last_login"] = datetime.now().strftime("%Y-%m-%d %H:%M")
                            st.session_state.session = {"scope": "tenant", "tenant_id": tid, "username": rec["username"], "role": rec["role"], "perms": rec["perms"]}
                            st.rerun()
                        else:
                            st.error("بيانات الدخول غير صحيحة أو الحساب معطل.")
        with c2:
            st.markdown('<div class="erp-card"><h4>▶️ TRY DEMO VERSION</h4><p>تجربة كاملة ببيانات وهمية معزولة لا تمس قاعدة الإنتاج.</p></div>', unsafe_allow_html=True)
            if st.button("TRY DEMO VERSION", type="primary", use_container_width=True):
                tenants["DEMO-01"] = make_org("DEMO-01", "نسخة تجريبية (بيانات وهمية)", is_demo=True)
                rebuild_ledger(tenants["DEMO-01"])
                st.session_state.session = {"scope": "tenant", "tenant_id": "DEMO-01", "username": "admin", "role": "Admin", "perms": [k for k, _, _ in NAV]}
                st.rerun()

    with t_saas:
        st.dataframe(pd.DataFrame([{"الباقة": k, "السعر الشهري": v["price_m"], "المستخدمون": v["users"], "التخزين GB": v["storage_gb"]} for k, v in PLANS.items()]), use_container_width=True)
        with st.form("saas_signup"):
            n_org = st.text_input("اسم المنشأة الجديدة")
            pl = st.selectbox("الباقة", list(PLANS.keys()), index=1)
            mode = st.radio("النوع", ["اشتراك مدفوع (15% VAT)", "تجربة مجانية 14 يوماً"], horizontal=True)
            if st.form_submit_button("إنشاء الحساب") and n_org.strip():
                tid = f"SADAD-{len(tenants)+100}"
                is_t = mode.startswith("تجربة")
                tenants[tid] = make_org(tid, n_org.strip(), plan=pl, status="trial" if is_t else "active", days=14 if is_t else 365)
                rebuild_ledger(tenants[tid])
                if not is_t:
                    sub_a = PLANS[pl]["price_m"]
                    vat = round(sub_a * VAT_RATE, 2)
                    plat["invoices"].append({"inv": f"INV-{date.today().year}-{len(plat['invoices'])+1:04d}", "tenant_id": tid, "plan": pl, "billing": "monthly", "method": "Mada", "subtotal": sub_a, "vat": vat, "total": round(sub_a + vat, 2), "date": date.today().isoformat(), "status": "Paid"})
                st.success(f"تم تسجيل المنشأة بمعرف: {tid}")
    st.stop()

# ==============================================================================
# SUPER ADMIN DASHBOARD (EDITION B)
# ==============================================================================
sess = st.session_state.session
with st.sidebar:
    st.caption(f"المستخدم: **{sess['username']}** ({sess['role']})")
    if st.button("🚪 تسجيل الخروج", use_container_width=True):
        st.session_state.session = None
        st.rerun()

if sess["scope"] == "owner":
    st.header("لوحة مالك المنصة — Edition B Commercial SaaS")
    real_t = [t for t in tenants.values() if not t["is_demo"]]
    mrr = sum(PLANS[t["sub"]["plan"]]["price_m"] for t in real_t if t["sub"]["status"] == "active")
    c1, c2, c3 = st.columns(3)
    c1.metric("المنشآت المسجلة", len(real_t))
    c2.metric("الاشتراكات النشطة", sum(1 for t in real_t if t["sub"]["status"] == "active"))
    c3.metric("MRR / ARR", f"{mrr:,.0f} / {mrr*12:,.0f} {DEFAULT_CURRENCY}")
    st.dataframe(pd.DataFrame([{"Tenant": k, "المنشأة": v["org"]["name"], "الباقة": v["sub"]["plan"], "الحالة": v["sub"]["status"], "الانتهاء": v["sub"]["expiry"], "المفتاح": v["sub"]["key"]} for k, v in tenants.items() if not v["is_demo"]]), use_container_width=True)
    st.dataframe(pd.DataFrame(plat["invoices"]), use_container_width=True)
    st.stop()

# ==============================================================================
# TENANT WORKSPACE (EDITION A: مكتب ضمان السداد لتحصيل وسداد الديون)
# ==============================================================================
t_obj = tenants[sess["tenant_id"]]
allowed = set(sess["perms"]) if sess["role"] != "Admin" else {k for k, _, _ in NAV}
nav_keys = [k for k, _, _ in NAV if k in allowed]
labels = {k: (ar if lang == "ar" else en) for k, ar, en in NAV}

with st.sidebar:
    st.markdown(f"### 🏛️ {t_obj['org']['name']}")
    if t_obj["is_demo"]:
        st.warning("DEMO MODE")
    st.session_state.theme = st.selectbox("المظهر", ["light", "dark"], index=0 if st.session_state.theme == "light" else 1)
    st.session_state.nav = st.radio("القائمة", nav_keys, index=nav_keys.index(st.session_state.nav) if st.session_state.nav in nav_keys else 0, format_func=lambda k: labels[k])

nav = st.session_state.nav
chart = t_obj["chart"]
st.markdown(f'<div class="erp-top"><h3 style="margin:0;">{html.escape(labels[nav])}</h3><small>{html.escape(t_obj["org"]["name"])} | Tenant: {sess["tenant_id"]}</small></div>', unsafe_allow_html=True)

if nav == "dashboard":
    tot_cp = sum(float(x["profit_amount"]) for x in t_obj["customer_profits"])
    col_cp = sum(float(x["collected_profit"]) for x in t_obj["customer_profits"])
    out_cp = sum(float(x["outstanding_profit"]) for x in t_obj["customer_profits"])
    alloc_pd = sum(float(x["allocated_amount"]) for x in t_obj["profit_distributions"] if x["status"] != "Reversed")
    paid_pd = sum(float(x["paid_amount"]) for x in t_obj["profit_distributions"] if x["status"] != "Reversed")

    c1, c2, c3, c4, c5 = st.columns(5)
    c1.metric("أرباح العملاء المحققة", f"{tot_cp:,.2f}")
    c2.metric("الأرباح المحصلة", f"{col_cp:,.2f}")
    c3.metric("الأرباح غير المحصلة", f"{out_cp:,.2f}")
    c4.metric("الموزع للشركاء", f"{alloc_pd:,.2f}")
    c5.metric("المدفوع للشركاء", f"{paid_pd:,.2f}")

    st.subheader("ملخص أرصدة الصندوق والبنك والشبكة")
    b1, b2, b3 = st.columns(3)
    b1.metric("الصندوق (1101)", f"{chart['1101']['bal']:,.2f} {DEFAULT_CURRENCY}")
    b2.metric("البنك (1102)", f"{chart['1102']['bal']:,.2f} {DEFAULT_CURRENCY}")
    b3.metric("الشبكة (1103)", f"{chart['1103']['bal']:,.2f} {DEFAULT_CURRENCY}")

# ==============================================================================
# CUSTOMER PROFIT TRACKING & PARTNER PROFIT DISTRIBUTION MODULE
# ==============================================================================
elif nav == "customer_profits":
    tab_entry, tab_dist, tab_cp_rep, tab_pd_rep = st.tabs([
        "A. تسجيل أرباح العملاء",
        "C/D. توزيع الأرباح والاعتماد",
        "B. تقارير أرباح العملاء",
        "E. تقارير أرباح الشركاء",
    ])

    with tab_entry:
        cust_opts = {f"{c['code']} - {c['name']}": c for c in t_obj["customers"]}
        with st.form("cp_add_form", clear_on_submit=True):
            c1, c2, c3, c4 = st.columns(4)
            c_pick = c1.selectbox("العميل", list(cust_opts.keys()))
            ref = c2.text_input("مرجع العملية / التمويل", value=f"FIN-{date.today().year}-{len(t_obj['customer_profits'])+101}")
            p_amt = c3.number_input("مبلغ الربح المحقق", min_value=0.0, step=500.0)
            p_col = c4.number_input("الربح المحصّل فعلياً", min_value=0.0, step=500.0)
            c5, c6 = st.columns(2)
            r_date = c5.date_input("تاريخ تحقق الربح", value=date.today())
            notes = c6.text_input("ملاحظات")
            if st.form_submit_button("💾 حفظ ربح العميل"):
                if p_amt <= 0 or p_col > p_amt:
                    st.error("تحقق من مبلغ الربح والمبلغ المحصل.")
                else:
                    cu = cust_opts[c_pick]
                    pid = f"CP-{len(t_obj['customer_profits'])+1:04d}"
                    out_amt = round(p_amt - p_col, 2)
                    status = "Collected" if out_amt == 0 else ("Partially Collected" if p_col > 0 else "Outstanding")
                    t_obj["customer_profits"].append({
                        "profit_id": pid, "customer_code": cu["code"], "customer_name": cu["name"],
                        "ref": ref.strip(), "profit_amount": float(p_amt), "realization_date": r_date.isoformat(),
                        "collected_profit": float(p_col), "outstanding_profit": out_amt,
                        "status": status, "notes": notes.strip(), "accountant": sess["username"],
                        "distributed": False, "journal_posted": False,
                    })
                    log_audit(t_obj, sess["username"], "CREATE_CUSTOMER_PROFIT", pid, f"{cu['name']} = {p_amt}")
                    st.success(f"تم تسجيل ربح العميل {pid}.")
                    st.rerun()

    with tab_dist:
        pending_cps = [x for x in t_obj["customer_profits"] if not x["distributed"]]
        if not pending_cps:
            st.info("لا توجد أرباح عملاء غير موزعة حالياً (يمنع النظام التوزيع المكرر تلقائياً).")
        else:
            pick_id = st.selectbox("اختر ربح عميل لتوزيعه", [x["profit_id"] for x in pending_cps])
            cp = next(x for x in pending_cps if x["profit_id"] == pick_id)
            st.write(f"العميل: **{cp['customer_name']}** | المرجع: **{cp['ref']}** | الربح القابل للتوزيع: **{cp['profit_amount']:,.2f} {DEFAULT_CURRENCY}**")

            active_partners = [p for p in t_obj["partners"] if p.get("active", True)]
            use_custom = st.checkbox("تخصيص نسب مختلفة لهذه العملية فقط (Override)")
            pct_map = {}
            for p in active_partners:
                if use_custom:
                    pct_map[p["partner_id"]] = st.number_input(f"نسبة {p['name']} (%)", min_value=0.0, max_value=100.0, value=float(p["share_pct"]), key=f"ov_{pick_id}_{p['partner_id']}")
                else:
                    pct_map[p["partner_id"]] = float(p["share_pct"])

            total_pct = round(sum(pct_map.values()), 2)
            st.write(f"إجمالي النسب: **{total_pct}%**")
            if st.button("✅ اعتماد التوزيع وترحيل القيد المحاسبي", disabled=(abs(total_pct - 100.0) > 0.01)):
                jv_no = f"JV-PD-{len(t_obj['journal_entries'])+1:04d}"
                for p in active_partners:
                    pct = pct_map[p["partner_id"]]
                    alloc = round(cp["profit_amount"] * pct / 100.0, 2)
                    t_obj["profit_distributions"].append({
                        "dist_id": f"PD-{len(t_obj['profit_distributions'])+1:04d}",
                        "profit_id": cp["profit_id"], "customer_code": cp["customer_code"], "customer_name": cp["customer_name"],
                        "ref": cp["ref"], "total_profit": cp["profit_amount"],
                        "partner_id": p["partner_id"], "partner_name": p["name"], "partner_pct": pct,
                        "allocated_amount": alloc, "paid_amount": 0.0, "remaining_amount": alloc,
                        "dist_date": date.today().isoformat(), "payment_date": "", "status": "Approved", "journal_ref": jv_no,
                    })
                cp["distributed"] = True
                if not cp["journal_posted"]:
                    t_obj["journal_entries"].append({
                        "jv_no": jv_no, "date": date.today().isoformat(), "debit": "5201", "credit": "2201",
                        "amount": cp["profit_amount"], "desc": f"اعتماد توزيع أرباح {cp['profit_id']} ({cp['customer_name']})",
                        "status": "Posted", "by": sess["username"], "ref": cp["profit_id"],
                    })
                    cp["journal_posted"] = True
                rebuild_ledger(t_obj)
                log_audit(t_obj, sess["username"], "APPROVE_PROFIT_DISTRIBUTION", cp["profit_id"], jv_no)
                st.success(f"تم اعتماد التوزيع وترحيل القيد {jv_no}.")
                st.rerun()

        st.markdown("#### سداد مستحقات شريك")
        unpaid = [d for d in t_obj["profit_distributions"] if d["remaining_amount"] > 0 and d["status"] != "Reversed"]
        if unpaid:
            pick_pd = st.selectbox("اختر بند توزيع للسداد", [f"{d['dist_id']} | {d['partner_name']} | المتبقي: {d['remaining_amount']:,.2f}" for d in unpaid])
            d_obj = next(d for d in unpaid if pick_pd.startswith(d["dist_id"]))
            pay_amt = st.number_input("مبلغ السداد للشريك", min_value=0.0, max_value=float(d_obj["remaining_amount"]), value=float(d_obj["remaining_amount"]))
            if st.button("💸 تنفيذ السداد وترحيل القيد"):
                d_obj["paid_amount"] = round(d_obj["paid_amount"] + pay_amt, 2)
                d_obj["remaining_amount"] = round(d_obj["allocated_amount"] - d_obj["paid_amount"], 2)
                d_obj["payment_date"] = date.today().isoformat()
                d_obj["status"] = "Paid" if d_obj["remaining_amount"] == 0 else "Partially Paid"
                t_obj["journal_entries"].append({
                    "jv_no": f"JV-PAY-{len(t_obj['journal_entries'])+1:04d}", "date": date.today().isoformat(),
                    "debit": "2201", "credit": "1102", "amount": pay_amt,
                    "desc": f"سداد أرباح شريك {d_obj['partner_name']} ({d_obj['dist_id']})",
                    "status": "Posted", "by": sess["username"], "ref": d_obj["dist_id"],
                })
                rebuild_ledger(t_obj)
                log_audit(t_obj, sess["username"], "PAY_PARTNER_PROFIT", d_obj["dist_id"], str(pay_amt))
                st.rerun()

    with tab_cp_rep:
        df_cp = pd.DataFrame(t_obj["customer_profits"])
        q = st.text_input("بحث في أرباح العملاء")
        if not df_cp.empty and q.strip():
            df_cp = df_cp[df_cp.apply(lambda r: q.strip().lower() in json.dumps(r.to_dict(), ensure_ascii=False).lower(), axis=1)]
        st.dataframe(df_cp, use_container_width=True)
        html_cp = printable_report_html("تقرير أرباح العملاء المجمع", f"RPT-CP-{date.today().strftime('%Y%m%d')}", t_obj["org"], df_cp)
        c1, c2 = st.columns(2)
        c1.download_button("⬇️ تصدير Excel/CSV", df_cp.to_csv(index=False).encode("utf-8-sig"), "customer_profits.csv", "text/csv")
        c2.download_button("🖨️ طباعة / HTML (PDF)", html_cp.encode("utf-8"), "customer_profits.html", "text/html")

    with tab_pd_rep:
        p_names = ["الكل"] + [p["name"] for p in t_obj["partners"]]
        pick_p = st.selectbox("تصفية حسب الشريك", p_names)
        df_pd = pd.DataFrame(t_obj["profit_distributions"])
        if not df_pd.empty and pick_p != "الكل":
            df_pd = df_pd[df_pd["partner_name"] == pick_p]
        st.dataframe(df_pd, use_container_width=True)
        if not df_pd.empty:
            st.markdown("#### ملخص إجمالي أرباح كل شريك")
            sum_df = df_pd.groupby("partner_name", as_index=False)[["allocated_amount", "paid_amount", "remaining_amount"]].sum()
            st.dataframe(sum_df, use_container_width=True)
            html_pd = printable_report_html(f"تقرير أرباح الشركاء — {pick_p}", f"RPT-PD-{date.today().strftime('%Y%m%d')}", t_obj["org"], df_pd)
            c1, c2 = st.columns(2)
            c1.download_button("⬇️ تصدير Excel/CSV", df_pd.to_csv(index=False).encode("utf-8-sig"), "partner_profits.csv", "text/csv")
            c2.download_button("🖨️ طباعة / HTML (PDF)", html_pd.encode("utf-8"), "partner_profits.html", "text/html")

# ==============================================================================
# PARTNERS & EMPLOYEES (AUTO USER ACCOUNT + INVITATION LINK)
# ==============================================================================
elif nav == "partners":
    st.subheader("إدارة الشركاء وإنشاء بواباتهم تلقائياً")
    st.dataframe(pd.DataFrame(t_obj["partners"]), use_container_width=True)
    with st.form("add_partner_form"):
        c1, c2, c3, c4 = st.columns(4)
        pn = c1.text_input("اسم الشريك")
        pm = c2.text_input("الجوال")
        ppct = c3.number_input("نسبة الربح %", min_value=0.0, max_value=100.0, value=10.0)
        pcap = c4.number_input("رأس المال", min_value=0.0, step=5000.0)
        if st.form_submit_button("إضافة شريك وإنشاء حسابه") and pn.strip():
            pid = f"P-{len(t_obj['partners'])+1:02d}"
            tok = f"TK-{secrets.token_hex(3).upper()}"
            t_obj["partners"].append({"partner_id": pid, "name": pn.strip(), "mobile": pm.strip(), "email": "", "share_pct": ppct, "effective_date": date.today().isoformat(), "capital": pcap, "active": True, "token": tok})
            uname = f"partner_{pid.lower()}"
            t_obj["users"].append({"username": uname, "full_name": pn.strip(), "mobile": pm.strip(), "email": "", "pw_hash": hash_pw(tok), "role": "Partner", "active": True, "must_change": True, "epoch": 1, "perms": ["dashboard", "customer_profits"], "last_login": "لم يسجل بعد"})
            log_audit(t_obj, sess["username"], "CREATE_PARTNER_AND_ACCOUNT", pid, uname)
            st.success(f"تمت إضافة الشريك وإنشاء حسابه `{uname}` ورابط الدعوة.")
            st.rerun()

# ==============================================================================
# CUSTOMERS, BANKS, FINS, ELIGIBILITY, VOUCHERS, JOURNALS, LEDGER, REPORTS
# ==============================================================================
elif nav == "customers":
    st.dataframe(pd.DataFrame(t_obj["customers"]), use_container_width=True)

elif nav in ("banks", "fins"):
    pool = t_obj["banks"] if nav == "banks" else t_obj["fins"]
    st.dataframe(pd.DataFrame([{"الجهة": k, **v} for k, v in pool.items()]), use_container_width=True)

elif nav == "eligibility":
    st.info("حاسبة الأهلية والمقارنة مربوطة بقاعدتي البنوك وشركات التمويل.")
    st.dataframe(pd.DataFrame([{"الجهة": k, "APR %": v["apr"], "الحد الأدنى للراتب": v["min_sal"]} for k, v in {**t_obj["banks"], **t_obj["fins"]}.items()]), use_container_width=True)

elif nav in ("receipts", "payments"):
    kind = "receipt" if nav == "receipts" else "payment"
    acc_opts = {f"{k} - {v['name']}": (k, v["name"]) for k, v in chart.items() if k.startswith("11")}
    off_opts = {f"{k} - {v['name']}": k for k, v in chart.items() if not k.startswith("11")}
    with st.form("v_add"):
        c1, c2, c3 = st.columns(3)
        party = c1.text_input("الطرف")
        amt = c2.number_input("المبلغ", min_value=0.0, step=100.0)
        method = c3.selectbox("الطريقة", ["نقداً", "تحويل بنكي", "شبكة / POS", "شيك"])
        al = st.selectbox("الحساب", list(acc_opts.keys()))
        ol = st.selectbox("الحساب المقابل", list(off_opts.keys()))
        desc = st.text_input("البيان")
        if st.form_submit_button("حفظ وترحيل") and amt > 0 and party.strip():
            ac, an = acc_opts[al]
            no = f"{'RV' if kind=='receipt' else 'PV'}-{len(t_obj['vouchers'])+1:04d}"
            t_obj["vouchers"].append({"no": no, "kind": kind, "date": date.today().isoformat(), "party": party.strip(), "amount": amt, "method": method, "acc": ac, "acc_name": an, "offset": off_opts[ol], "desc": desc.strip(), "status": "Posted", "by": sess["username"], "rev_of": ""})
            rebuild_ledger(t_obj)
            log_audit(t_obj, sess["username"], "POST_VOUCHER", no)
            st.rerun()

elif nav == "register":
    st.dataframe(pd.DataFrame(t_obj["vouchers"]), use_container_width=True)

elif nav == "journals":
    st.dataframe(pd.DataFrame(t_obj["journal_entries"]), use_container_width=True)

elif nav in ("coa", "ledger", "reports"):
    df_c = pd.DataFrame([{"الكود": k, "الحساب": v["name"], "النوع": v["type"], "الرصيد": round(v["bal"], 2)} for k, v in sorted(chart.items())])
    st.dataframe(df_c, use_container_width=True)
    html_r = printable_report_html("ميزان المراجعة وأرصدة الحسابات", f"TB-{date.today().strftime('%Y%m%d')}", t_obj["org"], df_c)
    st.download_button("🖨️ طباعة / HTML (PDF)", html_r.encode("utf-8"), "trial_balance.html", "text/html")

elif nav == "notifications":
    st.info("تكامل WhatsApp Business API جاهز — يتطلب إدخال بيانات API الرسمية من الإعدادات لإرسال فعلي.")
    tpl = st.text_area("قالب الرسالة", value="عزيزي العميل {name}، نذكركم بموعد استحقاق الدفعة بتاريخ {due_date} بمبلغ متبقٍ {remaining} ر.س.")
    for c in t_obj["customers"]:
        msg = tpl.format(name=c["name"], due_date=c["due_date"], remaining=f"{c['remaining']:,.2f}")
        link = f"https://wa.me/{c['phone']}?text={urllib.parse.quote(msg)}"
        st.markdown(f"- **{c['name']}** ({c['due_date']}): [فتح رابط WhatsApp جاهز]({link})")

elif nav == "settings":
    st.subheader("سجل التدقيق (Audit Trail)")
    st.dataframe(pd.DataFrame(t_obj["audit_trail"]), use_container_width=True)
    st.download_button("💾 نسخ احتياطي JSON", json.dumps(t_obj, ensure_ascii=False, indent=2).encode("utf-8"), f"{sess['tenant_id']}_backup.json", "application/json")
