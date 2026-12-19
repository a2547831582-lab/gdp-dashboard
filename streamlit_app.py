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
    page_title="SADAD SaaS | سداد للأعمال والاشتراكات",
    page_icon="🛡️",
    layout="wide",
    initial_sidebar_state="collapsed",
)

APP_VERSION = "4.0-COMMERCIAL"
DEFAULT_CURRENCY = "ر.س"
VAT_RATE = 0.15  # 15% VAT

DEFAULT_PLANS = {
    "Basic": {
        "price_monthly": 299.0,
        "max_users": 3,
        "storage_gb": 5,
        "modules": ["dashboard", "clients", "vouchers", "reports_basic"],
        "white_label": False,
    },
    "Professional": {
        "price_monthly": 699.0,
        "max_users": 10,
        "storage_gb": 25,
        "modules": ["dashboard", "clients", "vouchers", "accounting", "eligibility", "bank_cash", "reports"],
        "white_label": False,
    },
    "Enterprise": {
        "price_monthly": 1499.0,
        "max_users": 50,
        "storage_gb": 100,
        "modules": ["dashboard", "clients", "vouchers", "accounting", "eligibility", "bank_cash", "partners", "analytics", "reports", "audit"],
        "white_label": True,
    },
    "Custom": {
        "price_monthly": 2499.0,
        "max_users": 200,
        "storage_gb": 500,
        "modules": ["dashboard", "clients", "vouchers", "accounting", "eligibility", "bank_cash", "partners", "analytics", "reports", "audit", "api"],
        "white_label": True,
    },
}

DURATION_MULTIPLIERS = {
    "monthly": (1, 1.0),
    "quarterly": (3, 0.95),
    "semi_annual": (6, 0.90),
    "annual": (12, 0.82),
    "custom": (1, 1.0),
    "lifetime": (1200, 18.0),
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
    "1101": {"name": "الصندوق الرئيسي", "type": "أصول", "balance_type": "مدين", "opening_balance": 30000.0, "balance": 30000.0},
    "1102": {"name": "البنك / الشبكة", "type": "أصول", "balance_type": "مدين", "opening_balance": 120000.0, "balance": 120000.0},
    "1201": {"name": "ذمم العملاء", "type": "أصول", "balance_type": "مدين", "opening_balance": 0.0, "balance": 0.0},
    "2101": {"name": "دائنون / جهات تمويلية", "type": "خصوم", "balance_type": "دائن", "opening_balance": 0.0, "balance": 0.0},
    "3100": {"name": "رأس المال التأسيسي", "type": "حقوق ملكية", "balance_type": "دائن", "opening_balance": 150000.0, "balance": 150000.0},
    "4101": {"name": "إيرادات التحصيل والتسوية", "type": "إيرادات", "balance_type": "دائن", "opening_balance": 0.0, "balance": 0.0},
    "5101": {"name": "مصروفات رواتب وعمولات", "type": "مصروفات", "balance_type": "مدين", "opening_balance": 0.0, "balance": 0.0},
    "5102": {"name": "مصروفات تشغيلية", "type": "مصروفات", "balance_type": "مدين", "opening_balance": 0.0, "balance": 0.0},
}

I18N = {
    "ar": {
        "login_title": "تسجيل الدخول إلى منصة سداد",
        "username": "اسم المستخدم",
        "password": "كلمة المرور",
        "show_pass": "إظهار كلمة المرور",
        "remember": "تذكرني",
        "forgot": "نسيت كلمة المرور؟",
        "login_btn": "دخول",
        "demo_btn": "TRY DEMO VERSION",
        "sales_tab": "صفحة المبيعات والاشتراكات",
        "settings": "إعدادات شاشة الدخول",
    },
    "en": {
        "login_title": "Sign In to SADAD Platform",
        "username": "Username",
        "password": "Password",
        "show_pass": "Show Password",
        "remember": "Remember Me",
        "forgot": "Forgot Password?",
        "login_btn": "Login",
        "demo_btn": "TRY DEMO VERSION",
        "sales_tab": "Sales & Subscriptions",
        "settings": "Login Screen Settings",
    },
}


def hash_password(password: str, salt: str | None = None) -> str:
    salt = salt or secrets.token_hex(8)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), 120_000)
    return f"{salt}${dk.hex()}"


def verify_password(password: str, stored: str) -> bool:
    if "$" not in stored:
        return hmac.compare_digest(password, stored)
    salt, digest = stored.split("$", 1)
    candidate = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), 120_000).hex()
    return hmac.compare_digest(candidate, digest)


def generate_license_key(tenant_id: str, plan: str) -> str:
    raw = f"{tenant_id}:{plan}:{secrets.token_hex(6)}".encode("utf-8")
    h = hashlib.sha256(raw).hexdigest().upper()
    return f"SADAD-{h[:4]}-{h[4:8]}-{h[8:12]}"


def log_audit(tenant_obj: dict, actor: str, action: str, detail: str = "") -> None:
    logs = tenant_obj.setdefault("audit_logs", [])
    logs.insert(0, {"time": datetime.now().strftime("%Y-%m-%d %H:%M:%S"), "actor": actor, "action": action, "detail": detail})
    tenant_obj["audit_logs"] = logs[:300]


def make_tenant(
    tenant_id: str,
    name: str,
    plan: str = "Professional",
    duration_type: str = "monthly",
    custom_days: int = 30,
    status: str = "active",
    grace_days: int = 7,
    is_demo: bool = False,
) -> dict:
    days_map = {"monthly": 30, "quarterly": 90, "semi_annual": 180, "annual": 365, "custom": custom_days, "lifetime": 36500}
    days = days_map.get(duration_type, 30)
    chart = {k: dict(v) for k, v in DEFAULT_CHART.items()}
    partners = [
        {"name": "الشريك الأول", "phone": "0501111111", "acc_code": "3101001", "share_pct": 40.0, "capital": 60000.0, "withdrawn": 0.0, "token": f"P-{secrets.token_hex(3).upper()}"},
        {"name": "الشريك الثاني", "phone": "0502222222", "acc_code": "3101002", "share_pct": 30.0, "capital": 45000.0, "withdrawn": 0.0, "token": f"P-{secrets.token_hex(3).upper()}"},
        {"name": "الشريك الثالث", "phone": "0503333333", "acc_code": "3101003", "share_pct": 30.0, "capital": 45000.0, "withdrawn": 0.0, "token": f"P-{secrets.token_hex(3).upper()}"},
    ]
    for p in partners:
        chart[p["acc_code"]] = {"name": f"رأس مال الشريك ({p['name']})", "type": "حقوق ملكية", "balance_type": "دائن", "opening_balance": p["capital"], "balance": p["capital"]}

    plan_cfg = DEFAULT_PLANS.get(plan, DEFAULT_PLANS["Professional"])
    return {
        "tenant_id": tenant_id,
        "is_demo": is_demo,
        "branding": {
            "product_name": "سداد | SADAD",
            "org_name": name,
            "cr_number": "1010887766",
            "phone": "0500000000",
            "email": "info@sadad-platform.sa",
            "address": "الرياض - حي العليا",
            "logo_b64": "",
            "primary_color": "#0f2942",
            "white_label": plan_cfg["white_label"],
        },
        "subscription": {
            "plan": plan,
            "duration_type": duration_type,
            "status": status,  # active | trial | expired | suspended | cancelled
            "license_key": generate_license_key(tenant_id, plan),
            "start_date": date.today().isoformat(),
            "expiry_date": (date.today() + timedelta(days=days)).isoformat(),
            "grace_days": grace_days,
            "max_users": plan_cfg["max_users"],
            "storage_gb": plan_cfg["storage_gb"],
            "modules": list(plan_cfg["modules"]),
            "amount_paid": plan_cfg["price_monthly"],
        },
        "users": [
            {
                "username": "acc1",
                "password_hash": hash_password("1234"),
                "role": "Accountant",
                "active": True,
                "permissions": ["dashboard", "clients", "vouchers", "accounting", "eligibility", "bank_cash", "reports"],
                "last_login": "لم يسجل بعد",
                "history": [],
            }
        ],
        "chart": chart,
        "clients": [
            {"code": "CL-001", "name": "سالم فهد الدوسري", "phone": "0554443322", "sector": "حكومي", "salary": 15000.0, "existing_installment": 2500.0, "total_debt": 120000.0, "paid": 30000.0, "remaining": 90000.0, "status": "تحت التحصيل"}
        ],
        "partners": partners,
        "vouchers": [],
        "journal": [],
        "invoices": [],
        "tickets": [],
        "audit_logs": [],
    }


def init_platform() -> dict:
    if "sadad_platform" not in st.session_state:
        daman = make_tenant("SADAD-001", "مكتب ضمان السداد لتحصيل الديون", plan="Enterprise", duration_type="annual", status="active")
        demo = make_tenant("DEMO-SANDBOX", "نسخة تجريبية (بيانات وهمية)", plan="Enterprise", duration_type="custom", custom_days=1, status="trial", is_demo=True)
        demo["clients"] = [
            {"code": "DM-101", "name": "عميل تجريبي 1", "phone": "0500000001", "sector": "حكومي", "salary": 14000.0, "existing_installment": 2000.0, "total_debt": 80000.0, "paid": 20000.0, "remaining": 60000.0, "status": "تجريبي"},
            {"code": "DM-102", "name": "عميل تجريبي 2", "phone": "0500000002", "sector": "خاص", "salary": 11000.0, "existing_installment": 1500.0, "total_debt": 50000.0, "paid": 10000.0, "remaining": 40000.0, "status": "تجريبي"},
        ]
        st.session_state.sadad_platform = {
            "super_admin": {"username": "superadmin", "password_hash": hash_password("admin123")},
            "plans": DEFAULT_PLANS,
            "trial_config": {"days": 14, "plan": "Professional", "grace_days": 7},
            "announcements": ["مرحباً بكم في منصة سداد التجارية v4.0 — تم تفعيل الفوترة الضريبية وبوابات الشركاء."],
            "tenants": {"SADAD-001": daman, "DEMO-SANDBOX": demo},
            "payments": [
                {"invoice_no": "INV-2026-0001", "tenant_id": "SADAD-001", "plan": "Enterprise", "method": "Mada", "subtotal": 14740.2, "vat": 2211.03, "total": 16951.23, "date": date.today().isoformat(), "status": "Paid"}
            ],
        }
    return st.session_state.sadad_platform


def tenant_access_mode(tenant_obj: dict) -> tuple[str, str]:
    sub = tenant_obj["subscription"]
    if sub.get("status") == "suspended":
        return "blocked", "الاشتراك موقوف من إدارة المنصة."
    if sub.get("status") == "cancelled":
        return "blocked", "تم إلغاء الاشتراك."
    if sub.get("duration_type") == "lifetime":
        return "full", "ترخيص مدى الحياة"
    try:
        exp = date.fromisoformat(sub["expiry_date"])
    except Exception:
        return "full", "ساري"
    today = date.today()
    if today <= exp:
        return "full", f"ساري حتى {exp.isoformat()}"
    grace = int(sub.get("grace_days", 7))
    if today <= exp + timedelta(days=grace):
        return "readonly", f"انتهى الاشتراك — فترة سماح (قراءة فقط) حتى {(exp + timedelta(days=grace)).isoformat()}"
    return "readonly", f"انتهى الاشتراك بتاريخ {exp.isoformat()} — البيانات محفوظة في وضع قراءة فقط (يرجى التجديد)."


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
        journal.append({"رقم القيد": v.get("voucher_no", f"JV-{i:04d}"), "التاريخ": v.get("date"), "النوع": v.get("type"), "مدين": dr, "دائن": cr, "المبلغ": round(amt, 2), "البيان": v.get("desc", "")})
    t_obj["journal"] = journal


def apply_theme(theme_mode: str, primary_color: str, lang: str) -> None:
    direction = "rtl" if lang == "ar" else "ltr"
    align = "right" if lang == "ar" else "left"
    bg = "#0f172a" if theme_mode == "dark" else "#f4f6f9"
    card_bg = "#1e293b" if theme_mode == "dark" else "#ffffff"
    fg = "#f8fafc" if theme_mode == "dark" else "#0f172a"
    st.markdown(
        f"""
        <style>
            @import url('https://fonts.googleapis.com/css2?family=Cairo:wght@400;600;700;800&display=swap');
            html, body, [class*="css"] {{ font-family: 'Cairo', sans-serif; direction: {direction}; text-align: {align}; }}
            .stApp {{ background: {bg}; color: {fg}; }}
            .box-card {{ background: {card_bg}; border: 1px solid #cbd5e1; border-right: 5px solid {primary_color}; border-radius: 10px; padding: 16px; margin-bottom: 12px; }}
            .demo-badge {{ background: #f59e0b; color: #111827; font-weight: 800; padding: 4px 12px; border-radius: 999px; display: inline-block; font-size: 12px; }}
        </style>
        """,
        unsafe_allow_html=True,
    )


platform = init_platform()
tenants = platform["tenants"]

st.session_state.setdefault("lang", "ar")
st.session_state.setdefault("theme", "light")
st.session_state.setdefault("session", None)  # {"scope": "super_admin" | "tenant", "tenant_id": ..., "username": ..., "role": ..., "permissions": [...]}
st.session_state.setdefault("show_login_settings", False)
st.session_state.setdefault("public_view", "login")  # login | sales

lang = st.session_state.lang
t_txt = I18N[lang]
active_tenant_id = st.session_state.session["tenant_id"] if (st.session_state.session and st.session_state.session.get("tenant_id")) else "SADAD-001"
active_branding = tenants.get(active_tenant_id, next(iter(tenants.values())))["branding"]
apply_theme(st.session_state.theme, active_branding.get("primary_color", "#0f2942"), lang)

# ==============================================================================
# شاشة الدخول الاحترافية + TRY DEMO + إعدادات الدخول + صفحة المبيعات
# ==============================================================================
if st.session_state.session is None:
    top_l, top_r = st.columns([6, 2])
    with top_l:
        st.markdown(f"### {html.escape(active_branding['product_name'])} — {html.escape(active_branding['org_name'])}")
    with top_r:
        c_lang, c_set = st.columns(2)
        if c_lang.button("EN / AR", use_container_width=True):
            st.session_state.lang = "en" if lang == "ar" else "ar"
            st.rerun()
        if c_set.button("⚙️", help=t_txt["settings"], use_container_width=True):
            st.session_state.show_login_settings = not st.session_state.show_login_settings
            st.rerun()

    if st.session_state.show_login_settings:
        with st.expander(t_txt["settings"], expanded=True):
            sc1, sc2, sc3 = st.columns(3)
            st.session_state.theme = sc1.selectbox("Theme", ["light", "dark"], index=0 if st.session_state.theme == "light" else 1)
            sc2.info(f"Version: {APP_VERSION} | Status: Online")
            sc3.caption(f"Support: {active_branding['email']} | {active_branding['phone']}")
            st.caption("إعدادات الأمان والربط الحساسة محمية ولا تظهر إلا بعد مصادقة مدير النظام.")

    nav_login, nav_sales = st.tabs([t_txt["login_title"], t_txt["sales_tab"]])

    with nav_login:
        col_form, col_demo = st.columns([3, 2])
        with col_form:
            if active_branding.get("logo_b64"):
                st.image(base64.b64decode(active_branding["logo_b64"]), width=110)
            with st.form("login_form"):
                tenant_choice = st.selectbox("المنشأة / Tenant ID", list(tenants.keys()))
                username = st.text_input(t_txt["username"], placeholder="superadmin أو acc1")
                show_pw = st.checkbox(t_txt["show_pass"])
                password = st.text_input(t_txt["password"], type="default" if show_pw else "password")
                remember = st.checkbox(t_txt["remember"])
                submitted = st.form_submit_button(t_txt["login_btn"], use_container_width=True)

                if submitted:
                    u = username.strip()
                    if u == platform["super_admin"]["username"] and verify_password(password, platform["super_admin"]["password_hash"]):
                        st.session_state.session = {"scope": "super_admin", "tenant_id": None, "username": u, "role": "SuperAdmin", "permissions": ["ALL"]}
                        st.rerun()
                    t_obj = tenants.get(tenant_choice)
                    user_rec = next((x for x in t_obj.get("users", []) if x["username"] == u and x.get("active", True)), None)
                    if user_rec and verify_password(password, user_rec["password_hash"]):
                        user_rec["last_login"] = datetime.now().strftime("%Y-%m-%d %H:%M")
                        user_rec.setdefault("history", []).insert(0, user_rec["last_login"])
                        log_audit(t_obj, u, "LOGIN", f"Remember={remember}")
                        st.session_state.session = {
                            "scope": "tenant",
                            "tenant_id": tenant_choice,
                            "username": u,
                            "role": user_rec["role"],
                            "permissions": user_rec["permissions"],
                        }
                        st.rerun()
                    else:
                        st.error("بيانات الدخول غير صحيحة أو الحساب معطل.")

            if st.button(t_txt["forgot"]):
                st.info("لإعادة تعيين كلمة المرور، تواصل مع مدير النظام أو استخدم لوحة إدارة التراخيص.")

        with col_demo:
            st.markdown('<div class="box-card"><span class="demo-badge">DEMO VERSION</span><h4>استكشف النظام بدون تسجيل</h4><p>بيئة معزولة ببيانات وهمية، لا تعدّل قاعدة الإنتاج، وتُعاد تهيئتها تلقائياً.</p></div>', unsafe_allow_html=True)
            if st.button(t_txt["demo_btn"], type="primary", use_container_width=True):
                demo_fresh = make_tenant("DEMO-SANDBOX", "نسخة تجريبية (بيانات وهمية)", plan="Enterprise", duration_type="custom", custom_days=1, status="trial", is_demo=True)
                tenants["DEMO-SANDBOX"] = demo_fresh
                st.session_state.session = {"scope": "tenant", "tenant_id": "DEMO-SANDBOX", "username": "demo_visitor", "role": "Demo", "permissions": ["ALL"]}
                st.rerun()

    with nav_sales:
        st.subheader("باقات الاشتراك والترخيص التجاري (SaaS)")
        p_cols = st.columns(4)
        for idx, (pname, pcfg) in enumerate(platform["plans"].items()):
            with p_cols[idx]:
                st.markdown(f'<div class="box-card"><h4>{pname}</h4><h3>{pcfg["price_monthly"]:,.0f} {DEFAULT_CURRENCY}/شهر</h3><p>مستخدمون: {pcfg["max_users"]} | سعة: {pcfg["storage_gb"]} GB</p></div>', unsafe_allow_html=True)

        with st.form("purchase_form"):
            c1, c2, c3 = st.columns(3)
            org_name = c1.text_input("اسم المنشأة الجديدة")
            plan_sel = c2.selectbox("الباقة", list(platform["plans"].keys()), index=1)
            dur_sel = c3.selectbox("مدة الاشتراك", list(DURATION_MULTIPLIERS.keys()))
            c4, c5 = st.columns(2)
            pay_method = c4.selectbox("وسيلة الدفع المعتمدة", ["Mada", "Visa", "Mastercard", "Apple Pay", "Bank Transfer"])
            mode_action = c5.radio("نوع الطلب", ["شراء اشتراك بفاتورة ضريبية", "بدء فترة تجريبية مجانية"], horizontal=True)
            if st.form_submit_button("إتمام الطلب"):
                if org_name.strip():
                    tid = f"SADAD-{len(tenants) + 100}"
                    is_trial = mode_action.startswith("بدء فترة")
                    t_days = platform["trial_config"]["days"] if is_trial else DURATION_MULTIPLIERS[dur_sel][0] * 30
                    new_t = make_tenant(tid, org_name.strip(), plan=plan_sel, duration_type="custom" if is_trial else dur_sel, custom_days=t_days, status="trial" if is_trial else "active")
                    tenants[tid] = new_t
                    if not is_trial:
                        base_amt = platform["plans"][plan_sel]["price_monthly"] * DURATION_MULTIPLIERS[dur_sel][1]
                        vat = round(base_amt * VAT_RATE, 2)
                        inv_no = f"INV-{date.today().year}-{len(platform['payments']) + 1:04d}"
                        platform["payments"].append({"invoice_no": inv_no, "tenant_id": tid, "plan": plan_sel, "method": pay_method, "subtotal": round(base_amt, 2), "vat": vat, "total": round(base_amt + vat, 2), "date": date.today().isoformat(), "status": "Paid"})
                        st.success(f"تم إنشاء الترخيص {tid} وإصدار الفاتورة الضريبية {inv_no} (شاملة 15% VAT).")
                    else:
                        st.success(f"تم تفعيل الفترة التجريبية للمنشأة {tid} لمدة {t_days} يوم.")
    st.stop()

# ==============================================================================
# النظام ب (SUPER ADMIN): إدارة المبيعات، الاشتراكات، التراخيص، والدعم
# ==============================================================================
sess = st.session_state.session
with st.sidebar:
    st.write(f"المستخدم: **{sess['username']}** ({sess['role']})")
    if st.button("تسجيل الخروج", use_container_width=True):
        st.session_state.session = None
        st.rerun()

if sess["scope"] == "super_admin":
    st.header("لوحة مالك المنصة (Super Admin — نظام الاشتراكات)")
    t_list = [t for k, t in tenants.items() if not t.get("is_demo")]
    active_cnt = sum(1 for t in t_list if t["subscription"]["status"] == "active")
    trial_cnt = sum(1 for t in t_list if t["subscription"]["status"] == "trial")
    exp_cnt = sum(1 for t in t_list if t["subscription"]["status"] == "expired")
    susp_cnt = sum(1 for t in t_list if t["subscription"]["status"] == "suspended")
    mrr = sum(platform["plans"].get(t["subscription"]["plan"], {}).get("price_monthly", 0.0) for t in t_list if t["subscription"]["status"] == "active")

    m1, m2, m3, m4, m5 = st.columns(5)
    m1.metric("المنشآت المسجلة", len(t_list))
    m2.metric("الاشتراكات النشطة", active_cnt)
    m3.metric("الحسابات التجريبية", trial_cnt)
    m4.metric("المنتهية / الموقوفة", exp_cnt + susp_cnt)
    m5.metric("MRR (تقديري)", f"{mrr:,.0f} {DEFAULT_CURRENCY}")

    st.subheader("إدارة التراخيص والاشتراكات")
    rows = [
        {
            "Tenant ID": tid,
            "المنشأة": t["branding"]["org_name"],
            "الباقة": t["subscription"]["plan"],
            "الحالة": t["subscription"]["status"],
            "الانتهاء": t["subscription"]["expiry_date"],
            "المفتاح": t["subscription"]["license_key"],
        }
        for tid, t in tenants.items() if not t.get("is_demo")
    ]
    st.dataframe(pd.DataFrame(rows), use_container_width=True)

    sel_tid = st.selectbox("اختر منشأة للتحكم", [r["Tenant ID"] for r in rows]) if rows else None
    if sel_tid:
        sub = tenants[sel_tid]["subscription"]
        c1, c2, c3, c4 = st.columns(4)
        if c1.button("تفعيل"): sub["status"] = "active"; st.rerun()
        if c2.button("إيقاف مؤقت"): sub["status"] = "suspended"; st.rerun()
        if c3.button("تمديد 30 يوم"): sub["expiry_date"] = (date.today() + timedelta(days=30)).isoformat(); sub["status"] = "active"; st.rerun()
        if c4.button("توليد مفتاح جديد"): sub["license_key"] = generate_license_key(sel_tid, sub["plan"]); st.rerun()

    st.subheader("سجل الفواتير والمدفوعات (VAT 15%)")
    st.dataframe(pd.DataFrame(platform["payments"]), use_container_width=True)
    st.stop()

# ==============================================================================
# النظام أ (TENANT WORKSPACE): مكتب ضمان السداد / المنشأة المستأجرة
# ==============================================================================
t_obj = tenants[sess["tenant_id"]]
mode, mode_msg = tenant_access_mode(t_obj)
if t_obj.get("is_demo"):
    st.markdown('<span class="demo-badge">DEMO VERSION — بيانات وهمية معزولة</span>', unsafe_allow_html=True)
if mode == "blocked":
    st.error(mode_msg)
    st.stop()
if mode == "readonly":
    st.warning(mode_msg)

can_write = (mode == "full") and (sess["role"] != "Demo")
perms = set(sess.get("permissions", []))
def has_perm(key: str) -> bool:
    return "ALL" in perms or sess["role"] == "Admin" or key in perms

chart = t_obj.get("chart", {})
rev_tot = sum(float(v.get("balance", 0.0)) for k, v in chart.items() if str(k).startswith("4"))
exp_tot = sum(float(v.get("balance", 0.0)) for k, v in chart.items() if str(k).startswith("5"))
net_prof = rev_tot - exp_tot
cash_tot = float(chart.get("1101", {}).get("balance", 0.0)) + float(chart.get("1102", {}).get("balance", 0.0))

k1, k2, k3 = st.columns(3)
k1.metric("الصندوق والبنك", f"{cash_tot:,.2f} {DEFAULT_CURRENCY}")
k2.metric("الإيرادات", f"{rev_tot:,.2f} {DEFAULT_CURRENCY}")
k3.metric("صافي الربح", f"{net_prof:,.2f} {DEFAULT_CURRENCY}")

tab1, tab2, tab3, tab4, tab5 = st.tabs(["السندات واليومية", "ميزان المراجعة", "العملاء وDBR", "الشركاء", "المحاسبون والأمان"])

with tab1:
    if has_perm("vouchers"):
        acc_opts = {f"{k} - {v['name']}": k for k, v in sorted(chart.items())}
        with st.form("v_form", clear_on_submit=True):
            c1, c2, c3 = st.columns(3)
            v_type = c1.selectbox("النوع", ["سند قبض", "سند صرف", "قيد يومية"])
            dr_k = c2.selectbox("مدين", list(acc_opts.keys()))
            cr_k = c3.selectbox("دائن", list(acc_opts.keys()), index=min(5, len(acc_opts) - 1))
            amt = st.number_input("المبلغ", min_value=0.0, step=100.0)
            desc = st.text_input("البيان")
            if st.form_submit_button("ترحيل", disabled=not can_write) and amt > 0:
                t_obj["vouchers"].append({"voucher_no": f"V-{len(t_obj['vouchers'])+1:04d}", "date": date.today().isoformat(), "type": v_type, "debit_acc": acc_opts[dr_k], "credit_acc": acc_opts[cr_k], "amount": float(amt), "desc": desc})
                rebuild_ledger(t_obj)
                log_audit(t_obj, sess["username"], "POST_VOUCHER", f"{v_type} {amt}")
                st.rerun()
    st.dataframe(pd.DataFrame(t_obj.get("journal", [])), use_container_width=True)

with tab2:
    rows_tb = [{"الحساب": k, "الاسم": v["name"], "الرصيد": round(float(v.get("balance", 0.0)), 2)} for k, v in sorted(chart.items())]
    st.dataframe(pd.DataFrame(rows_tb), use_container_width=True)

with tab3:
    st.dataframe(pd.DataFrame(t_obj.get("clients", [])), use_container_width=True)
    sec = st.selectbox("القطاع", ["حكومي", "خاص"])
    sal = st.number_input("الراتب", min_value=0.0, value=14000.0, step=500.0)
    inst = st.number_input("الأقساط الحالية", min_value=0.0, value=2500.0, step=250.0)
    dbr_rows = [{"الجهة": n, "القسط المتاح": round(max(0.0, sal * (c["gov_dbr"] if sec == "حكومي" else c["priv_dbr"]) - inst), 2)} for n, c in SAUDI_ENTITIES.items()]
    st.dataframe(pd.DataFrame(dbr_rows), use_container_width=True)

with tab4:
    p_rows = []
    for p in t_obj.get("partners", []):
        q = urllib.parse.urlencode({"tenant": t_obj["tenant_id"], "role": "partner", "token": p["token"]})
        p_rows.append({"الشريك": p["name"], "النسبة %": p["share_pct"], "رأس المال": p["capital"], "حصة الربح": round(net_prof * p["share_pct"] / 100.0, 2), "رابط القراءة": f"https://gdp-dashboard.streamlit.app/?{q}"})
    st.dataframe(pd.DataFrame(p_rows), use_container_width=True)

with tab5:
    st.subheader("حسابات المحاسبين والصلاحيات")
    u_rows = [{"المستخدم": u["username"], "الدور": u["role"], "نشط": u["active"], "آخر دخول": u["last_login"]} for u in t_obj.get("users", [])]
    st.dataframe(pd.DataFrame(u_rows), use_container_width=True)
    with st.form("add_acc_form"):
        nu = st.text_input("اسم مستخدم محاسب جديد")
        npw = st.text_input("كلمة مرور", type="password")
        nperms = st.multiselect("الصلاحيات", ["dashboard", "clients", "vouchers", "accounting", "eligibility", "bank_cash", "reports"], default=["vouchers", "reports"])
        if st.form_submit_button("إنشاء حساب محاسب", disabled=not can_write) and nu.strip() and npw:
            t_obj["users"].append({"username": nu.strip(), "password_hash": hash_password(npw), "role": "Accountant", "active": True, "permissions": nperms, "last_login": "لم يسجل بعد", "history": []})
            log_audit(t_obj, sess["username"], "CREATE_ACCOUNTANT", nu.strip())
            st.rerun()
    st.subheader("سجل التدقيق (Audit Log)")
    st.dataframe(pd.DataFrame(t_obj.get("audit_logs", [])), use_container_width=True)
