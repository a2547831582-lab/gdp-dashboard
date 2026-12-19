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
    page_title="سداد | نظام المحاسبة والتمويل المؤسسي",
    page_icon="🏛️",
    layout="wide",
    initial_sidebar_state="expanded",
)

APP_VERSION = "7.0-SMACC-ENTERPRISE"
DEFAULT_CURRENCY = "ر.س"

# ==============================================================================
# 1. الأمان والتشفير والتفقيط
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


def amount_in_words(amount: float, lang: str = "ar") -> str:
    whole = int(round(amount))
    frac = int(round((amount - whole) * 100))
    if lang == "en":
        return f"{whole:,} SAR and {frac:02d} Halalas only" if frac else f"{whole:,} SAR only"
    return f"{whole:,} ريال سعودي و {frac:02d} هللة فقط لا غير" if frac else f"{whole:,} ريال سعودي فقط لا غير"


# ==============================================================================
# 2. قواعد بيانات البنوك وشركات التمويل وشجرة الحسابات
# ==============================================================================
DEFAULT_BANKS = {
    "مصرف الراجحي (Al Rajhi Bank)": {"active": True, "product": "التمويل الشخصي الميسر", "gov_dbr": 0.45, "priv_dbr": 0.3333, "min_salary": 4000.0, "apr": 4.25, "max_months": 60, "admin_fee_pct": 1.0, "admin_fee_cap": 5000.0, "min_amount": 10000.0, "max_amount": 2000000.0, "conditions": "تحويل راتب، سجل سمة منتظم"},
    "البنك الأهلي السعودي (SNB)": {"active": True, "product": "التمويل الشخصي المرابح", "gov_dbr": 0.45, "priv_dbr": 0.3333, "min_salary": 5000.0, "apr": 4.45, "max_months": 60, "admin_fee_pct": 1.0, "admin_fee_cap": 5000.0, "min_amount": 10000.0, "max_amount": 2500000.0, "conditions": "تحويل راتب، خدمة 3 أشهر حكومي / 6 خاص"},
    "بنك الرياض (Riyad Bank)": {"active": True, "product": "التمويل الشخصي", "gov_dbr": 0.45, "priv_dbr": 0.3333, "min_salary": 5000.0, "apr": 4.65, "max_months": 60, "admin_fee_pct": 1.0, "admin_fee_cap": 5000.0, "min_amount": 10000.0, "max_amount": 1500000.0, "conditions": "تحويل راتب"},
    "البنك السعودي الفرنسي (BSF)": {"active": True, "product": "التمويل الشخصي", "gov_dbr": 0.45, "priv_dbr": 0.3333, "min_salary": 6000.0, "apr": 4.75, "max_months": 60, "admin_fee_pct": 1.0, "admin_fee_cap": 5000.0, "min_amount": 15000.0, "max_amount": 1500000.0, "conditions": "تحويل راتب"},
    "البنك السعودي الأول (SAB)": {"active": True, "product": "التمويل الشخصي", "gov_dbr": 0.45, "priv_dbr": 0.3333, "min_salary": 5500.0, "apr": 4.60, "max_months": 60, "admin_fee_pct": 1.0, "admin_fee_cap": 5000.0, "min_amount": 15000.0, "max_amount": 2000000.0, "conditions": "تحويل راتب"},
    "مصرف الإنماء (Alinma Bank)": {"active": True, "product": "التمويل الشخصي", "gov_dbr": 0.45, "priv_dbr": 0.3333, "min_salary": 4500.0, "apr": 4.40, "max_months": 60, "admin_fee_pct": 1.0, "admin_fee_cap": 5000.0, "min_amount": 10000.0, "max_amount": 2000000.0, "conditions": "تحويل راتب"},
    "بنك البلاد (Bank Albilad)": {"active": True, "product": "التمويل الشخصي", "gov_dbr": 0.45, "priv_dbr": 0.3333, "min_salary": 4500.0, "apr": 4.35, "max_months": 60, "admin_fee_pct": 1.0, "admin_fee_cap": 5000.0, "min_amount": 10000.0, "max_amount": 1500000.0, "conditions": "تحويل راتب"},
    "البنك العربي الوطني (ANB)": {"active": True, "product": "التمويل الشخصي", "gov_dbr": 0.45, "priv_dbr": 0.3333, "min_salary": 5000.0, "apr": 4.70, "max_months": 60, "admin_fee_pct": 1.0, "admin_fee_cap": 5000.0, "min_amount": 10000.0, "max_amount": 1500000.0, "conditions": "تحويل راتب"},
    "بنك الجزيرة (Bank AlJazira)": {"active": True, "product": "التمويل الشخصي", "gov_dbr": 0.45, "priv_dbr": 0.3333, "min_salary": 4500.0, "apr": 4.55, "max_months": 60, "admin_fee_pct": 1.0, "admin_fee_cap": 5000.0, "min_amount": 10000.0, "max_amount": 1500000.0, "conditions": "تحويل راتب"},
}

DEFAULT_FINANCE_COMPANIES = {
    "إمكان (Emkan)": {"active": True, "product": "التمويل الشخصي الفوري", "gov_dbr": 0.45, "priv_dbr": 0.3333, "min_salary": 4000.0, "apr": 7.90, "max_months": 60, "admin_fee_pct": 1.0, "admin_fee_cap": 5000.0, "min_amount": 5000.0, "max_amount": 250000.0, "conditions": "بدون تحويل راتب مباشر للبنك"},
    "جيني (Jeeny)": {"active": True, "product": "تمويل شخصي مرن", "gov_dbr": 0.45, "priv_dbr": 0.3333, "min_salary": 4000.0, "apr": 8.40, "max_months": 48, "admin_fee_pct": 1.0, "admin_fee_cap": 5000.0, "min_amount": 5000.0, "max_amount": 150000.0, "conditions": "تقييم ائتماني رقمي"},
    "تمويل الأولى": {"active": True, "product": "التورق الشخصي", "gov_dbr": 0.45, "priv_dbr": 0.3333, "min_salary": 5000.0, "apr": 7.95, "max_months": 48, "admin_fee_pct": 1.0, "admin_fee_cap": 5000.0, "min_amount": 10000.0, "max_amount": 300000.0, "conditions": "متوافق مع الضوابط الشرعية"},
}

DEFAULT_CHART = {
    "1101": {"name": "الصندوق الرئيسي", "type": "أصول", "balance_type": "مدين", "opening_balance": 45000.0, "balance": 45000.0},
    "1102": {"name": "البنك الرئيسي", "type": "أصول", "balance_type": "مدين", "opening_balance": 180000.0, "balance": 180000.0},
    "1103": {"name": "الشبكة / POS", "type": "أصول", "balance_type": "مدين", "opening_balance": 25000.0, "balance": 25000.0},
    "1201": {"name": "ذمم العملاء (المديونيات)", "type": "أصول", "balance_type": "مدين", "opening_balance": 0.0, "balance": 0.0},
    "2101": {"name": "الموردون والجهات التمويلية", "type": "خصوم", "balance_type": "دائن", "opening_balance": 0.0, "balance": 0.0},
    "3100": {"name": "رأس المال التأسيسي", "type": "حقوق ملكية", "balance_type": "دائن", "opening_balance": 250000.0, "balance": 250000.0},
    "4101": {"name": "إيرادات أتعاب التحصيل والتسوية", "type": "إيرادات", "balance_type": "دائن", "opening_balance": 0.0, "balance": 0.0},
    "5101": {"name": "مصروفات رواتب وعمولات", "type": "مصروفات", "balance_type": "مدين", "opening_balance": 0.0, "balance": 0.0},
    "5102": {"name": "مصروفات إيجار وتشغيل", "type": "مصروفات", "balance_type": "مدين", "opening_balance": 0.0, "balance": 0.0},
}

NAV_MENU = [
    ("dashboard", "📊 لوحة التحكم", "Dashboard"),
    ("receipts", "📥 سندات القبض", "Receipt Vouchers"),
    ("payments", "📤 سندات الصرف", "Payment Vouchers"),
    ("register", "🗂️ سجل السندات", "Voucher Register"),
    ("journals", "🧾 القيود اليومية", "Journal Entries"),
    ("ledger", "📖 الأستاذ العام", "General Ledger"),
    ("customers", "👥 العملاء", "Customers"),
    ("providers", "🏦 البنوك والتمويل", "Banks & Finance DB"),
    ("eligibility", "🧮 الأهلية والمقارنة", "Eligibility & Compare"),
    ("partners", "🤝 الشركاء والأرباح", "Partners & Profit"),
    ("users", "👤 المستخدمون", "User Management"),
    ("settings", "⚙️ الإعدادات", "Settings"),
]


def init_db() -> dict:
    if "sadad_v7" not in st.session_state:
        st.session_state.sadad_v7 = {
            "org": {
                "name": "مكتب ضمان السداد لتحصيل الديون",
                "cr": "1010887766",
                "phone": "0500000000",
                "email": "accounts@daman-sadad.sa",
                "address": "الرياض - طريق الملك فهد",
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
                    "permissions": [k for k, _, _ in NAV_MENU],
                    "last_login": "لم يسجل بعد",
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
                    "permissions": ["dashboard", "receipts", "payments", "register", "journals", "ledger", "customers", "eligibility", "settings"],
                    "last_login": "لم يسجل بعد",
                },
            ],
            "banks": {k: dict(v) for k, v in DEFAULT_BANKS.items()},
            "finance_companies": {k: dict(v) for k, v in DEFAULT_FINANCE_COMPANIES.items()},
            "chart": {k: dict(v) for k, v in DEFAULT_CHART.items()},
            "vouchers": [
                {"voucher_no": "RV-0001", "kind": "receipt", "date": date.today().isoformat(), "party": "سالم فهد الدوسري", "amount": 15000.0, "method": "شبكة / POS", "account_code": "1103", "account_name": "الشبكة / POS", "offset_code": "4101", "desc": "دفعة أتعاب تسوية أولية", "status": "Posted", "created_by": "accountant", "reversal_of": ""},
                {"voucher_no": "PV-0001", "kind": "payment", "date": date.today().isoformat(), "party": "مكتب الخدمات القانونية", "amount": 4500.0, "method": "تحويل بنكي", "account_code": "1102", "account_name": "البنك الرئيسي", "offset_code": "5102", "desc": "رسوم مراجعة عقود", "status": "Draft", "created_by": "accountant", "reversal_of": ""},
            ],
            "journal": [],
            "customers": [
                {"code": "CL-001", "name": "سالم فهد الدوسري", "phone": "0554443322", "sector": "حكومي", "salary": 16000.0, "installments": 2200.0, "obligations": 500.0, "simah": "منتظم", "debt": 110000.0, "paid": 25000.0, "remaining": 85000.0}
            ],
            "partners": [
                {"name": "الشريك الأول", "phone": "0501111111", "share_pct": 40.0, "capital": 90000.0, "withdrawn": 0.0},
                {"name": "الشريك الثاني", "phone": "0502222222", "share_pct": 30.0, "capital": 80000.0, "withdrawn": 0.0},
                {"name": "الشريك الثالث", "phone": "0503333333", "share_pct": 30.0, "capital": 80000.0, "withdrawn": 0.0},
            ],
            "audit_trail": [],
        }
        rebuild_ledger(st.session_state.sadad_v7)
    return st.session_state.sadad_v7


def add_audit(db: dict, actor: str, action: str, ref: str) -> None:
    db["audit_trail"].insert(0, {"time": datetime.now().strftime("%Y-%m-%d %H:%M:%S"), "actor": actor, "action": action, "ref": ref})
    db["audit_trail"] = db["audit_trail"][:300]


def rebuild_ledger(db: dict) -> None:
    chart = db["chart"]
    for acc in chart.values():
        acc["balance"] = float(acc.get("opening_balance", 0.0))
    journal = []
    for v in db["vouchers"]:
        if v.get("status") != "Posted":
            continue
        amt = float(v["amount"])
        if v["kind"] == "receipt":
            dr, cr = v["account_code"], v.get("offset_code", "4101")
        elif v["kind"] == "payment":
            dr, cr = v.get("offset_code", "5102"), v["account_code"]
        else:
            dr, cr = v.get("debit_code", "1101"), v.get("credit_code", "4101")

        if dr in chart:
            a = chart[dr]
            a["balance"] = a["balance"] + amt if a["balance_type"] == "مدين" else a["balance"] - amt
        if cr in chart:
            a = chart[cr]
            a["balance"] = a["balance"] + amt if a["balance_type"] == "دائن" else a["balance"] - amt
        journal.append({
            "رقم السند": v["voucher_no"],
            "التاريخ": v["date"],
            "النوع": "قبض" if v["kind"] == "receipt" else "صرف",
            "الطرف": v["party"],
            "مدين": dr,
            "دائن": cr,
            "المبلغ": round(amt, 2),
            "البيان": v["desc"],
            "المنشئ": v["created_by"],
        })
    db["journal"] = journal


def next_voucher_no(db: dict, kind: str) -> str:
    prefix = "RV" if kind == "receipt" else "PV"
    count = sum(1 for v in db["vouchers"] if v["kind"] == kind and not v.get("reversal_of")) + 1
    return f"{prefix}-{count:04d}"


def render_voucher_print(v: dict, org: dict, lang: str) -> None:
    title = ("سند قبض / Receipt Voucher" if v["kind"] == "receipt" else "سند صرف / Payment Voucher")
    amt = float(v["amount"])
    sheet = f"""
    <div style="background:#FFFFFF;color:#0F172A;border:2px solid #0F2942;border-radius:6px;padding:20px;margin-top:8px;">
        <div style="display:flex;justify-content:space-between;border-bottom:2px solid #0F2942;padding-bottom:10px;">
            <div>
                <h3 style="margin:0;color:#0F2942;">{html.escape(org['name'])}</h3>
                <small>س.ت: {html.escape(org['cr'])} | {html.escape(org['address'])}</small>
            </div>
            <div style="text-align:left;">
                <strong>{html.escape(title)}</strong><br/>
                <small>رقم: {html.escape(v['voucher_no'])} | التاريخ: {html.escape(v['date'])} | الحالة: {html.escape(v['status'])}</small>
            </div>
        </div>
        <p style="margin-top:12px;"><strong>الطرف / المستفيد:</strong> {html.escape(v['party'])} | <strong>طريقة الدفع:</strong> {html.escape(v['method'])} | <strong>الحساب:</strong> {html.escape(v['account_code'])} - {html.escape(v['account_name'])}</p>
        <p><strong>المبلغ:</strong> {amt:,.2f} {DEFAULT_CURRENCY} — <em>{html.escape(amount_in_words(amt, lang))}</em></p>
        <p><strong>البيان:</strong> {html.escape(v['desc'])}</p>
        <div style="display:flex;justify-content:space-between;margin-top:32px;font-size:13px;">
            <div>المحاسب ({html.escape(v['created_by'])}): ___________________</div>
            <div>الاعتماد / المدير العام: ___________________</div>
        </div>
    </div>
    """
    st.markdown(sheet, unsafe_allow_html=True)
    st.download_button("⬇️ تحميل السند للطباعة / حفظ PDF (HTML)", sheet.encode("utf-8"), f"{v['voucher_no']}.html", "text/html", key=f"print_{v['voucher_no']}_{secrets.token_hex(2)}")


def apply_classic_theme(mode: str, lang: str) -> None:
    direction = "rtl" if lang == "ar" else "ltr"
    align = "right" if lang == "ar" else "left"
    bg = "#0F172A" if mode == "dark" else "#F4F6F9"
    surface = "#1E293B" if mode == "dark" else "#FFFFFF"
    fg = "#F8FAFC" if mode == "dark" else "#0F2942"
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
            .smacc-header {{
                background: #0F2942;
                color: #FFFFFF;
                padding: 15px 22px;
                border-radius: 6px;
                border-bottom: 3px solid #B68D2C;
                margin-bottom: 14px;
            }}
            .smacc-box {{
                background: {surface};
                border: 1px solid #CBD5E1;
                border-top: 3px solid #1B4965;
                border-radius: 6px;
                padding: 16px;
                margin-bottom: 12px;
            }}
            @media print {{
                [data-testid="stSidebar"], .stButton, .stDownloadButton, header, footer {{ display: none !important; }}
                .stApp {{ background: #FFFFFF !important; }}
            }}
        </style>
        """,
        unsafe_allow_html=True,
    )


def calc_provider_assessment(cust_name: str, salary: float, installments: float, obligations: float, simah: str, sector: str, amount: float, months: int, product: str, ptype: str, pname: str, cfg: dict) -> dict:
    total_obl = float(installments) + float(obligations)
    dbr_cap = cfg["gov_dbr"] if sector == "حكومي" else cfg["priv_dbr"]
    max_inst = float(salary) * dbr_cap
    avail_inc = max(0.0, max_inst - total_obl)
    dbr_pct = (total_obl / float(salary) * 100.0) if salary > 0 else 0.0
    eff_m = max(1, min(int(months), int(cfg["max_months"])))
    r_m = (float(cfg["apr"]) / 100.0) / 12.0
    factor = ((1.0 - (1.0 + r_m) ** (-eff_m)) / r_m) if r_m > 0 else float(eff_m)
    max_fin = avail_inc * factor

    ok_sal = float(salary) >= float(cfg["min_salary"])
    ok_simah = simah != "متعثر"
    ok_lim = float(amount) <= float(cfg.get("max_amount", 1e9))
    eligible = avail_inc > 0 and ok_sal and ok_simah

    est_amt = min(float(amount), max_fin, float(cfg.get("max_amount", 1e9))) if eligible else 0.0
    inst_est = (est_amt / factor) if (factor > 0 and est_amt > 0) else 0.0
    admin_fee = min(est_amt * float(cfg.get("admin_fee_pct", 1.0)) / 100.0, float(cfg.get("admin_fee_cap", 5000.0)))
    total_repay = inst_est * eff_m
    total_profit = max(0.0, total_repay - est_amt)
    net_received = max(0.0, est_amt - admin_fee)

    reasons = []
    if not ok_sal: reasons.append(f"الراتب أقل من الحد الأدنى ({cfg['min_salary']:,.0f})")
    if not ok_simah: reasons.append("تقرير سمة متعثر")
    if avail_inc <= 0: reasons.append("تجاوز حد نسبة العبء DBR")
    if not ok_lim: reasons.append("المبلغ المطلوب أعلى من سقف الجهة")
    explanation = "مؤهل مبدئياً ضمن حدود DBR." if eligible else ("غير مؤهل: " + "، ".join(reasons))

    return {
        "الجهة": pname,
        "النوع": ptype,
        "المنتج": product or cfg["product"],
        "العميل": cust_name,
        "الراتب": round(salary, 2),
        "الالتزامات": round(total_obl, 2),
        "الدخل المتاح": round(avail_inc, 2),
        "نسبة العبء %": round(dbr_pct, 2),
        "الأهلية": "مؤهل" if eligible else "غير مؤهل",
        "المطلوب": round(amount, 2),
        "المقدر / المعتمد": round(est_amt, 2),
        "المدة (شهر)": eff_m,
        "النسبة %": cfg["apr"],
        "القسط الشهري": round(inst_est, 2),
        "إجمالي الربح": round(total_profit, 2),
        "الرسوم الإدارية": round(admin_fee, 2),
        "إجمالي السداد": round(total_repay, 2),
        "صافي النازل للعميل": round(net_received, 2),
        "التفسير": explanation,
    }


db = init_db()
st.session_state.setdefault("lang", "ar")
st.session_state.setdefault("theme", "light")
st.session_state.setdefault("user", None)
st.session_state.setdefault("show_login_cfg", False)
st.session_state.setdefault("edit_voucher_no", None)
st.session_state.setdefault("view_voucher_no", None)
st.session_state.setdefault("nav", "dashboard")

lang = st.session_state.lang
apply_classic_theme(st.session_state.theme, lang)
org = db["org"]

# ==============================================================================
# 3. شاشة الدخول الكلاسيكية
# ==============================================================================
if st.session_state.user is None:
    l_top, r_top = st.columns([6, 2])
    l_top.markdown(f'<div class="smacc-header"><h3 style="margin:0;">🏛️ {html.escape(org["name"])}</h3><small>{APP_VERSION}</small></div>', unsafe_allow_html=True)
    with r_top:
        b1, b2 = st.columns(2)
        if b1.button("AR / EN", use_container_width=True):
            st.session_state.lang = "en" if lang == "ar" else "ar"
            st.rerun()
        if b2.button("⚙️", use_container_width=True, help="إعدادات شاشة الدخول"):
            st.session_state.show_login_cfg = not st.session_state.show_login_cfg
            st.rerun()

    if st.session_state.show_login_cfg:
        with st.expander("إعدادات شاشة الدخول", expanded=True):
            c1, c2, c3 = st.columns(3)
            st.session_state.theme = c1.selectbox("المظهر", ["light", "dark"], index=0 if st.session_state.theme == "light" else 1)
            c2.info(f"الحالة: متصل | الإصدار: {APP_VERSION}")
            c3.caption(f"الدعم: {org['email']} | {org['phone']}")

    st.caption("بيانات التطوير الأولية: المدير `admin` / `Admin@12345` — المحاسب `accountant` / `Accountant@12345`")

    col_login, col_demo = st.columns([3, 2])
    with col_login:
        st.markdown('<div class="smacc-box">', unsafe_allow_html=True)
        with st.form("login_form"):
            u_in = st.text_input("اسم المستخدم / Username", value="admin")
            show_p = st.checkbox("إظهار كلمة المرور / Show Password")
            p_in = st.text_input("كلمة المرور / Password", value="Admin@12345", type="default" if show_p else "password")
            st.checkbox("تذكرني / Remember Me")
            go = st.form_submit_button("🔐 تسجيل الدخول / Login", use_container_width=True)
            if go:
                rec = next((x for x in db["users"] if x["username"] == u_in.strip()), None)
                if not rec or not rec.get("active", True):
                    st.error("الحساب غير موجود أو معطل.")
                elif rec.get("locked"):
                    st.error("الحساب مقفل.")
                elif verify_pw(p_in, rec["password_hash"]):
                    rec["failed_attempts"] = 0
                    rec["last_login"] = datetime.now().strftime("%Y-%m-%d %H:%M")
                    rec["session_epoch"] += 1
                    st.session_state.user = {"username": rec["username"], "role": rec["role"], "epoch": rec["session_epoch"], "permissions": list(rec["permissions"]), "demo": False}
                    add_audit(db, rec["username"], "LOGIN", "SUCCESS")
                    st.rerun()
                else:
                    rec["failed_attempts"] += 1
                    if rec["failed_attempts"] >= 5:
                        rec["locked"] = True
                    st.error("كلمة المرور غير صحيحة.")
        if st.button("نسيت كلمة المرور؟"):
            st.info("يمكن للمدير إعادة تعيين كلمة المرور من قسم المستخدمين.")
        st.markdown("</div>", unsafe_allow_html=True)

    with col_demo:
        st.markdown('<div class="smacc-box"><h4>نسخة تجريبية معزولة</h4><p>استكشف السندات، السجل، البنوك، وحاسبة التمويل ببيانات وهمية دون المساس ببيانات المنشأة.</p></div>', unsafe_allow_html=True)
        if st.button("▶️ TRY DEMO VERSION", type="primary", use_container_width=True):
            st.session_state.user = {"username": "demo_user", "role": "Demo", "epoch": 0, "permissions": [k for k, _, _ in NAV_MENU], "demo": True}
            st.rerun()
    st.stop()

# ==============================================================================
# 4. التحقق من الجلسة وإجبار تغيير كلمة المرور المؤقتة
# ==============================================================================
sess = st.session_state.user
if not sess.get("demo"):
    u_rec = next((x for x in db["users"] if x["username"] == sess["username"]), None)
    if not u_rec or sess["epoch"] != u_rec["session_epoch"]:
        st.session_state.user = None
        st.rerun()
    if u_rec.get("must_change_pw"):
        st.warning("يجب تغيير كلمة المرور المؤقتة قبل متابعة الاستخدام.")
        with st.form("force_pw"):
            cur_p = st.text_input("كلمة المرور الحالية", type="password")
            new_p = st.text_input("كلمة المرور الجديدة", type="password")
            cnf_p = st.text_input("تأكيد كلمة المرور", type="password")
            if st.form_submit_button("💾 حفظ كلمة المرور"):
                ok, msg = check_pw_strength(new_p)
                if not verify_pw(cur_p, u_rec["password_hash"]):
                    st.error("كلمة المرور الحالية غير صحيحة.")
                elif new_p != cnf_p:
                    st.error("غير متطابقة.")
                elif not ok:
                    st.error(msg)
                else:
                    u_rec["password_hash"] = hash_pw(new_p)
                    u_rec["must_change_pw"] = False
                    u_rec["session_epoch"] += 1
                    st.session_state.user = None
                    st.success("تم التغيير بنجاح؛ سجل الدخول مجدداً.")
                    st.rerun()
        st.stop()

# ==============================================================================
# 5. القائمة الجانبية والتنقل الكلاسيكي
# ==============================================================================
allowed = set(sess["permissions"]) if sess["role"] in ("Admin", "Demo") else set(sess["permissions"])
nav_keys = [k for k, _, _ in NAV_MENU if k in allowed]
nav_labels = {k: (ar if lang == "ar" else en) for k, ar, en in NAV_MENU}

with st.sidebar:
    st.markdown(f"### 🏛️ {org['name']}")
    if sess.get("demo"):
        st.warning("DEMO MODE — وضع تجريبي")
    st.caption(f"المستخدم: **{sess['username']}** ({sess['role']})")
    st.session_state.theme = st.selectbox("المظهر", ["light", "dark"], index=0 if st.session_state.theme == "light" else 1)
    st.session_state.nav = st.radio("القائمة الرئيسية", nav_keys, index=nav_keys.index(st.session_state.nav) if st.session_state.nav in nav_keys else 0, format_func=lambda k: nav_labels[k])
    st.markdown("---")
    if st.button("🚪 تسجيل الخروج", use_container_width=True):
        st.session_state.user = None
        st.rerun()

nav = st.session_state.nav
chart = db["chart"]
rev = sum(float(v["balance"]) for k, v in chart.items() if k.startswith("4"))
exp = sum(float(v["balance"]) for k, v in chart.items() if k.startswith("5"))
cash_all = float(chart["1101"]["balance"]) + float(chart["1102"]["balance"]) + float(chart["1103"]["balance"])

st.markdown(f'<div class="smacc-header"><h3 style="margin:0;">{html.escape(nav_labels[nav])}</h3><small>{html.escape(org["name"])} | س.ت: {html.escape(org["cr"])}</small></div>', unsafe_allow_html=True)

# ==============================================================================
# 6. الوحدات التشغيلية
# ==============================================================================
if nav == "dashboard":
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("💳 الصندوق والبنك والشبكة", f"{cash_all:,.2f} {DEFAULT_CURRENCY}")
    c2.metric("📥 الإيرادات", f"{rev:,.2f} {DEFAULT_CURRENCY}")
    c3.metric("📈 صافي الربح", f"{rev - exp:,.2f} {DEFAULT_CURRENCY}")
    c4.metric("🗂️ إجمالي السندات", len(db["vouchers"]))
    st.dataframe(pd.DataFrame(db["journal"]), use_container_width=True)

elif nav in ("receipts", "payments"):
    kind = "receipt" if nav == "receipts" else "payment"
    editing = next((v for v in db["vouchers"] if v["voucher_no"] == st.session_state.edit_voucher_no and v["status"] == "Draft"), None)
    acc_map = {f"{k} - {v['name']}": (k, v["name"]) for k, v in sorted(chart.items()) if k.startswith("11")}
    offset_map = {f"{k} - {v['name']}": k for k, v in sorted(chart.items()) if not k.startswith("11")}

    with st.form("voucher_crud_form", clear_on_submit=False):
        c1, c2, c3, c4 = st.columns(4)
        v_no = editing["voucher_no"] if editing else next_voucher_no(db, kind)
        c1.text_input("رقم السند (تلقائي)", value=v_no, disabled=True)
        v_date = c2.date_input("التاريخ", value=date.fromisoformat(editing["date"]) if editing else date.today())
        party = c3.text_input("العميل / المستفيد", value=editing["party"] if editing else "")
        amount = c4.number_input("المبلغ", min_value=0.0, value=float(editing["amount"]) if editing else 0.0, step=100.0)

        c5, c6, c7 = st.columns(3)
        method = c5.selectbox("طريقة الدفع", ["نقداً", "تحويل بنكي", "شبكة / POS", "شيك"], index=["نقداً", "تحويل بنكي", "شبكة / POS", "شيك"].index(editing["method"]) if editing else 1)
        acc_lbl = c6.selectbox("حساب الصندوق / البنك / الشبكة", list(acc_map.keys()))
        off_lbl = c7.selectbox("الحساب المقابل", list(offset_map.keys()))
        desc = st.text_input("البيان", value=editing["desc"] if editing else "")

        b_save, b_post, b_cancel_edit = st.columns(3)
        save_draft = b_save.form_submit_button("💾 حفظ (مسودة)")
        save_post = b_post.form_submit_button("✅ حفظ وترحيل محاسبي")
        cancel_edit = b_cancel_edit.form_submit_button("↩️ إلغاء التعديل")

        if cancel_edit:
            st.session_state.edit_voucher_no = None
            st.rerun()

        if save_draft or save_post:
            if amount <= 0 or not party.strip():
                st.error("أدخل اسم الطرف ومبلغاً أكبر من صفر.")
            else:
                acc_code, acc_name = acc_map[acc_lbl]
                status_val = "Posted" if save_post else "Draft"
                payload = {
                    "voucher_no": v_no,
                    "kind": kind,
                    "date": v_date.isoformat(),
                    "party": party.strip(),
                    "amount": float(amount),
                    "method": method,
                    "account_code": acc_code,
                    "account_name": acc_name,
                    "offset_code": offset_map[off_lbl],
                    "desc": desc.strip(),
                    "status": status_val,
                    "created_by": sess["username"],
                    "reversal_of": "",
                }
                if editing:
                    idx = next(i for i, x in enumerate(db["vouchers"]) if x["voucher_no"] == editing["voucher_no"])
                    db["vouchers"][idx] = payload
                    st.session_state.edit_voucher_no = None
                else:
                    db["vouchers"].append(payload)
                rebuild_ledger(db)
                add_audit(db, sess["username"], f"VOUCHER_{status_val.upper()}", v_no)
                st.success(f"تم حفظ السند {v_no} بحالة {status_val}.")
                st.rerun()

    st.subheader("معاينة سريعة لآخر سند")
    subset = [v for v in db["vouchers"] if v["kind"] == kind]
    if subset:
        render_voucher_print(subset[-1], org, lang)

elif nav == "register":
    q = st.text_input("🔍 بحث في سجل السندات (رقم، طرف، بيان، حالة)")
    for label, kind_filter in [("A. سجل سندات القبض (Receipt Voucher Register)", "receipt"), ("B. سجل سندات الصرف (Payment Voucher Register)", "payment")]:
        st.subheader(label)
        rows = [v for v in db["vouchers"] if v["kind"] == kind_filter and (not q.strip() or q.strip().lower() in json.dumps(v, ensure_ascii=False).lower())]
        if not rows:
            st.info("لا توجد سندات مطابقة.")
            continue
        st.dataframe(pd.DataFrame([{
            "رقم السند": r["voucher_no"],
            "التاريخ": r["date"],
            "العميل / المستفيد": r["party"],
            "المبلغ": r["amount"],
            "طريقة الدفع": r["method"],
            "اسم الحساب": r["account_name"],
            "البيان": r["desc"],
            "الحالة": r["status"],
            "المنشئ": r["created_by"],
        } for r in rows]), use_container_width=True)

        sel_no = st.selectbox(f"اختر سنداً للإجراء ({kind_filter})", [r["voucher_no"] for r in rows], key=f"sel_{kind_filter}")
        rec = next(r for r in rows if r["voucher_no"] == sel_no)
        a1, a2, a3, a4, a5 = st.columns(5)
        if a1.button("👁️ عرض", key=f"vw_{kind_filter}"):
            st.session_state.view_voucher_no = rec["voucher_no"]
        if a2.button("✏️ تعديل", key=f"ed_{kind_filter}", disabled=(rec["status"] != "Draft")):
            st.session_state.edit_voucher_no = rec["voucher_no"]
            st.session_state.nav = "receipts" if kind_filter == "receipt" else "payments"
            st.rerun()
        if a3.button("✅ ترحيل", key=f"po_{kind_filter}", disabled=(rec["status"] != "Draft")):
            rec["status"] = "Posted"
            rebuild_ledger(db)
            add_audit(db, sess["username"], "POST_VOUCHER", rec["voucher_no"])
            st.rerun()
        if a4.button("🖨️ طباعة / PDF", key=f"pr_{kind_filter}"):
            render_voucher_print(rec, org, lang)
        if a5.button("🚫 إلغاء / عكس", key=f"cn_{kind_filter}", disabled=(rec["status"] == "Cancelled")):
            if rec["status"] == "Draft":
                rec["status"] = "Cancelled"
            else:
                rec["status"] = "Reversed"
                rev_no = f"{rec['voucher_no']}-REV"
                db["vouchers"].append({
                    **rec,
                    "voucher_no": rev_no,
                    "kind": "payment" if rec["kind"] == "receipt" else "receipt",
                    "status": "Posted",
                    "desc": f"قيد عكسي للسند {rec['voucher_no']}",
                    "reversal_of": rec["voucher_no"],
                })
            rebuild_ledger(db)
            add_audit(db, sess["username"], "CANCEL_REVERSE_VOUCHER", rec["voucher_no"])
            st.rerun()

    if st.session_state.view_voucher_no:
        v_view = next((x for x in db["vouchers"] if x["voucher_no"] == st.session_state.view_voucher_no), None)
        if v_view:
            st.markdown("#### المستند الأصلي الكامل")
            render_voucher_print(v_view, org, lang)

elif nav in ("journals", "ledger"):
    st.dataframe(pd.DataFrame(db["journal"]), use_container_width=True)
    st.subheader("أرصدة الحسابات")
    st.dataframe(pd.DataFrame([{"الكود": k, "الحساب": v["name"], "النوع": v["type"], "الرصيد": round(v["balance"], 2)} for k, v in sorted(chart.items())]), use_container_width=True)

elif nav == "customers":
    st.dataframe(pd.DataFrame(db["customers"]), use_container_width=True)

elif nav == "providers":
    c_b, c_f = st.columns(2)
    with c_b:
        st.subheader("🏦 البنوك السعودية")
        bq = st.text_input("بحث في البنوك")
        b_rows = [{"البنك": k, "نشط": v["active"], "المنتج": v["product"], "APR %": v["apr"], "الحد الأدنى للراتب": v["min_salary"], "الشروط": v["conditions"]} for k, v in db["banks"].items() if bq.strip().lower() in k.lower()]
        st.dataframe(pd.DataFrame(b_rows), use_container_width=True)
        with st.form("bank_crud"):
            bn = st.text_input("اسم البنك")
            bprod = st.text_input("المنتج", value="التمويل الشخصي")
            bapr = st.number_input("APR %", min_value=0.0, value=4.5)
            bmin = st.number_input("الحد الأدنى للراتب", min_value=0.0, value=4500.0)
            bact = st.checkbox("نشط", value=True)
            if st.form_submit_button("حفظ بنك") and bn.strip():
                db["banks"][bn.strip()] = {"active": bact, "product": bprod.strip(), "gov_dbr": 0.45, "priv_dbr": 0.3333, "min_salary": float(bmin), "apr": float(bapr), "max_months": 60, "admin_fee_pct": 1.0, "admin_fee_cap": 5000.0, "min_amount": 10000.0, "max_amount": 2000000.0, "conditions": "محدث إدارياً"}
                st.rerun()

    with c_f:
        st.subheader("🏢 شركات التمويل")
        fq = st.text_input("بحث في شركات التمويل")
        f_rows = [{"الشركة": k, "نشط": v["active"], "المنتج": v["product"], "APR %": v["apr"], "الحد الأدنى للراتب": v["min_salary"], "الشروط": v["conditions"]} for k, v in db["finance_companies"].items() if fq.strip().lower() in k.lower()]
        st.dataframe(pd.DataFrame(f_rows), use_container_width=True)
        with st.form("fin_crud"):
            fn = st.text_input("اسم شركة التمويل")
            fprod = st.text_input("المنتج", value="التمويل الفوري", key="fp")
            fapr = st.number_input("APR %", min_value=0.0, value=8.0, key="fa")
            fmin = st.number_input("الحد الأدنى للراتب", min_value=0.0, value=4000.0, key="fm")
            fact = st.checkbox("نشط", value=True, key="fac")
            if st.form_submit_button("حفظ شركة تمويل") and fn.strip():
                db["finance_companies"][fn.strip()] = {"active": fact, "product": fprod.strip(), "gov_dbr": 0.45, "priv_dbr": 0.3333, "min_salary": float(fmin), "apr": float(fapr), "max_months": 48, "admin_fee_pct": 1.0, "admin_fee_cap": 5000.0, "min_amount": 5000.0, "max_amount": 300000.0, "conditions": "محدث إدارياً"}
                st.rerun()

elif nav == "eligibility":
    with st.form("elig_form"):
        c1, c2, c3, c4 = st.columns(4)
        cname = c1.text_input("اسم العميل", value="عميل جديد")
        salary = c2.number_input("الراتب الشهري", min_value=0.0, value=16000.0, step=500.0)
        inst = c3.number_input("الأقساط القائمة", min_value=0.0, value=2000.0, step=200.0)
        obl = c4.number_input("التزامات أخرى", min_value=0.0, value=0.0, step=200.0)
        c5, c6, c7, c8 = st.columns(4)
        sector = c5.selectbox("القطاع", ["حكومي", "خاص"])
        simah = c6.selectbox("سمة", ["منتظم", "متأخر بسيط", "متعثر"])
        req_amt = c7.number_input("المبلغ المطلوب", min_value=0.0, value=180000.0, step=5000.0)
        months = c8.slider("المدة (أشهر)", 12, 60, 48, 6)

        active_banks = {k: v for k, v in db["banks"].items() if v.get("active", True)}
        active_fins = {k: v for k, v in db["finance_companies"].items() if v.get("active", True)}
        all_providers = [("بنك", k, v) for k, v in active_banks.items()] + [("شركة تمويل", k, v) for k, v in active_fins.items()]

        pick_lbl = st.selectbox("الجهة الأساسية للتقرير المفصل", [f"{t}: {n}" for t, n, _ in all_providers])
        compare_all = st.checkbox("مقارنة جميع البنوك وشركات التمويل النشطة", value=True)
        run = st.form_submit_button("🧮 احتساب التقرير والمقارنة", use_container_width=True)

    if run and all_providers:
        chosen_t, chosen_n, chosen_cfg = next((t, n, c) for t, n, c in all_providers if f"{t}: {n}" == pick_lbl)
        main_rep = calc_provider_assessment(cname, salary, inst, obl, simah, sector, req_amt, months, chosen_cfg["product"], chosen_t, chosen_n, chosen_cfg)
        st.markdown("#### التقرير التفصيلي للجهة المختارة")
        st.dataframe(pd.DataFrame([main_rep]).T.rename(columns={0: "القيمة"}), use_container_width=True)

        if compare_all:
            comp_rows = [calc_provider_assessment(cname, salary, inst, obl, simah, sector, req_amt, months, c["product"], t, n, c) for t, n, c in all_providers]
            df_comp = pd.DataFrame(comp_rows)
            st.markdown("#### مقارنة شاملة بين البنوك وشركات التمويل")
            st.dataframe(df_comp, use_container_width=True)
            st.download_button("⬇️ تصدير المقارنة CSV", df_comp.to_csv(index=False).encode("utf-8-sig"), "financing_comparison.csv", "text/csv")

elif nav == "partners":
    net_p = rev - exp
    st.dataframe(pd.DataFrame([{"الشريك": p["name"], "النسبة %": p["share_pct"], "رأس المال": p["capital"], "حصة الربح": round(net_p * p["share_pct"] / 100.0, 2), "المسحوبات": p["withdrawn"]} for p in db["partners"]]), use_container_width=True)

elif nav == "users":
    if sess["role"] != "Admin":
        st.error("للمدير فقط.")
    else:
        st.dataframe(pd.DataFrame([{"المستخدم": u["username"], "الدور": u["role"], "نشط": u["active"], "مقفل": u["locked"], "إجبار التغيير": u["must_change_pw"], "آخر دخول": u["last_login"]} for u in db["users"]]), use_container_width=True)
        with st.form("add_user"):
            c1, c2, c3 = st.columns(3)
            nu = c1.text_input("مستخدم جديد")
            npw = c2.text_input("كلمة مرور", type="password")
            nrole = c3.selectbox("الدور", ["Accountant", "Admin"])
            if st.form_submit_button("إضافة") and nu.strip() and npw:
                ok, msg = check_pw_strength(npw)
                if ok:
                    db["users"].append({"username": nu.strip(), "password_hash": hash_pw(npw), "role": nrole, "active": True, "must_change_pw": True, "failed_attempts": 0, "locked": False, "session_epoch": 1, "permissions": [k for k, _, _ in NAV_MENU], "last_login": "لم يسجل بعد"})
                    st.rerun()
                else:
                    st.error(msg)

elif nav == "settings":
    if not sess.get("demo"):
        u_rec = next(x for x in db["users"] if x["username"] == sess["username"])
        st.subheader("🔑 تغيير كلمة المرور")
        with st.form("chg_pw"):
            cur = st.text_input("الحالية", type="password")
            nw = st.text_input("الجديدة", type="password")
            cf = st.text_input("تأكيد الجديدة", type="password")
            if st.form_submit_button("تحديث"):
                ok, msg = check_pw_strength(nw)
                if verify_pw(cur, u_rec["password_hash"]) and nw == cf and ok:
                    u_rec["password_hash"] = hash_pw(nw)
                    u_rec["must_change_pw"] = False
                    u_rec["session_epoch"] += 1
                    st.session_state.user = None
                    st.rerun()
                else:
                    st.error(msg if not ok else "تحقق من البيانات والتطابق.")
    st.subheader("سجل التدقيق (Audit Trail)")
    st.dataframe(pd.DataFrame(db["audit_trail"]), use_container_width=True)
    st.download_button("💾 نسخ احتياطي JSON", json.dumps(db, ensure_ascii=False, indent=2).encode("utf-8"), f"sadad_v7_{date.today().isoformat()}.json", "application/json")
