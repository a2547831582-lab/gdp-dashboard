import base64
import hashlib
import hmac
import html
import json
import secrets
from datetime import date, datetime, timedelta

import pandas as pd
import streamlit as st

st.set_page_config(
    page_title="سداد | نظام المحاسبة والتمويل",
    page_icon="🏦",
    layout="wide",
    initial_sidebar_state="expanded",
)

APP_VERSION = "6.0-SMACC-PRO"
DEFAULT_CURRENCY = "ر.س"

# ==============================================================================
# 1. الأمان والتشفير
# ==============================================================================
def hash_pw(password: str, salt: str | None = None) -> str:
    salt = salt or secrets.token_hex(8)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), 150_000)
    return f"{salt}${dk.hex()}"


def verify_pw(password: str, stored: str) -> bool:
    if "$" not in stored:
        return hmac.compare_digest(password, stored)
    salt, digest = stored.split("$", 1)
    cand = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), 150_000).hex()
    return hmac.compare_digest(cand, digest)


def check_pw_strength(pw: str) -> tuple[bool, str]:
    if len(pw) < 8:
        return False, "يجب أن تكون كلمة المرور 8 أحرف على الأقل."
    if not (any(c.isupper() for c in pw) and any(c.islower() for c in pw) and any(c.isdigit() for c in pw)):
        return False, "يجب أن تحتوي على حرف كبير وصغير ورقم."
    return True, "قوية"


# ==============================================================================
# 2. البيانات الافتراضية (البنوك وشركات التمويل القابلة للتعديل)
# ==============================================================================
DEFAULT_BANKS = {
    "مصرف الراجحي": {"sector_gov_dbr": 0.45, "sector_priv_dbr": 0.3333, "min_salary": 4000.0, "apr": 4.25, "max_months": 60, "product": "التمويل الشخصي الميسر"},
    "البنك الأهلي السعودي (SNB)": {"sector_gov_dbr": 0.45, "sector_priv_dbr": 0.3333, "min_salary": 5000.0, "apr": 4.45, "max_months": 60, "product": "التمويل الشخصي المرابح"},
    "بنك الرياض": {"sector_gov_dbr": 0.45, "sector_priv_dbr": 0.3333, "min_salary": 5000.0, "apr": 4.65, "max_months": 60, "product": "التمويل الشخصي"},
    "البنك السعودي الفرنسي": {"sector_gov_dbr": 0.45, "sector_priv_dbr": 0.3333, "min_salary": 6000.0, "apr": 4.75, "max_months": 60, "product": "التمويل الشخصي"},
    "البنك السعودي الأول (SAB)": {"sector_gov_dbr": 0.45, "sector_priv_dbr": 0.3333, "min_salary": 5500.0, "apr": 4.60, "max_months": 60, "product": "التمويل الشخصي"},
    "مصرف الإنماء": {"sector_gov_dbr": 0.45, "sector_priv_dbr": 0.3333, "min_salary": 4500.0, "apr": 4.40, "max_months": 60, "product": "التمويل الشخصي"},
    "بنك البلاد": {"sector_gov_dbr": 0.45, "sector_priv_dbr": 0.3333, "min_salary": 4500.0, "apr": 4.35, "max_months": 60, "product": "التمويل الشخصي"},
    "البنك العربي الوطني": {"sector_gov_dbr": 0.45, "sector_priv_dbr": 0.3333, "min_salary": 5000.0, "apr": 4.70, "max_months": 60, "product": "التمويل الشخصي"},
    "بنك الجزيرة": {"sector_gov_dbr": 0.45, "sector_priv_dbr": 0.3333, "min_salary": 4500.0, "apr": 4.55, "max_months": 60, "product": "التمويل الشخصي"},
}

DEFAULT_FIN_COMPANIES = {
    "إمكان (Emkan)": {"sector_gov_dbr": 0.45, "sector_priv_dbr": 0.3333, "min_salary": 4000.0, "apr": 7.90, "max_months": 60, "product": "التمويل الشخصي الفوري"},
    "جيني (Jeeny)": {"sector_gov_dbr": 0.45, "sector_priv_dbr": 0.3333, "min_salary": 4000.0, "apr": 8.40, "max_months": 48, "product": "تمويل شخصي مرن"},
    "تمويل الأولى": {"sector_gov_dbr": 0.45, "sector_priv_dbr": 0.3333, "min_salary": 5000.0, "apr": 7.95, "max_months": 48, "product": "التورق الشخصي"},
    "سلفة للتمويل": {"sector_gov_dbr": 0.45, "sector_priv_dbr": 0.3333, "min_salary": 4000.0, "apr": 8.90, "max_months": 36, "product": "تمويل ميسر"},
}

DEFAULT_CHART = {
    "1101": {"name": "الصندوق الرئيسي", "type": "أصول", "balance_type": "مدين", "opening_balance": 40000.0, "balance": 40000.0},
    "1102": {"name": "البنك الرئيسي", "type": "أصول", "balance_type": "مدين", "opening_balance": 160000.0, "balance": 160000.0},
    "1103": {"name": "الشبكة / POS", "type": "أصول", "balance_type": "مدين", "opening_balance": 20000.0, "balance": 20000.0},
    "1201": {"name": "ذمم العملاء (المديونيات)", "type": "أصول", "balance_type": "مدين", "opening_balance": 0.0, "balance": 0.0},
    "2101": {"name": "الموردون والجهات التمويلية", "type": "خصوم", "balance_type": "دائن", "opening_balance": 0.0, "balance": 0.0},
    "3100": {"name": "رأس المال التأسيسي", "type": "حقوق ملكية", "balance_type": "دائن", "opening_balance": 220000.0, "balance": 220000.0},
    "4101": {"name": "إيرادات أتعاب التحصيل والتسوية", "type": "إيرادات", "balance_type": "دائن", "opening_balance": 0.0, "balance": 0.0},
    "5101": {"name": "مصروفات رواتب وعمولات", "type": "مصروفات", "balance_type": "مدين", "opening_balance": 0.0, "balance": 0.0},
    "5102": {"name": "مصروفات تشغيل وإيجار", "type": "مصروفات", "balance_type": "مدين", "opening_balance": 0.0, "balance": 0.0},
}

MODULES = [
    ("dashboard", "📊 لوحة التحكم", "Dashboard"),
    ("customers", "👥 العملاء", "Customers"),
    ("eligibility", "🧮 الأهلية التمويلية", "Eligibility"),
    ("providers", "🏦 البنوك والتمويل", "Providers"),
    ("receipts", "📥 سندات القبض", "Receipt Vouchers"),
    ("payments", "📤 سندات الصرف", "Payment Vouchers"),
    ("journals", "🧾 القيود اليومية", "Journal Entries"),
    ("ledger", "📖 الأستاذ العام", "General Ledger"),
    ("cash_bank_pos", "💳 الصندوق والبنك والشبكة", "Cash / Bank / POS"),
    ("reports", "📑 التقارير المالية", "Financial Reports"),
    ("partners", "🤝 الشركاء والأرباح", "Partners & Profit"),
    ("users", "👤 إدارة المستخدمين", "User Management"),
    ("settings", "⚙️ الإعدادات وكلمة المرور", "Settings"),
]


def init_app_state() -> dict:
    if "sadad_v6" not in st.session_state:
        st.session_state.sadad_v6 = {
            "org": {
                "name": "مكتب ضمان السداد لتحصيل الديون",
                "cr": "1010887766",
                "phone": "0500000000",
                "email": "accounts@daman-sadad.sa",
                "address": "الرياض - حي العليا",
                "logo_b64": "",
            },
            "users": [
                {
                    "username": "admin",
                    "password_hash": hash_pw("Admin@12345"),
                    "role": "Admin",
                    "active": True,
                    "must_change_pw": True,
                    "failed_attempts": 0,
                    "locked": False,
                    "session_epoch": 1,
                    "permissions": [m[0] for m in MODULES],
                    "last_login": "لم يسجل بعد",
                    "pw_history": [],
                },
                {
                    "username": "accountant",
                    "password_hash": hash_pw("Accountant@12345"),
                    "role": "Accountant",
                    "active": True,
                    "must_change_pw": True,
                    "failed_attempts": 0,
                    "locked": False,
                    "session_epoch": 1,
                    "permissions": ["dashboard", "customers", "eligibility", "receipts", "payments", "journals", "ledger", "cash_bank_pos", "reports", "settings"],
                    "last_login": "لم يسجل بعد",
                    "pw_history": [],
                },
            ],
            "banks": {k: dict(v) for k, v in DEFAULT_BANKS.items()},
            "finance_companies": {k: dict(v) for k, v in DEFAULT_FIN_COMPANIES.items()},
            "chart": {k: dict(v) for k, v in DEFAULT_CHART.items()},
            "customers": [
                {"code": "CL-001", "name": "سالم فهد الدوسري", "phone": "0554443322", "sector": "حكومي", "salary": 16000.0, "installments": 2200.0, "obligations": 500.0, "simah": "منتظم", "debt": 110000.0, "paid": 25000.0, "remaining": 85000.0}
            ],
            "vouchers": [],
            "journal": [],
            "partners": [
                {"name": "الشريك الأول", "phone": "0501111111", "share_pct": 40.0, "capital": 80000.0, "withdrawn": 0.0, "token": "P-SADAD01"},
                {"name": "الشريك الثاني", "phone": "0502222222", "share_pct": 30.0, "capital": 70000.0, "withdrawn": 0.0, "token": "P-SADAD02"},
                {"name": "الشريك الثالث", "phone": "0503333333", "share_pct": 30.0, "capital": 70000.0, "withdrawn": 0.0, "token": "P-SADAD03"},
            ],
            "eligibility_reports": [],
        }
    return st.session_state.sadad_v6


def rebuild_ledger(db: dict) -> None:
    chart = db["chart"]
    for acc in chart.values():
        acc["balance"] = float(acc.get("opening_balance", 0.0))
    journal = []
    for i, v in enumerate(db["vouchers"], start=1):
        amt = float(v["amount"])
        dr, cr = v["debit_acc"], v["credit_acc"]
        if dr in chart:
            a = chart[dr]
            a["balance"] = a["balance"] + amt if a["balance_type"] == "مدين" else a["balance"] - amt
        if cr in chart:
            a = chart[cr]
            a["balance"] = a["balance"] + amt if a["balance_type"] == "دائن" else a["balance"] - amt
        journal.append({
            "رقم القيد": v["voucher_no"],
            "التاريخ": v["date"],
            "النوع": v["type"],
            "الطرف": v["party"],
            "مدين": dr,
            "دائن": cr,
            "المبلغ": round(amt, 2),
            "البيان": v["desc"],
            "المحاسب": v["created_by"],
        })
    db["journal"] = journal


def apply_theme(theme_mode: str, lang: str) -> None:
    direction = "rtl" if lang == "ar" else "ltr"
    align = "right" if lang == "ar" else "left"
    bg = "#0F172A" if theme_mode == "dark" else "#F4F6F9"
    card = "#1E293B" if theme_mode == "dark" else "#FFFFFF"
    fg = "#F8FAFC" if theme_mode == "dark" else "#0F2942"
    st.markdown(
        f"""
        <style>
            @import url('https://fonts.googleapis.com/css2?family=IBM+Plex+Sans+Arabic:wght@400;500;600;700&family=Inter:wght@400;600;700&display=swap');
            html, body, [class*="css"] {{
                font-family: 'IBM Plex Sans Arabic', 'Inter', Arial, sans-serif;
                direction: {direction};
                text-align: {align};
                font-variant-numeric: tabular-nums;
            }}
            .stApp {{ background: {bg}; color: {fg}; }}
            .smacc-bar {{
                background: #0F2942;
                color: #FFFFFF;
                padding: 14px 20px;
                border-radius: 6px;
                border-bottom: 3px solid #B68D2C;
                margin-bottom: 14px;
            }}
            .smacc-panel {{
                background: {card};
                border: 1px solid #CBD5E1;
                border-top: 3px solid #1B4965;
                border-radius: 6px;
                padding: 14px 18px;
                margin-bottom: 12px;
            }}
            .report-sheet {{
                background: #FFFFFF;
                color: #0F172A;
                border: 1.5px solid #0F2942;
                border-radius: 6px;
                padding: 20px;
                margin-top: 10px;
            }}
            @media print {{
                [data-testid="stSidebar"], .stButton, .stDownloadButton, header, footer {{ display: none !important; }}
                .stApp {{ background: #FFFFFF !important; }}
            }}
        </style>
        """,
        unsafe_allow_html=True,
    )


def calculate_financing_report(
    customer_name: str,
    salary: float,
    installments: float,
    obligations: float,
    simah_status: str,
    sector: str,
    desired_amount: float,
    months: int,
    product: str,
    provider_type: str,
    provider_name: str,
    cfg: dict,
) -> dict:
    total_obligations = float(installments) + float(obligations)
    dbr_cap = cfg["sector_gov_dbr"] if sector == "حكومي" else cfg["sector_priv_dbr"]
    max_installment = float(salary) * dbr_cap
    available_income = max(0.0, max_installment - total_obligations)
    current_dbr_pct = (total_obligations / float(salary) * 100.0) if salary > 0 else 0.0

    eff_months = max(1, min(int(months), int(cfg["max_months"])))
    monthly_rate = (float(cfg["apr"]) / 100.0) / 12.0
    factor = ((1.0 - (1.0 + monthly_rate) ** (-eff_months)) / monthly_rate) if monthly_rate > 0 else float(eff_months)
    max_estimated_financing = available_income * factor

    meets_salary = float(salary) >= float(cfg["min_salary"])
    simah_ok = simah_status != "متعثر"
    eligible = available_income > 0 and meets_salary and simah_ok

    approved_estimate = min(float(desired_amount), max_estimated_financing) if eligible else 0.0
    est_monthly_installment = (approved_estimate / factor) if (factor > 0 and approved_estimate > 0) else 0.0
    total_repayment = est_monthly_installment * eff_months
    total_profit = max(0.0, total_repayment - approved_estimate)

    return {
        "date": date.today().isoformat(),
        "customer_name": customer_name,
        "salary": round(float(salary), 2),
        "installments": round(float(installments), 2),
        "obligations": round(float(obligations), 2),
        "total_obligations": round(total_obligations, 2),
        "current_dbr_pct": round(current_dbr_pct, 2),
        "available_income": round(available_income, 2),
        "simah_status": simah_status,
        "sector": sector,
        "provider_type": provider_type,
        "provider_name": provider_name,
        "product": product or cfg.get("product", "تمويل شخصي"),
        "requested_amount": round(float(desired_amount), 2),
        "max_estimated_financing": round(max_estimated_financing, 2),
        "approved_estimate": round(approved_estimate, 2),
        "months": eff_months,
        "apr": float(cfg["apr"]),
        "est_monthly_installment": round(est_monthly_installment, 2),
        "total_profit": round(total_profit, 2),
        "total_repayment": round(total_repayment, 2),
        "eligible": eligible,
        "status_label": "مؤهل مبدئياً" if eligible else "غير مؤهل حالياً",
    }


def render_financing_report(rep: dict, org: dict) -> None:
    sheet_html = f"""
    <div class="report-sheet">
        <div style="display:flex;justify-content:space-between;border-bottom:2px solid #0F2942;padding-bottom:10px;margin-bottom:14px;">
            <div>
                <h3 style="margin:0;color:#0F2942;">{html.escape(org['name'])}</h3>
                <small>سجل تجاري: {html.escape(org['cr'])} | هاتف: {html.escape(org['phone'])}</small>
            </div>
            <div style="text-align:left;">
                <strong>تقرير الأهلية وحساب التمويل</strong><br/>
                <small>التاريخ: {rep['date']} | الحالة: {html.escape(rep['status_label'])}</small>
            </div>
        </div>
        <table style="width:100%;border-collapse:collapse;font-size:14px;" border="1" cellpadding="6">
            <tr><th style="background:#F1F5F9;">العميل</th><td>{html.escape(rep['customer_name'])}</td><th style="background:#F1F5F9;">القطاع / سمة</th><td>{html.escape(rep['sector'])} / {html.escape(rep['simah_status'])}</td></tr>
            <tr><th style="background:#F1F5F9;">الراتب الشهري</th><td>{rep['salary']:,.2f} {DEFAULT_CURRENCY}</td><th style="background:#F1F5F9;">إجمالي الالتزامات الشهرية</th><td>{rep['total_obligations']:,.2f} {DEFAULT_CURRENCY}</td></tr>
            <tr><th style="background:#F1F5F9;">نسبة العبء الحالية (DBR)</th><td>{rep['current_dbr_pct']:.2f}%</td><th style="background:#F1F5F9;">الدخل الشهري المتاح للقسط</th><td>{rep['available_income']:,.2f} {DEFAULT_CURRENCY}</td></tr>
            <tr><th style="background:#F1F5F9;">الجهة المختارة</th><td>{html.escape(rep['provider_type'])} — {html.escape(rep['provider_name'])}</td><th style="background:#F1F5F9;">المنتج التمويلي</th><td>{html.escape(rep['product'])}</td></tr>
            <tr><th style="background:#F1F5F9;">المبلغ المطلوب</th><td>{rep['requested_amount']:,.2f} {DEFAULT_CURRENCY}</td><th style="background:#F1F5F9;">التمويل المقدر / المعتمد مبدئياً</th><td><strong>{rep['approved_estimate']:,.2f} {DEFAULT_CURRENCY}</strong> (الحد الأقصى: {rep['max_estimated_financing']:,.2f})</td></tr>
            <tr><th style="background:#F1F5F9;">المدة (أشهر)</th><td>{rep['months']} شهر</td><th style="background:#F1F5F9;">القسط الشهري التقديري</th><td>{rep['est_monthly_installment']:,.2f} {DEFAULT_CURRENCY}</td></tr>
            <tr><th style="background:#F1F5F9;">إجمالي الربح التقديري</th><td>{rep['total_profit']:,.2f} {DEFAULT_CURRENCY}</td><th style="background:#F1F5F9;">إجمالي السداد</th><td>{rep['total_repayment']:,.2f} {DEFAULT_CURRENCY}</td></tr>
        </table>
        <div style="display:flex;justify-content:space-between;margin-top:28px;font-size:13px;">
            <div>توقيع المحاسب: ______________________</div>
            <div>اعتماد المدير العام: ______________________</div>
        </div>
    </div>
    """
    st.markdown(sheet_html, unsafe_allow_html=True)
    df_rep = pd.DataFrame([rep])
    c1, c2 = st.columns(2)
    c1.download_button("⬇️ تصدير التقرير CSV", df_rep.to_csv(index=False).encode("utf-8-sig"), f"financing_{rep['customer_name']}.csv", "text/csv")
    c2.download_button("⬇️ تحميل التقرير للطباعة HTML", sheet_html.encode("utf-8"), f"financing_{rep['customer_name']}.html", "text/html")


db = init_app_state()
st.session_state.setdefault("lang", "ar")
st.session_state.setdefault("theme", "light")
st.session_state.setdefault("auth_user", None)
st.session_state.setdefault("nav", "dashboard")

lang = st.session_state.lang
apply_theme(st.session_state.theme, lang)
org = db["org"]

# ==============================================================================
# 3. شاشة الدخول الفورية والفعالة
# ==============================================================================
if st.session_state.auth_user is None:
    top1, top2 = st.columns([6, 2])
    top1.markdown(f'<div class="smacc-bar"><h3 style="margin:0;">🏦 {html.escape(org["name"])}</h3><small>نظام محاسبة وتسوية وتمويل — {APP_VERSION}</small></div>', unsafe_allow_html=True)
    with top2:
        if st.button("English / العربية", use_container_width=True):
            st.session_state.lang = "en" if lang == "ar" else "ar"
            st.rerun()

    st.info("بيانات الدخول الأولية الجاهزة: المدير `admin` / `Admin@12345` — المحاسب `accountant` / `Accountant@12345` (يُنصح بتغييرها فوراً بعد أول دخول).")

    with st.form("login_form"):
        username = st.text_input("اسم المستخدم / Username", value="admin")
        show_pw = st.checkbox("إظهار كلمة المرور / Show Password")
        password = st.text_input("كلمة المرور / Password", value="Admin@12345", type="default" if show_pw else "password")
        submit_login = st.form_submit_button("🔐 تسجيل الدخول / Login", use_container_width=True)

        if submit_login:
            u = username.strip()
            rec = next((x for x in db["users"] if x["username"] == u), None)
            if not rec:
                st.error("اسم المستخدم غير موجود.")
            elif not rec.get("active", True):
                st.error("الحساب معطل.")
            elif rec.get("locked", False):
                st.error("الحساب مقفل؛ يرجى التواصل مع المدير.")
            elif verify_pw(password, rec["password_hash"]):
                rec["failed_attempts"] = 0
                rec["last_login"] = datetime.now().strftime("%Y-%m-%d %H:%M")
                rec["session_epoch"] += 1
                st.session_state.auth_user = {
                    "username": rec["username"],
                    "role": rec["role"],
                    "epoch": rec["session_epoch"],
                    "permissions": list(rec["permissions"]),
                }
                st.rerun()
            else:
                rec["failed_attempts"] = int(rec.get("failed_attempts", 0)) + 1
                if rec["failed_attempts"] >= 5:
                    rec["locked"] = True
                st.error("كلمة المرور غير صحيحة.")
    st.stop()

# ==============================================================================
# 4. التحقق من الجلسة وإجبار تغيير كلمة المرور المؤقتة
# ==============================================================================
auth = st.session_state.auth_user
user_obj = next((x for x in db["users"] if x["username"] == auth["username"]), None)
if not user_obj or auth["epoch"] != user_obj["session_epoch"]:
    st.session_state.auth_user = None
    st.rerun()

if user_obj.get("must_change_pw"):
    st.warning("تنبيه أمني: يجب تغيير كلمة المرور المؤقتة قبل متابعة العمل في النظام.")
    with st.form("force_pw_change"):
        cur_p = st.text_input("كلمة المرور الحالية", type="password")
        new_p = st.text_input("كلمة المرور الجديدة", type="password")
        conf_p = st.text_input("تأكيد كلمة المرور الجديدة", type="password")
        if st.form_submit_button("💾 حفظ كلمة المرور الجديدة"):
            if not verify_pw(cur_p, user_obj["password_hash"]):
                st.error("كلمة المرور الحالية غير صحيحة.")
            elif new_p != conf_p:
                st.error("تأكيد كلمة المرور غير مطابق.")
            else:
                ok, msg = check_pw_strength(new_p)
                if not ok:
                    st.error(msg)
                else:
                    user_obj["pw_history"].insert(0, datetime.now().strftime("%Y-%m-%d %H:%M"))
                    user_obj["password_hash"] = hash_pw(new_p)
                    user_obj["must_change_pw"] = False
                    user_obj["session_epoch"] += 1
                    st.session_state.auth_user = None
                    st.success("تم تحديث كلمة المرور بنجاح؛ أعد تسجيل الدخول.")
                    st.rerun()
    st.stop()

# ==============================================================================
# 5. القائمة الجانبية والترويسة (أيقونات واضحة وصلاحيات فعلية)
# ==============================================================================
allowed = set(auth["permissions"]) if auth["role"] != "Admin" else {m[0] for m in MODULES}
nav_options = [m[0] for m in MODULES if m[0] in allowed]
nav_labels = {m[0]: (m[1] if lang == "ar" else m[2]) for m in MODULES}

with st.sidebar:
    st.markdown(f"### 🏦 {org['name']}")
    st.caption(f"المستخدم: **{auth['username']}** ({auth['role']})")
    st.session_state.theme = st.selectbox("المظهر", ["light", "dark"], index=0 if st.session_state.theme == "light" else 1)
    selected_nav = st.radio("الوحدات المحاسبية", nav_options, format_func=lambda k: nav_labels[k], help="اختر القسم المطلوب")
    st.markdown("---")
    if st.button("🚪 تسجيل الخروج", use_container_width=True, help="إنهاء الجلسة الحالية"):
        st.session_state.auth_user = None
        st.rerun()

st.markdown(f'<div class="smacc-bar"><h3 style="margin:0;">{html.escape(nav_labels[selected_nav])}</h3><small>{html.escape(org["name"])} | آخر دخول: {user_obj["last_login"]}</small></div>', unsafe_allow_html=True)

chart = db["chart"]
rev_tot = sum(float(v["balance"]) for k, v in chart.items() if k.startswith("4"))
exp_tot = sum(float(v["balance"]) for k, v in chart.items() if k.startswith("5"))
net_profit = rev_tot - exp_tot
cash_tot = float(chart["1101"]["balance"]) + float(chart["1102"]["balance"]) + float(chart["1103"]["balance"])

# ==============================================================================
# 6. الوحدات التشغيلية
# ==============================================================================
if selected_nav == "dashboard":
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("💳 السيولة (صندوق/بنك/شبكة)", f"{cash_tot:,.2f} {DEFAULT_CURRENCY}")
    c2.metric("📥 إجمالي الإيرادات", f"{rev_tot:,.2f} {DEFAULT_CURRENCY}")
    c3.metric("📈 صافي الربح", f"{net_profit:,.2f} {DEFAULT_CURRENCY}")
    c4.metric("👥 عدد العملاء", len(db["customers"]))
    st.subheader("🧾 آخر القيود المرحلة")
    st.dataframe(pd.DataFrame(db["journal"][-10:]), use_container_width=True)

elif selected_nav == "customers":
    with st.form("add_customer_form", clear_on_submit=True):
        c1, c2, c3, c4 = st.columns(4)
        cname = c1.text_input("اسم العميل")
        cphone = c2.text_input("الجوال")
        csec = c3.selectbox("القطاع", ["حكومي", "خاص"])
        csal = c4.number_input("الراتب الشهري", min_value=0.0, step=500.0)
        c5, c6, c7, c8 = st.columns(4)
        cinst = c5.number_input("الأقساط الحالية", min_value=0.0, step=200.0)
        cobl = c6.number_input("التزامات أخرى", min_value=0.0, step=200.0)
        csimah = c7.selectbox("سمة", ["منتظم", "متأخر بسيط", "متعثر"])
        cdebt = c8.number_input("إجمالي الدين", min_value=0.0, step=1000.0)
        if st.form_submit_button("➕ حفظ العميل"):
            if cname.strip():
                db["customers"].append({
                    "code": f"CL-{len(db['customers'])+1:03d}",
                    "name": cname.strip(),
                    "phone": cphone.strip(),
                    "sector": csec,
                    "salary": float(csal),
                    "installments": float(cinst),
                    "obligations": float(cobl),
                    "simah": csimah,
                    "debt": float(cdebt),
                    "paid": 0.0,
                    "remaining": float(cdebt),
                })
                st.success("تمت إضافة العميل.")
                st.rerun()
    st.dataframe(pd.DataFrame(db["customers"]), use_container_width=True)

elif selected_nav == "providers":
    col_b, col_f = st.columns(2)
    with col_b:
        st.subheader("🏦 قائمة البنوك (قابلة للبحث والتعديل)")
        b_search = st.text_input("بحث في البنوك", key="b_search")
        b_names = [k for k in db["banks"] if b_search.strip().lower() in k.lower()]
        st.dataframe(pd.DataFrame([{"البنك": k, **v} for k, v in db["banks"].items() if k in b_names]), use_container_width=True)
        with st.form("add_bank"):
            bn = st.text_input("اسم البنك")
            bapr = st.number_input("النسبة السنوية %", min_value=0.0, value=4.5)
            bmin = st.number_input("الحد الأدنى للراتب", min_value=0.0, value=4500.0)
            bprod = st.text_input("المنتج التمويلي", value="التمويل الشخصي")
            if st.form_submit_button("➕ إضافة / تحديث بنك") and bn.strip():
                db["banks"][bn.strip()] = {"sector_gov_dbr": 0.45, "sector_priv_dbr": 0.3333, "min_salary": float(bmin), "apr": float(bapr), "max_months": 60, "product": bprod.strip()}
                st.rerun()
        del_b = st.selectbox("حذف بنك", [""] + list(db["banks"].keys()))
        if del_b and st.button("🗑️ حذف البنك المختار"):
            db["banks"].pop(del_b, None)
            st.rerun()

    with col_f:
        st.subheader("🏢 قائمة شركات التمويل (قابلة للبحث والتعديل)")
        f_search = st.text_input("بحث في شركات التمويل", key="f_search")
        f_names = [k for k in db["finance_companies"] if f_search.strip().lower() in k.lower()]
        st.dataframe(pd.DataFrame([{"شركة التمويل": k, **v} for k, v in db["finance_companies"].items() if k in f_names]), use_container_width=True)
        with st.form("add_fin"):
            fn = st.text_input("اسم شركة التمويل")
            fapr = st.number_input("النسبة السنوية %", min_value=0.0, value=8.0, key="fapr")
            fmin = st.number_input("الحد الأدنى للراتب", min_value=0.0, value=4000.0, key="fmin")
            fprod = st.text_input("المنتج التمويلي", value="التمويل الفوري", key="fprod")
            if st.form_submit_button("➕ إضافة / تحديث شركة تمويل") and fn.strip():
                db["finance_companies"][fn.strip()] = {"sector_gov_dbr": 0.45, "sector_priv_dbr": 0.3333, "min_salary": float(fmin), "apr": float(fapr), "max_months": 48, "product": fprod.strip()}
                st.rerun()
        del_f = st.selectbox("حذف شركة تمويل", [""] + list(db["finance_companies"].keys()))
        if del_f and st.button("🗑️ حذف شركة التمويل المختارة"):
            db["finance_companies"].pop(del_f, None)
            st.rerun()

elif selected_nav == "eligibility":
    customer_names = [c["name"] for c in db["customers"]]
    with st.form("eligibility_calc_form"):
        c1, c2, c3 = st.columns(3)
        cust_pick = c1.selectbox("اختيار عميل مسجل", ["عميل جديد"] + customer_names)
        cust_name = c2.text_input("اسم العميل", value="" if cust_pick == "عميل جديد" else cust_pick)
        sector = c3.selectbox("قطاع العمل", ["حكومي", "خاص"])

        c4, c5, c6, c7 = st.columns(4)
        salary = c4.number_input("الراتب الشهري", min_value=0.0, value=15000.0, step=500.0)
        installments = c5.number_input("الأقساط الشهرية القائمة", min_value=0.0, value=2000.0, step=200.0)
        obligations = c6.number_input("التزامات مالية أخرى", min_value=0.0, value=0.0, step=200.0)
        simah = c7.selectbox("تقرير سمة (الائتماني)", ["منتظم", "متأخر بسيط", "متعثر"])

        c8, c9, c10 = st.columns(3)
        desired_amt = c8.number_input("المبلغ التمويلي المطلوب", min_value=0.0, value=150000.0, step=5000.0)
        months = c9.slider("مدة التمويل (أشهر)", min_value=12, max_value=60, value=48, step=6)
        provider_type = c10.radio("نوع الجهة", ["بنك", "شركة تمويل"], horizontal=True)

        search_q = st.text_input("بحث سريع عن بنك أو شركة تمويل")
        pool = db["banks"] if provider_type == "بنك" else db["finance_companies"]
        filtered = [k for k in pool.keys() if search_q.strip().lower() in k.lower()] or list(pool.keys())
        p1, p2 = st.columns(2)
        provider_name = p1.selectbox("الجهة التمويلية المختارة", filtered)
        product_name = p2.text_input("المنتج التمويلي", value=pool[provider_name].get("product", "تمويل شخصي"))

        run_calc = st.form_submit_button("🧮 احتساب الأهلية وإصدار التقرير", use_container_width=True)
        if run_calc:
            final_name = cust_name.strip() or (cust_pick if cust_pick != "عميل جديد" else "عميل غير مسمى")
            rep = calculate_financing_report(
                customer_name=final_name,
                salary=salary,
                installments=installments,
                obligations=obligations,
                simah_status=simah,
                sector=sector,
                desired_amount=desired_amt,
                months=months,
                product=product_name,
                provider_type=provider_type,
                provider_name=provider_name,
                cfg=pool[provider_name],
            )
            db["eligibility_reports"].insert(0, rep)
            st.session_state["last_fin_report"] = rep

    if "last_fin_report" in st.session_state:
        render_financing_report(st.session_state["last_fin_report"], org)

elif selected_nav in ("receipts", "payments", "journals"):
    default_v = {"receipts": "سند قبض", "payments": "سند صرف", "journals": "قيد يومية"}[selected_nav]
    acc_opts = {f"{k} - {v['name']}": k for k, v in sorted(chart.items())}
    with st.form("voucher_form", clear_on_submit=True):
        c1, c2, c3, c4 = st.columns(4)
        vtype = c1.selectbox("نوع السند", ["سند قبض", "سند صرف", "قيد يومية"], index=["سند قبض", "سند صرف", "قيد يومية"].index(default_v))
        vdate = c2.date_input("التاريخ", value=date.today())
        party = c3.text_input("اسم العميل / المستفيد")
        amt = c4.number_input("المبلغ", min_value=0.0, step=100.0)
        c5, c6, c7 = st.columns(3)
        dr_k = c5.selectbox("حساب مدين", list(acc_opts.keys()))
        cr_k = c6.selectbox("حساب دائن", list(acc_opts.keys()), index=min(6, len(acc_opts) - 1))
        desc = c7.text_input("البيان")
        if st.form_submit_button("💾 حفظ وترحيل السند") and amt > 0:
            v_no = f"V-{len(db['vouchers'])+1:04d}"
            db["vouchers"].append({
                "voucher_no": v_no,
                "date": vdate.isoformat(),
                "type": vtype,
                "party": party.strip(),
                "debit_acc": acc_opts[dr_k],
                "credit_acc": acc_opts[cr_k],
                "amount": float(amt),
                "desc": desc.strip(),
                "created_by": auth["username"],
            })
            rebuild_ledger(db)
            st.success(f"تم ترحيل السند {v_no}.")
            st.rerun()
    st.dataframe(pd.DataFrame(db["journal"]), use_container_width=True)

elif selected_nav in ("ledger", "cash_bank_pos", "reports"):
    rows = [{"الحساب": k, "الاسم": v["name"], "النوع": v["type"], "الرصيد": round(float(v["balance"]), 2)} for k, v in sorted(chart.items())]
    df_acc = pd.DataFrame(rows)
    st.dataframe(df_acc, use_container_width=True)
    st.download_button("⬇️ تصدير التقرير CSV", df_acc.to_csv(index=False).encode("utf-8-sig"), "accounting_report.csv", "text/csv")

elif selected_nav == "partners":
    p_rows = [{"الشريك": p["name"], "النسبة %": p["share_pct"], "رأس المال": p["capital"], "حصة الربح المقدرة": round(net_profit * p["share_pct"] / 100.0, 2), "المسحوبات": p["withdrawn"]} for p in db["partners"]]
    st.dataframe(pd.DataFrame(p_rows), use_container_width=True)

elif selected_nav == "users":
    if auth["role"] != "Admin":
        st.error("إدارة المستخدمين متاحة لمدير النظام فقط.")
    else:
        st.dataframe(pd.DataFrame([{"المستخدم": u["username"], "الدور": u["role"], "نشط": u["active"], "مقفل": u["locked"], "إجبار التغيير": u["must_change_pw"], "آخر دخول": u["last_login"]} for u in db["users"]]), use_container_width=True)
        with st.form("create_user_form"):
            c1, c2, c3 = st.columns(3)
            nu = c1.text_input("اسم مستخدم محاسب جديد")
            npw = c2.text_input("كلمة مرور أولية", type="password")
            nrole = c3.selectbox("الدور", ["Accountant", "Admin"])
            nperms = st.multiselect("الصلاحيات", [m[0] for m in MODULES], default=["dashboard", "customers", "eligibility", "receipts", "payments", "reports"])
            if st.form_submit_button("➕ إنشاء مستخدم") and nu.strip() and npw:
                ok, msg = check_pw_strength(npw)
                if ok:
                    db["users"].append({"username": nu.strip(), "password_hash": hash_pw(npw), "role": nrole, "active": True, "must_change_pw": True, "failed_attempts": 0, "locked": False, "session_epoch": 1, "permissions": nperms, "last_login": "لم يسجل بعد", "pw_history": []})
                    st.rerun()
                else:
                    st.error(msg)
        pick_u = st.selectbox("إدارة مستخدم", [u["username"] for u in db["users"]])
        u_rec = next(u for u in db["users"] if u["username"] == pick_u)
        b1, b2, b3 = st.columns(3)
        if b1.button("تفعيل / تعطيل"): u_rec["active"] = not u_rec["active"]; st.rerun()
        if b2.button("فك القفل"): u_rec["locked"] = False; u_rec["failed_attempts"] = 0; st.rerun()
        if b3.button("إعادة تعيين كلمة مرور"):
            tmp = "Temp@12345"
            u_rec["password_hash"] = hash_pw(tmp)
            u_rec["must_change_pw"] = True
            u_rec["session_epoch"] += 1
            st.info(f"تمت إعادة التعيين إلى `{tmp}` مع إجبار التغيير عند الدخول.")

elif selected_nav == "settings":
    st.subheader("🔑 تغيير كلمة المرور")
    with st.form("self_pw_form"):
        cur = st.text_input("كلمة المرور الحالية", type="password")
        nw = st.text_input("كلمة المرور الجديدة", type="password")
        cf = st.text_input("تأكيد كلمة المرور الجديدة", type="password")
        if st.form_submit_button("💾 حفظ كلمة المرور"):
            if not verify_pw(cur, user_obj["password_hash"]):
                st.error("كلمة المرور الحالية غير صحيحة.")
            elif nw != cf:
                st.error("غير متطابقة.")
            else:
                ok, msg = check_pw_strength(nw)
                if not ok:
                    st.error(msg)
                else:
                    user_obj["password_hash"] = hash_pw(nw)
                    user_obj["must_change_pw"] = False
                    user_obj["session_epoch"] += 1
                    st.session_state.auth_user = None
                    st.success("تم التغيير بنجاح.")
                    st.rerun()

    st.subheader("🏢 بيانات المنشأة")
    with st.form("org_form"):
        c1, c2 = st.columns(2)
        oname = c1.text_input("اسم المنشأة", value=org["name"])
        ocr = c2.text_input("السجل التجاري", value=org["cr"])
        logo = st.file_uploader("الشعار", type=["png", "jpg", "jpeg"])
        if st.form_submit_button("حفظ المنشأة"):
            org["name"] = oname.strip() or org["name"]
            org["cr"] = ocr.strip()
            if logo:
                org["logo_b64"] = base64.b64encode(logo.getvalue()).decode("utf-8")
            st.rerun()

    st.download_button("💾 نسخ احتياطي JSON", json.dumps(db, ensure_ascii=False, indent=2).encode("utf-8"), f"sadad_backup_{date.today().isoformat()}.json", "application/json")
