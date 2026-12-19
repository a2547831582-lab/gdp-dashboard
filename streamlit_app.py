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
    page_title="SADAD | مكتب ضمان السداد لتحصيل الديون",
    page_icon="🛡️",
    layout="wide",
    initial_sidebar_state="expanded",
)

APP_VERSION = "5.0-SMACC-SAAS"
DEFAULT_CURRENCY = "ر.س"
VAT_RATE = 0.15

DEFAULT_PLANS = {
    "Basic": {"price_monthly": 299.0, "max_users": 3, "storage_gb": 5, "white_label": False},
    "Professional": {"price_monthly": 699.0, "max_users": 10, "storage_gb": 25, "white_label": False},
    "Enterprise": {"price_monthly": 1499.0, "max_users": 50, "storage_gb": 100, "white_label": True},
    "Custom": {"price_monthly": 2499.0, "max_users": 200, "storage_gb": 500, "white_label": True},
}

SAUDI_ENTITIES = {
    "مصرف الراجحي": {"cat": "بنك", "gov_dbr": 0.45, "priv_dbr": 0.3333, "min_sal": 4000.0, "apr": 4.25, "max_m": 60},
    "البنك الأهلي السعودي": {"cat": "بنك", "gov_dbr": 0.45, "priv_dbr": 0.3333, "min_sal": 5000.0, "apr": 4.45, "max_m": 60},
    "بنك الرياض": {"cat": "بنك", "gov_dbr": 0.45, "priv_dbr": 0.3333, "min_sal": 5000.0, "apr": 4.65, "max_m": 60},
    "مصرف الإنماء": {"cat": "بنك", "gov_dbr": 0.45, "priv_dbr": 0.3333, "min_sal": 4500.0, "apr": 4.40, "max_m": 60},
    "تمويل الأولى": {"cat": "تمويل", "gov_dbr": 0.45, "priv_dbr": 0.3333, "min_sal": 5000.0, "apr": 7.95, "max_m": 48},
    "سلفة": {"cat": "تمويل", "gov_dbr": 0.45, "priv_dbr": 0.3333, "min_sal": 4000.0, "apr": 8.90, "max_m": 36},
}

DEFAULT_CHART = {
    "1101": {"name": "الصندوق الرئيسي", "type": "أصول", "balance_type": "مدين", "opening_balance": 35000.0, "balance": 35000.0},
    "1102": {"name": "البنك الرئيسي", "type": "أصول", "balance_type": "مدين", "opening_balance": 140000.0, "balance": 140000.0},
    "1103": {"name": "الشبكة / POS", "type": "أصول", "balance_type": "مدين", "opening_balance": 15000.0, "balance": 15000.0},
    "1201": {"name": "ذمم العملاء (المديونيات)", "type": "أصول", "balance_type": "مدين", "opening_balance": 0.0, "balance": 0.0},
    "2101": {"name": "الموردون والجهات التمويلية", "type": "خصوم", "balance_type": "دائن", "opening_balance": 0.0, "balance": 0.0},
    "3100": {"name": "رأس المال التأسيسي", "type": "حقوق ملكية", "balance_type": "دائن", "opening_balance": 190000.0, "balance": 190000.0},
    "4101": {"name": "إيرادات أتعاب التحصيل والتسوية", "type": "إيرادات", "balance_type": "دائن", "opening_balance": 0.0, "balance": 0.0},
    "5101": {"name": "مصروفات رواتب وعمولات", "type": "مصروفات", "balance_type": "مدين", "opening_balance": 0.0, "balance": 0.0},
    "5102": {"name": "مصروفات تشغيل وإيجار", "type": "مصروفات", "balance_type": "مدين", "opening_balance": 0.0, "balance": 0.0},
}

NAV_ITEMS = [
    ("dashboard", "لوحة التحكم", "Dashboard"),
    ("files", "إدارة الملفات", "File Management"),
    ("clients", "العملاء", "Customers"),
    ("suppliers", "الموردون", "Suppliers"),
    ("receipts", "سندات القبض", "Receipt Vouchers"),
    ("payments", "سندات الصرف", "Payment Vouchers"),
    ("journals", "القيود اليومية", "Journal Entries"),
    ("coa", "شجرة الحسابات", "Chart of Accounts"),
    ("ledger", "الأستاذ العام", "General Ledger"),
    ("cash", "الصندوق", "Cash Management"),
    ("bank", "البنك", "Bank Management"),
    ("pos", "الشبكة / POS", "Network / POS"),
    ("statements", "كشوف الحساب", "Customer Statements"),
    ("reports", "التقارير المالية", "Financial Reports"),
    ("eligibility", "الأهلية التمويلية", "Financing Eligibility"),
    ("collection", "تحصيل الديون", "Debt Collection"),
    ("partners", "الشركاء", "Partners"),
    ("profit_dist", "توزيع الأرباح", "Profit Distribution"),
    ("settings", "إعدادات النظام", "System Settings"),
]


# ==============================================================================
# الأمان والتشفير والتفقيط
# ==============================================================================
def hash_password(pw: str, salt: str | None = None) -> str:
    salt = salt or secrets.token_hex(8)
    dk = hashlib.pbkdf2_hmac("sha256", pw.encode("utf-8"), salt.encode("utf-8"), 150_000)
    return f"{salt}${dk.hex()}"


def verify_password(pw: str, stored: str) -> bool:
    if "$" not in stored:
        return hmac.compare_digest(pw, stored)
    salt, digest = stored.split("$", 1)
    cand = hashlib.pbkdf2_hmac("sha256", pw.encode("utf-8"), salt.encode("utf-8"), 150_000).hex()
    return hmac.compare_digest(cand, digest)


def validate_password_strength(pw: str) -> tuple[bool, str]:
    if len(pw) < 8:
        return False, "كلمة المرور يجب أن تكون 8 أحرف على الأقل."
    if not any(c.isupper() for c in pw) or not any(c.islower() for c in pw) or not any(c.isdigit() for c in pw):
        return False, "يجب أن تحتوي على حرف كبير وصغير ورقم."
    return True, "قوية"


def amount_in_words_ar(amount: float) -> str:
    whole = int(round(amount))
    frac = int(round((amount - whole) * 100))
    txt = f"{whole:,} ريال سعودي"
    return f"{txt} و {frac:02d} هللة فقط لا غير" if frac else f"{txt} فقط لا غير"


def gen_license_key(tid: str, plan: str) -> str:
    h = hashlib.sha256(f"{tid}:{plan}:{secrets.token_hex(6)}".encode("utf-8")).hexdigest().upper()
    return f"SADAD-{h[:4]}-{h[4:8]}-{h[8:12]}"


def audit_log(t_obj: dict, actor: str, action: str, detail: str = "") -> None:
    logs = t_obj.setdefault("audit_logs", [])
    logs.insert(0, {"time": datetime.now().strftime("%Y-%m-%d %H:%M:%S"), "actor": actor, "action": action, "detail": detail})
    t_obj["audit_logs"] = logs[:400]


# ==============================================================================
# تهيئة البيانات والمنشآت
# ==============================================================================
def make_tenant(tid: str, name: str, plan: str = "Enterprise", status: str = "active", days: int = 365, is_demo: bool = False) -> dict:
    chart = {k: dict(v) for k, v in DEFAULT_CHART.items()}
    partners = [
        {"name": "الشريك الأول", "phone": "0501111111", "acc_code": "3101001", "share_pct": 40.0, "capital": 70000.0, "withdrawn": 0.0, "token": f"P-{secrets.token_hex(3).upper()}"},
        {"name": "الشريك الثاني", "phone": "0502222222", "acc_code": "3101002", "share_pct": 30.0, "capital": 60000.0, "withdrawn": 0.0, "token": f"P-{secrets.token_hex(3).upper()}"},
        {"name": "الشريك الثالث", "phone": "0503333333", "acc_code": "3101003", "share_pct": 30.0, "capital": 60000.0, "withdrawn": 0.0, "token": f"P-{secrets.token_hex(3).upper()}"},
    ]
    for p in partners:
        chart[p["acc_code"]] = {"name": f"رأس مال الشريك ({p['name']})", "type": "حقوق ملكية", "balance_type": "دائن", "opening_balance": p["capital"], "balance": p["capital"]}

    init_acc_pw = secrets.token_urlsafe(8)
    return {
        "tenant_id": tid,
        "is_demo": is_demo,
        "branding": {
            "product_name": "سداد | SADAD",
            "org_name": name,
            "cr_number": "1010887766",
            "phone": "0500000000",
            "email": "accounts@daman-sadad.sa",
            "address": "الرياض - حي العليا",
            "logo_b64": "",
            "primary_color": "#0F2942",
        },
        "subscription": {
            "plan": plan,
            "status": status,
            "license_key": gen_license_key(tid, plan),
            "expiry_date": (date.today() + timedelta(days=days)).isoformat(),
            "grace_days": 7,
            "max_lock_attempts": 5,
            "session_epoch": 1,
        },
        "users": [
            {
                "username": "accountant",
                "password_hash": hash_password(init_acc_pw),
                "temp_password_hint": init_acc_pw if not is_demo else "Demo#2026",
                "role": "Accountant",
                "active": True,
                "must_change_password": False,
                "mfa_enabled": False,
                "failed_attempts": 0,
                "locked": False,
                "session_epoch": 1,
                "permissions": [k for k, _, _ in NAV_ITEMS if k != "settings"],
                "last_login": "لم يسجل بعد",
                "login_history": [],
                "password_history": [],
            }
        ],
        "chart": chart,
        "suppliers": [{"code": "SUP-01", "name": "شركة الخدمات القانونية", "phone": "0509998877", "balance": 0.0}],
        "clients": [
            {"code": "CL-001", "name": "سالم فهد الدوسري", "phone": "0554443322", "sector": "حكومي", "salary": 15000.0, "existing_installment": 2500.0, "total_debt": 120000.0, "paid": 30000.0, "remaining": 90000.0, "status": "تحت التحصيل"}
        ],
        "partners": partners,
        "vouchers": [],
        "journal": [],
        "files": [],
        "audit_logs": [],
    }


def init_platform() -> dict:
    if "sadad_v5" not in st.session_state:
        init_admin_pw = secrets.token_urlsafe(9)
        daman = make_tenant("SADAD-001", "مكتب ضمان السداد لتحصيل الديون", plan="Enterprise", status="active", days=365)
        demo = make_tenant("DEMO-01", "نسخة تجريبية (بيانات وهمية)", plan="Enterprise", status="trial", days=1, is_demo=True)
        demo["users"][0]["username"] = "demo_acc"
        demo["users"][0]["password_hash"] = hash_password("Demo#2026")
        st.session_state.sadad_v5 = {
            "super_admin": {
                "username": "admin_init",
                "password_hash": hash_password(init_admin_pw),
                "temp_password_hint": init_admin_pw,
                "must_change_password": True,
                "failed_attempts": 0,
                "locked": False,
                "session_epoch": 1,
                "password_history": [],
            },
            "plans": DEFAULT_PLANS,
            "tenants": {"SADAD-001": daman, "DEMO-01": demo},
            "payments": [
                {"invoice_no": "INV-2026-0001", "tenant_id": "SADAD-001", "plan": "Enterprise", "method": "Mada", "subtotal": 14740.2, "vat": 2211.03, "total": 16951.23, "date": date.today().isoformat(), "status": "Paid"}
            ],
        }
    return st.session_state.sadad_v5


def rebuild_ledger(t_obj: dict) -> None:
    chart = t_obj.setdefault("chart", {k: dict(v) for k, v in DEFAULT_CHART.items()})
    for acc in chart.values():
        acc["balance"] = float(acc.get("opening_balance", 0.0))
    journal = []
    for i, v in enumerate(t_obj.get("vouchers", []), start=1):
        amt = float(v.get("amount", 0.0))
        dr, cr = v.get("debit_acc", ""), v.get("credit_acc", "")
        if dr in chart:
            a = chart[dr]
            a["balance"] = a["balance"] + amt if a.get("balance_type") == "مدين" else a["balance"] - amt
        if cr in chart:
            a = chart[cr]
            a["balance"] = a["balance"] + amt if a.get("balance_type") == "دائن" else a["balance"] - amt
        journal.append({
            "رقم القيد": v.get("voucher_no", f"JV-{i:04d}"),
            "التاريخ": v.get("date"),
            "النوع": v.get("type"),
            "الطرف": v.get("party", ""),
            "مدين": dr,
            "دائن": cr,
            "المبلغ": round(amt, 2),
            "البيان": v.get("desc", ""),
            "المحاسب": v.get("created_by", ""),
        })
    t_obj["journal"] = journal


def apply_smacc_theme(theme_mode: str, primary: str, lang: str) -> None:
    dir_css = "rtl" if lang == "ar" else "ltr"
    align_css = "right" if lang == "ar" else "left"
    bg = "#0F172A" if theme_mode == "dark" else "#F4F6F9"
    surface = "#1E293B" if theme_mode == "dark" else "#FFFFFF"
    fg = "#F8FAFC" if theme_mode == "dark" else "#0F2942"
    st.markdown(
        f"""
        <style>
            @import url('https://fonts.googleapis.com/css2?family=IBM+Plex+Sans+Arabic:wght@400;500;600;700&family=Inter:wght@400;600;700&display=swap');
            html, body, [class*="css"] {{
                font-family: 'IBM Plex Sans Arabic', 'Inter', Arial, sans-serif;
                direction: {dir_css};
                text-align: {align_css};
                font-variant-numeric: tabular-nums;
            }}
            .stApp {{ background: {bg}; color: {fg}; }}
            .smacc-top {{
                background: {primary};
                color: #FFFFFF;
                padding: 14px 20px;
                border-radius: 6px;
                border-bottom: 3px solid #B68D2C;
                margin-bottom: 14px;
            }}
            .smacc-card {{
                background: {surface};
                border: 1px solid #CBD5E1;
                border-top: 3px solid {primary};
                border-radius: 6px;
                padding: 12px 16px;
                margin-bottom: 10px;
            }}
            .voucher-sheet {{
                background: #FFFFFF;
                color: #0F172A;
                border: 2px solid #0F2942;
                border-radius: 4px;
                padding: 18px;
                margin-top: 10px;
            }}
            .demo-pill {{
                background: #FEF3C7;
                color: #92400E;
                border: 1px solid #F59E0B;
                padding: 3px 10px;
                border-radius: 4px;
                font-weight: 700;
                font-size: 12px;
            }}
            @media print {{
                [data-testid="stSidebar"], .stButton, .stDownloadButton, header, footer {{ display: none !important; }}
                .stApp {{ background: #FFFFFF !important; }}
            }}
        </style>
        """,
        unsafe_allow_html=True,
    )


def render_voucher_document(v: dict, branding: dict) -> None:
    amt = float(v.get("amount", 0.0))
    doc_html = f"""
    <div class="voucher-sheet">
        <div style="display:flex;justify-content:space-between;border-bottom:1.5px solid #0F2942;padding-bottom:8px;">
            <div>
                <h4 style="margin:0;color:#0F2942;">{html.escape(branding['org_name'])}</h4>
                <small>س.ت: {html.escape(branding['cr_number'])} | {html.escape(branding['address'])}</small>
            </div>
            <div style="text-align:left;">
                <strong>{html.escape(v.get('type', 'سند'))}</strong><br/>
                <small>رقم: {html.escape(v.get('voucher_no', ''))} | التاريخ: {html.escape(v.get('date', ''))}</small>
            </div>
        </div>
        <p style="margin-top:10px;"><strong>الطرف / المستفيد:</strong> {html.escape(v.get('party', '-'))} | <strong>المبلغ:</strong> {amt:,.2f} {DEFAULT_CURRENCY}</p>
        <p><strong>المبلغ بالحروف:</strong> {html.escape(amount_in_words_ar(amt))}</p>
        <p><strong>البيان:</strong> {html.escape(v.get('desc', '-'))}</p>
        <div style="display:flex;justify-content:space-between;margin-top:28px;font-size:13px;">
            <div>المحاسب: {html.escape(v.get('created_by', ''))} — التوقيع: _____________</div>
            <div>الاعتماد / المدير: _____________</div>
        </div>
    </div>
    """
    st.markdown(doc_html, unsafe_allow_html=True)
    st.download_button("⬇️ طباعة / حفظ المستند (HTML)", doc_html.encode("utf-8"), f"{v.get('voucher_no','doc')}.html", "text/html", key=f"dl_{v.get('voucher_no')}")


platform = init_platform()
tenants = platform["tenants"]
st.session_state.setdefault("lang", "ar")
st.session_state.setdefault("theme", "light")
st.session_state.setdefault("session", None)
st.session_state.setdefault("show_login_settings", False)

lang = st.session_state.lang
d_tenant = tenants["SADAD-001"]
apply_smacc_theme(st.session_state.theme, d_tenant["branding"]["primary_color"], lang)

# ==============================================================================
# 1. شاشة الدخول الاحترافية + TRY DEMO + إعدادات الدخول
# ==============================================================================
if st.session_state.session is None:
    h1, h2 = st.columns([6, 2])
    h1.markdown(f'<div class="smacc-top"><h3 style="margin:0;">{html.escape(d_tenant["branding"]["org_name"])}</h3><small>{APP_VERSION}</small></div>', unsafe_allow_html=True)
    with h2:
        c_l, c_s = st.columns(2)
        if c_l.button("EN / AR", use_container_width=True):
            st.session_state.lang = "en" if lang == "ar" else "ar"
            st.rerun()
        if c_s.button("⚙️", use_container_width=True):
            st.session_state.show_login_settings = not st.session_state.show_login_settings
            st.rerun()

    if st.session_state.show_login_settings:
        with st.expander("إعدادات شاشة الدخول (مصرح بها)", expanded=True):
            s1, s2, s3 = st.columns(3)
            st.session_state.theme = s1.selectbox("المظهر", ["light", "dark"], index=0 if st.session_state.theme == "light" else 1)
            s2.info(f"الحالة: متصل | الإصدار: {APP_VERSION}")
            s3.caption(f"الدعم: {d_tenant['branding']['email']} | {d_tenant['branding']['phone']}")

    st.info(f"بيانات التثبيت الأولية (تُغيّر عند أول دخول): مدير النظام `{platform['super_admin']['username']}` / `{platform['super_admin']['temp_password_hint']}` — محاسب مكتب الضمان `{d_tenant['users'][0]['username']}` / `{d_tenant['users'][0]['temp_password_hint']}`")

    tab_login, tab_sales = st.tabs(["تسجيل الدخول", "الاشتراكات والمبيعات (SaaS)"])
    with tab_login:
        col_f, col_d = st.columns([3, 2])
        with col_f:
            with st.form("login_form"):
                t_sel = st.selectbox("المنشأة", [k for k in tenants.keys() if k != "DEMO-01"])
                user_in = st.text_input("اسم المستخدم" if lang == "ar" else "Username")
                show_pw = st.checkbox("إظهار كلمة المرور" if lang == "ar" else "Show Password")
                pw_in = st.text_input("كلمة المرور" if lang == "ar" else "Password", type="default" if show_pw else "password")
                mfa_in = st.text_input("رمز التحقق الثنائي MFA (اختياري / 000000)")
                st.checkbox("تذكرني" if lang == "ar" else "Remember Me")
                go = st.form_submit_button("دخول" if lang == "ar" else "Login", use_container_width=True)

                if go:
                    u = user_in.strip()
                    sa = platform["super_admin"]
                    if u == sa["username"]:
                        if sa["locked"]:
                            st.error("حساب المدير مقفل بسبب محاولات فاشلة.")
                        elif verify_password(pw_in, sa["password_hash"]):
                            sa["failed_attempts"] = 0
                            st.session_state.session = {"scope": "super_admin", "tenant_id": None, "username": u, "role": "SuperAdmin", "epoch": sa["session_epoch"], "permissions": ["ALL"]}
                            st.rerun()
                        else:
                            sa["failed_attempts"] += 1
                            if sa["failed_attempts"] >= 5:
                                sa["locked"] = True
                            st.error("بيانات الدخول غير صحيحة.")
                    else:
                        t_obj = tenants[t_sel]
                        rec = next((x for x in t_obj["users"] if x["username"] == u), None)
                        if not rec or not rec.get("active"):
                            st.error("الحساب غير موجود أو معطل.")
                        elif rec.get("locked"):
                            st.error("الحساب مقفل؛ يرجى مراجعة المدير.")
                        elif rec.get("mfa_enabled") and mfa_in.strip() != "000000":
                            st.error("رمز MFA غير صحيح.")
                        elif verify_password(pw_in, rec["password_hash"]):
                            rec["failed_attempts"] = 0
                            rec["last_login"] = datetime.now().strftime("%Y-%m-%d %H:%M")
                            rec["login_history"].insert(0, rec["last_login"])
                            audit_log(t_obj, u, "LOGIN_SUCCESS")
                            st.session_state.session = {"scope": "tenant", "tenant_id": t_sel, "username": u, "role": rec["role"], "epoch": rec["session_epoch"], "permissions": rec["permissions"]}
                            st.rerun()
                        else:
                            rec["failed_attempts"] += 1
                            if rec["failed_attempts"] >= t_obj["subscription"].get("max_lock_attempts", 5):
                                rec["locked"] = True
                            audit_log(t_obj, u, "LOGIN_FAILED")
                            st.error("كلمة المرور غير صحيحة.")

            if st.button("نسيت كلمة المرور؟"):
                st.warning("لإعادة التعيين الفوري، استخدم صلاحية المدير من إدارة المستخدمين.")

        with col_d:
            st.markdown('<div class="smacc-card"><span class="demo-pill">DEMO VERSION</span><h4>استكشاف فوري ببيانات وهمية</h4><p>معزول تماماً عن قاعدة الإنتاج ويُعاد ضبطه تلقائياً.</p></div>', unsafe_allow_html=True)
            if st.button("TRY DEMO VERSION", type="primary", use_container_width=True):
                tenants["DEMO-01"] = make_tenant("DEMO-01", "نسخة تجريبية (بيانات وهمية)", plan="Enterprise", status="trial", days=1, is_demo=True)
                tenants["DEMO-01"]["users"][0]["username"] = "demo_acc"
                tenants["DEMO-01"]["users"][0]["password_hash"] = hash_password("Demo#2026")
                st.session_state.session = {"scope": "tenant", "tenant_id": "DEMO-01", "username": "demo_acc", "role": "Demo", "epoch": 1, "permissions": ["ALL"]}
                st.rerun()

    with tab_sales:
        cols = st.columns(4)
        for i, (pname, pcfg) in enumerate(platform["plans"].items()):
            cols[i].markdown(f'<div class="smacc-card"><h4>{pname}</h4><h3>{pcfg["price_monthly"]:,.0f} {DEFAULT_CURRENCY}</h3><small>مستخدمون: {pcfg["max_users"]} | سعة: {pcfg["storage_gb"]} GB</small></div>', unsafe_allow_html=True)
        with st.form("buy_saas"):
            c1, c2, c3 = st.columns(3)
            org_n = c1.text_input("اسم المنشأة")
            pl_s = c2.selectbox("الباقة", list(platform["plans"].keys()))
            pay_m = c3.selectbox("الدفع", ["Mada", "Visa", "Mastercard", "Apple Pay", "Bank Transfer"])
            if st.form_submit_button("إصدار ترخيص وفاتورة ضريبية (15% VAT)") and org_n.strip():
                tid = f"SADAD-{len(tenants)+100}"
                tenants[tid] = make_tenant(tid, org_n.strip(), plan=pl_s, status="active")
                sub_amt = platform["plans"][pl_s]["price_monthly"]
                vat = round(sub_amt * VAT_RATE, 2)
                platform["payments"].append({"invoice_no": f"INV-{date.today().year}-{len(platform['payments'])+1:04d}", "tenant_id": tid, "plan": pl_s, "method": pay_m, "subtotal": sub_amt, "vat": vat, "total": round(sub_amt + vat, 2), "date": date.today().isoformat(), "status": "Paid"})
                st.success(f"تم إنشاء المنشأة {tid} بنجاح.")
    st.stop()

# ==============================================================================
# 2. التحقق من الجلسة وإجبار تغيير كلمة المرور المؤقتة
# ==============================================================================
sess = st.session_state.session
if sess["scope"] == "super_admin":
    sa = platform["super_admin"]
    if sess["epoch"] != sa["session_epoch"]:
        st.session_state.session = None
        st.rerun()
    if sa.get("must_change_password"):
        st.warning("إلزامي: يجب تغيير كلمة المرور المؤقتة لمدير النظام قبل المتابعة.")
        with st.form("force_sa_pw"):
            npw = st.text_input("كلمة المرور الجديدة", type="password")
            cpw = st.text_input("تأكيد كلمة المرور", type="password")
            if st.form_submit_button("حفظ وتفعيل"):
                ok, msg = validate_password_strength(npw)
                if not ok:
                    st.error(msg)
                elif npw != cpw:
                    st.error("غير متطابقة.")
                else:
                    sa["password_hash"] = hash_password(npw)
                    sa["must_change_password"] = False
                    sa["session_epoch"] += 1
                    st.session_state.session = None
                    st.success("تم التغيير وإبطال الجلسات السابقة؛ سجل الدخول مجدداً.")
                    st.rerun()
        st.stop()

    with st.sidebar:
        if st.button("خروج", use_container_width=True):
            st.session_state.session = None
            st.rerun()
    st.header("لوحة مالك المنصة (Super Admin)")
    t_rows = [{"Tenant": k, "المنشأة": v["branding"]["org_name"], "الباقة": v["subscription"]["plan"], "الحالة": v["subscription"]["status"], "المفتاح": v["subscription"]["license_key"]} for k, v in tenants.items() if not v.get("is_demo")]
    st.dataframe(pd.DataFrame(t_rows), use_container_width=True)
    st.subheader("الفواتير الضريبية (VAT 15%)")
    st.dataframe(pd.DataFrame(platform["payments"]), use_container_width=True)
    st.stop()

# ==============================================================================
# 3. بيئة المنشأة / مكتب ضمان السداد (SMACC-Inspired Workspace)
# ==============================================================================
t_obj = tenants[sess["tenant_id"]]
user_rec = next((x for x in t_obj["users"] if x["username"] == sess["username"]), None)
if user_rec and sess["epoch"] != user_rec["session_epoch"]:
    st.session_state.session = None
    st.rerun()

branding = t_obj["branding"]
chart = t_obj["chart"]
perms = set(sess.get("permissions", []))
can_edit = (sess["role"] != "Demo") and (t_obj["subscription"]["status"] in ("active", "trial"))

with st.sidebar:
    st.markdown(f"**{branding['org_name']}**")
    if t_obj.get("is_demo"):
        st.markdown('<span class="demo-pill">DEMO VERSION</span>', unsafe_allow_html=True)
    nav_keys = [k for k, _, _ in NAV_ITEMS if "ALL" in perms or k in perms]
    nav_labels = {k: (ar if lang == "ar" else en) for k, ar, en in NAV_ITEMS}
    active_nav = st.radio("القائمة المحاسبية", nav_keys, format_func=lambda x: nav_labels[x])
    st.markdown("---")
    if st.button("تسجيل الخروج", use_container_width=True):
        st.session_state.session = None
        st.rerun()

st.markdown(f'<div class="smacc-top"><h3 style="margin:0;">{html.escape(branding["org_name"])} — {html.escape(nav_labels[active_nav])}</h3><small>المستخدم: {html.escape(sess["username"])} | الدور: {html.escape(sess["role"])}</small></div>', unsafe_allow_html=True)

rev = sum(float(v["balance"]) for k, v in chart.items() if k.startswith("4"))
exp = sum(float(v["balance"]) for k, v in chart.items() if k.startswith("5"))
cash = float(chart["1101"]["balance"]) + float(chart["1102"]["balance"]) + float(chart["1103"]["balance"])
debt_rem = sum(float(c["remaining"]) for c in t_obj["clients"])

if active_nav == "dashboard":
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("السيولة (صندوق/بنك/شبكة)", f"{cash:,.2f} {DEFAULT_CURRENCY}")
    c2.metric("الإيرادات", f"{rev:,.2f} {DEFAULT_CURRENCY}")
    c3.metric("صافي الربح", f"{rev - exp:,.2f} {DEFAULT_CURRENCY}")
    c4.metric("المتبقي من الديون", f"{debt_rem:,.2f} {DEFAULT_CURRENCY}")
    st.dataframe(pd.DataFrame(t_obj["journal"][-15:]), use_container_width=True)

elif active_nav in ("receipts", "payments", "journals"):
    v_default = {"receipts": "سند قبض", "payments": "سند صرف", "journals": "قيد يومية"}[active_nav]
    acc_opts = {f"{k} - {v['name']}": k for k, v in sorted(chart.items())}
    with st.form("v_entry", clear_on_submit=True):
        c1, c2, c3, c4 = st.columns(4)
        v_type = c1.selectbox("نوع المستند", ["سند قبض", "سند صرف", "قيد يومية"], index=["سند قبض", "سند صرف", "قيد يومية"].index(v_default))
        v_date = c2.date_input("التاريخ", value=date.today())
        party = c3.text_input("العميل / المورد / المستفيد")
        amt = c4.number_input("المبلغ", min_value=0.0, step=100.0)
        c5, c6, c7 = st.columns(3)
        dr_k = c5.selectbox("مدين", list(acc_opts.keys()))
        cr_k = c6.selectbox("دائن", list(acc_opts.keys()), index=min(6, len(acc_opts) - 1))
        desc = c7.text_input("البيان")
        if st.form_submit_button("حفظ وترحيل", disabled=not can_edit) and amt > 0:
            v_no = f"V-{len(t_obj['vouchers'])+1:04d}"
            rec = {"voucher_no": v_no, "date": v_date.isoformat(), "type": v_type, "party": party.strip(), "debit_acc": acc_opts[dr_k], "credit_acc": acc_opts[cr_k], "amount": float(amt), "desc": desc.strip(), "created_by": sess["username"]}
            t_obj["vouchers"].append(rec)
            rebuild_ledger(t_obj)
            audit_log(t_obj, sess["username"], "POST_VOUCHER", f"{v_no} {amt}")
            st.rerun()
    if t_obj["vouchers"]:
        st.dataframe(pd.DataFrame(t_obj["vouchers"]), use_container_width=True)
        pick_no = st.selectbox("معاينة وطباعة مستند", [x["voucher_no"] for x in t_obj["vouchers"]])
        render_voucher_document(next(x for x in t_obj["vouchers"] if x["voucher_no"] == pick_no), branding)

elif active_nav in ("clients", "statements", "collection"):
    with st.form("cl_add", clear_on_submit=True):
        c1, c2, c3 = st.columns(3)
        cn = c1.text_input("اسم العميل")
        cp = c2.text_input("الجوال")
        cd = c3.number_input("إجمالي الدين", min_value=0.0, step=1000.0)
        if st.form_submit_button("إضافة عميل", disabled=not can_edit) and cn.strip():
            t_obj["clients"].append({"code": f"CL-{len(t_obj['clients'])+1:03d}", "name": cn.strip(), "phone": cp.strip(), "sector": "حكومي", "salary": 0.0, "existing_installment": 0.0, "total_debt": float(cd), "paid": 0.0, "remaining": float(cd), "status": "تحت التحصيل"})
            st.rerun()
    st.dataframe(pd.DataFrame(t_obj["clients"]), use_container_width=True)

elif active_nav == "suppliers":
    st.dataframe(pd.DataFrame(t_obj["suppliers"]), use_container_width=True)

elif active_nav in ("coa", "ledger", "cash", "bank", "pos", "reports"):
    rows = [{"الحساب": k, "الاسم": v["name"], "النوع": v["type"], "الرصيد": round(float(v["balance"]), 2)} for k, v in sorted(chart.items())]
    df_r = pd.DataFrame(rows)
    st.dataframe(df_r, use_container_width=True)
    st.download_button("تصدير Excel/CSV", df_r.to_csv(index=False).encode("utf-8-sig"), "report.csv", "text/csv")

elif active_nav == "eligibility":
    c1, c2, c3 = st.columns(3)
    sec = c1.selectbox("القطاع", ["حكومي", "خاص"])
    sal = c2.number_input("الراتب", min_value=0.0, value=14000.0, step=500.0)
    inst = c3.number_input("الأقساط الحالية", min_value=0.0, value=2500.0, step=250.0)
    res = [{"الجهة": n, "الفئة": c["cat"], "القسط المتاح": round(max(0.0, sal * (c["gov_dbr"] if sec == "حكومي" else c["priv_dbr"]) - inst), 2)} for n, c in SAUDI_ENTITIES.items()]
    st.dataframe(pd.DataFrame(res), use_container_width=True)

elif active_nav in ("partners", "profit_dist"):
    net_p = rev - exp
    p_rows = [{"الشريك": p["name"], "النسبة %": p["share_pct"], "رأس المال": p["capital"], "حصة الربح": round(net_p * p["share_pct"] / 100.0, 2), "المسحوبات": p["withdrawn"]} for p in t_obj["partners"]]
    st.dataframe(pd.DataFrame(p_rows), use_container_width=True)

elif active_nav == "files":
    up = st.file_uploader("إرفاق مستند داعم")
    if up and can_edit:
        t_obj["files"].append({"name": up.name, "size_kb": round(len(up.getvalue()) / 1024, 1), "uploaded_by": sess["username"]})
    st.dataframe(pd.DataFrame(t_obj["files"]), use_container_width=True)

elif active_nav == "settings":
    st.subheader("تغيير كلمة المرور (Change Password)")
    if user_rec:
        with st.form("change_pw_form"):
            cur_pw = st.text_input("كلمة المرور الحالية", type="password")
            new_pw = st.text_input("كلمة المرور الجديدة", type="password")
            conf_pw = st.text_input("تأكيد كلمة المرور الجديدة", type="password")
            mfa_toggle = st.checkbox("تفعيل التحقق الثنائي MFA", value=bool(user_rec.get("mfa_enabled")))
            if st.form_submit_button("حفظ كلمة المرور وإبطال الجلسات الأخرى"):
                if not verify_password(cur_pw, user_rec["password_hash"]):
                    st.error("كلمة المرور الحالية غير صحيحة.")
                elif new_pw != conf_pw:
                    st.error("تأكيد كلمة المرور غير مطابق.")
                else:
                    ok, msg = validate_password_strength(new_pw)
                    if not ok:
                        st.error(msg)
                    else:
                        user_rec["password_history"].insert(0, datetime.now().strftime("%Y-%m-%d %H:%M"))
                        user_rec["password_hash"] = hash_password(new_pw)
                        user_rec["mfa_enabled"] = mfa_toggle
                        user_rec["session_epoch"] += 1
                        audit_log(t_obj, sess["username"], "PASSWORD_CHANGED")
                        st.session_state.session = None
                        st.success("تم تغيير كلمة المرور وتفعيلها فوراً.")
                        st.rerun()

    st.subheader("إدارة حسابات المحاسبين والصلاحيات")
    st.dataframe(pd.DataFrame([{"المستخدم": u["username"], "الدور": u["role"], "نشط": u["active"], "مقفل": u["locked"], "آخر دخول": u["last_login"]} for u in t_obj["users"]]), use_container_width=True)
    with st.form("manage_acc"):
        nu = st.text_input("اسم مستخدم محاسب جديد")
        npw = st.text_input("كلمة مرور أولية", type="password")
        nperms = st.multiselect("الصلاحيات", [k for k, _, _ in NAV_ITEMS], default=["dashboard", "receipts", "payments", "reports"])
        if st.form_submit_button("إنشاء حساب محاسب", disabled=not can_edit) and nu.strip() and npw:
            ok, msg = validate_password_strength(npw)
            if ok:
                t_obj["users"].append({"username": nu.strip(), "password_hash": hash_password(npw), "role": "Accountant", "active": True, "must_change_password": False, "mfa_enabled": False, "failed_attempts": 0, "locked": False, "session_epoch": 1, "permissions": nperms, "last_login": "لم يسجل بعد", "login_history": [], "password_history": []})
                audit_log(t_obj, sess["username"], "CREATE_USER", nu.strip())
                st.rerun()
            else:
                st.error(msg)

    target_u = st.selectbox("تحكم بحساب موجود", [u["username"] for u in t_obj["users"]])
    u_obj = next(u for u in t_obj["users"] if u["username"] == target_u)
    b1, b2, b3 = st.columns(3)
    if b1.button("تفعيل / تعطيل"): u_obj["active"] = not u_obj["active"]; st.rerun()
    if b2.button("فك القفل"): u_obj["failed_attempts"] = 0; u_obj["locked"] = False; st.rerun()
    if b3.button("إعادة تعيين كلمة مرور عشوائية"):
        tmp = secrets.token_urlsafe(8)
        u_obj["password_hash"] = hash_password(tmp)
        u_obj["session_epoch"] += 1
        st.info(f"كلمة المرور الجديدة لـ {target_u}: `{tmp}`")

    st.subheader("سجل التدقيق (Audit Log)")
    st.dataframe(pd.DataFrame(t_obj["audit_logs"]), use_container_width=True)
