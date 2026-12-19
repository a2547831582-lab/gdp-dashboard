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
    page_title="SADAD GUARANTEE | مكتب ضمان السداد",
    page_icon="🏛️",
    layout="wide",
    initial_sidebar_state="expanded",
)

APP_VERSION = "8.0-SMACC-FINAL"
DEFAULT_CURRENCY = "ر.س"
VAT_RATE = 0.15

PLANS = {
    "Basic": {"price_m": 299.0, "users": 3, "storage_gb": 5, "desc_ar": "عملاء، سندات، محاسبة أساسية، تقارير أساسية", "desc_en": "Customers, vouchers, core accounting, basic reports"},
    "Professional": {"price_m": 699.0, "users": 10, "storage_gb": 25, "desc_ar": "يشمل الأساسي + الأهلية والتمويل + البنك والشبكة", "desc_en": "Basic + Eligibility, banks, cash/bank/POS"},
    "Enterprise": {"price_m": 1499.0, "users": 50, "storage_gb": 100, "desc_ar": "يشمل الاحترافي + الشركاء وتوزيع الأرباح + صلاحيات متقدمة", "desc_en": "Pro + Partners, profit distribution, RBAC"},
    "Custom": {"price_m": 2499.0, "users": 200, "storage_gb": 500, "desc_ar": "هوية مخصصة، حدود موسعة، تكاملات واتفاقيات تجارية", "desc_en": "White-label branding, expanded limits, custom SLAs"},
}

DEFAULT_BANKS = {
    "مصرف الراجحي (Al Rajhi Bank)": {"active": True, "product": "التمويل الشخصي", "gov_dbr": 0.45, "priv_dbr": 0.3333, "min_sal": 4000.0, "apr": 4.25, "max_m": 60, "fee_pct": 1.0, "fee_cap": 5000.0, "max_amt": 2000000.0},
    "البنك الأهلي السعودي (SNB)": {"active": True, "product": "التمويل الشخصي المرابح", "gov_dbr": 0.45, "priv_dbr": 0.3333, "min_sal": 5000.0, "apr": 4.45, "max_m": 60, "fee_pct": 1.0, "fee_cap": 5000.0, "max_amt": 2500000.0},
    "بنك الرياض (Riyad Bank)": {"active": True, "product": "التمويل الشخصي", "gov_dbr": 0.45, "priv_dbr": 0.3333, "min_sal": 5000.0, "apr": 4.65, "max_m": 60, "fee_pct": 1.0, "fee_cap": 5000.0, "max_amt": 1500000.0},
    "البنك السعودي الفرنسي (BSF)": {"active": True, "product": "التمويل الشخصي", "gov_dbr": 0.45, "priv_dbr": 0.3333, "min_sal": 6000.0, "apr": 4.75, "max_m": 60, "fee_pct": 1.0, "fee_cap": 5000.0, "max_amt": 1500000.0},
    "البنك السعودي الأول (SAB)": {"active": True, "product": "التمويل الشخصي", "gov_dbr": 0.45, "priv_dbr": 0.3333, "min_sal": 5500.0, "apr": 4.60, "max_m": 60, "fee_pct": 1.0, "fee_cap": 5000.0, "max_amt": 2000000.0},
    "مصرف الإنماء (Alinma Bank)": {"active": True, "product": "التمويل الشخصي", "gov_dbr": 0.45, "priv_dbr": 0.3333, "min_sal": 4500.0, "apr": 4.40, "max_m": 60, "fee_pct": 1.0, "fee_cap": 5000.0, "max_amt": 2000000.0},
    "بنك البلاد (Bank Albilad)": {"active": True, "product": "التمويل الشخصي", "gov_dbr": 0.45, "priv_dbr": 0.3333, "min_sal": 4500.0, "apr": 4.35, "max_m": 60, "fee_pct": 1.0, "fee_cap": 5000.0, "max_amt": 1500000.0},
    "البنك العربي الوطني (ANB)": {"active": True, "product": "التمويل الشخصي", "gov_dbr": 0.45, "priv_dbr": 0.3333, "min_sal": 5000.0, "apr": 4.70, "max_m": 60, "fee_pct": 1.0, "fee_cap": 5000.0, "max_amt": 1500000.0},
    "بنك الجزيرة (Bank AlJazira)": {"active": True, "product": "التمويل الشخصي", "gov_dbr": 0.45, "priv_dbr": 0.3333, "min_sal": 4500.0, "apr": 4.55, "max_m": 60, "fee_pct": 1.0, "fee_cap": 5000.0, "max_amt": 1500000.0},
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
    "2101": {"name": "التزامات وجهات تمويلية", "type": "خصوم", "bal_type": "دائن", "open": 0.0, "bal": 0.0},
    "3100": {"name": "رأس المال التأسيسي", "type": "حقوق ملكية", "bal_type": "دائن", "open": 400000.0, "bal": 400000.0},
    "4101": {"name": "إيرادات التحصيل والتسوية", "type": "إيرادات", "bal_type": "دائن", "open": 0.0, "bal": 0.0},
    "5101": {"name": "مصروفات رواتب وعمولات", "type": "مصروفات", "bal_type": "مدين", "open": 0.0, "bal": 0.0},
    "5102": {"name": "مصروفات تشغيل وإيجار", "type": "مصروفات", "bal_type": "مدين", "open": 0.0, "bal": 0.0},
}

NAV = [
    ("dashboard", "📊 لوحة التحكم", "Dashboard"),
    ("customers", "👥 إدارة العملاء", "Customer Management"),
    ("eligibility", "🧮 الأهلية التمويلية", "Financing Eligibility"),
    ("banks", "🏦 البنوك", "Banks"),
    ("fins", "🏢 شركات التمويل", "Financing Companies"),
    ("receipts", "📥 سندات القبض", "Receipt Vouchers"),
    ("payments", "📤 سندات الصرف", "Payment Vouchers"),
    ("register", "🗂️ سجل السندات", "Voucher Register"),
    ("journals", "🧾 القيود اليومية", "Journal Entries"),
    ("coa", "🌳 شجرة الحسابات", "Chart of Accounts"),
    ("ledger", "📖 الأستاذ العام", "General Ledger"),
    ("cash", "💵 الصندوق", "Cashbox"),
    ("bank", "🏧 الحسابات البنكية", "Bank Accounts"),
    ("pos", "💳 الشبكة / POS", "Network / POS"),
    ("reports", "📑 التقارير المالية", "Financial Reports"),
    ("partners", "🤝 إدارة الشركاء", "Partner Management"),
    ("profit", "📈 توزيع الأرباح", "Profit Distribution"),
    ("sales", "🛒 مبيعات البرنامج", "Software Sales"),
    ("subs", "🪪 إدارة الاشتراكات", "Subscription Management"),
    ("settings", "⚙️ الإعدادات", "Settings"),
]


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
        return False, "كلمة المرور يجب أن تكون 8 أحرف على الأقل وتحتوي على حرف كبير وصغير ورقم."
    return True, "OK"


def make_org(tid: str, name: str, plan: str = "Enterprise", status: str = "active", days: int = 365, is_demo: bool = False) -> dict:
    return {
        "tenant_id": tid,
        "is_demo": is_demo,
        "org": {"name": name, "cr": "1010887766", "phone": "0500000000", "email": "accounts@daman-sadad.sa", "address": "الرياض - حي العليا", "logo_b64": ""},
        "sub": {"plan": plan, "billing": "annual", "status": status, "key": f"SADAD-{secrets.token_hex(2).upper()}-{secrets.token_hex(2).upper()}", "expiry": (date.today() + timedelta(days=days)).isoformat()},
        "users": [
            {"username": "admin", "pw_hash": hash_pw("Admin@12345"), "role": "Admin", "active": True, "must_change": not is_demo, "fails": 0, "locked": False, "epoch": 1, "perms": [k for k, _, _ in NAV], "last_login": "لم يسجل بعد"},
            {"username": "accountant", "pw_hash": hash_pw("Accountant@12345"), "role": "Accountant", "active": True, "must_change": not is_demo, "fails": 0, "locked": False, "epoch": 1, "perms": [k for k, _, _ in NAV if k not in ("subs",)], "last_login": "لم يسجل بعد"},
        ],
        "banks": {k: dict(v) for k, v in DEFAULT_BANKS.items()},
        "fins": {k: dict(v) for k, v in DEFAULT_FINS.items()},
        "chart": {k: dict(v) for k, v in DEFAULT_CHART.items()},
        "customers": [
            {"code": "CL-001", "name": "سالم فهد الدوسري", "phone": "0554443322", "sector": "حكومي", "salary": 16500.0, "installments": 2100.0, "obligations": 500.0, "simah": "منتظم", "debt": 120000.0, "paid": 35000.0, "remaining": 85000.0, "eligible": "مؤهل"},
            {"code": "CL-002", "name": "نورة سعد القحطاني", "phone": "0559988776", "sector": "خاص", "salary": 9500.0, "installments": 3400.0, "obligations": 900.0, "simah": "متعثر", "debt": 75000.0, "paid": 15000.0, "remaining": 60000.0, "eligible": "غير مؤهل"},
        ],
        "applications": [
            {"app_id": "APP-01", "customer": "سالم فهد الدوسري", "provider": "مصرف الراجحي (Al Rajhi Bank)", "amount": 180000.0, "status": "مؤهل مبدئياً"},
            {"app_id": "APP-02", "customer": "نورة سعد القحطاني", "provider": "إمكان (Emkan)", "amount": 60000.0, "status": "غير مؤهل"},
        ],
        "vouchers": [
            {"no": "RV-0001", "kind": "receipt", "date": date.today().isoformat(), "party": "سالم فهد الدوسري", "amount": 35000.0, "method": "شبكة / POS", "acc": "1103", "acc_name": "الشبكة / POS", "offset": "4101", "desc": "سداد دفعة وتسوية", "status": "Posted", "by": "accountant", "rev_of": ""},
            {"no": "PV-0001", "kind": "payment", "date": date.today().isoformat(), "party": "إيجار المكتب", "amount": 12000.0, "method": "تحويل بنكي", "acc": "1102", "acc_name": "البنك الرئيسي", "offset": "5102", "desc": "إيجار ربع سنوي", "status": "Draft", "by": "accountant", "rev_of": ""},
        ],
        "journal": [],
        "partners": [
            {"name": "الشريك الأول", "phone": "0501111111", "share": 40.0, "capital": 160000.0, "withdrawn": 0.0},
            {"name": "الشريك الثاني", "phone": "0502222222", "share": 30.0, "capital": 120000.0, "withdrawn": 0.0},
            {"name": "الشريك الثالث", "phone": "0503333333", "share": 30.0, "capital": 120000.0, "withdrawn": 0.0},
        ],
        "reports_history": [],
    }


def rebuild_ledger(t: dict) -> None:
    chart = t["chart"]
    for a in chart.values():
        a["bal"] = float(a["open"])
    journal = []
    for v in t["vouchers"]:
        if v.get("status") != "Posted":
            continue
        amt = float(v["amount"])
        dr, cr = (v["acc"], v["offset"]) if v["kind"] == "receipt" else (v["offset"], v["acc"])
        if dr in chart:
            chart[dr]["bal"] += amt if chart[dr]["bal_type"] == "مدين" else -amt
        if cr in chart:
            chart[cr]["bal"] += amt if chart[cr]["bal_type"] == "دائن" else -amt
        journal.append({"رقم السند": v["no"], "التاريخ": v["date"], "النوع": v["kind"], "الطرف": v["party"], "مدين": dr, "دائن": cr, "المبلغ": round(amt, 2), "البيان": v["desc"], "المنشئ": v["by"]})
    t["journal"] = journal


def init_platform() -> dict:
    if "sadad_v8" not in st.session_state:
        sadad = make_org("SADAD-001", "مكتب ضمان السداد لتحصيل الديون", plan="Enterprise", status="active", days=365)
        demo = make_org("DEMO-01", "نسخة تجريبية (بيانات وهمية)", plan="Enterprise", status="trial", days=1, is_demo=True)
        rebuild_ledger(sadad)
        rebuild_ledger(demo)
        st.session_state.sadad_v8 = {
            "owner": {"username": "owner", "pw_hash": hash_pw("Owner@12345"), "epoch": 1},
            "tenants": {"SADAD-001": sadad, "DEMO-01": demo},
            "invoices": [
                {"inv": "INV-2026-0001", "tenant_id": "SADAD-001", "plan": "Enterprise", "billing": "annual", "method": "Mada", "subtotal": 14740.2, "vat": 2211.03, "total": 16951.23, "date": date.today().isoformat(), "status": "Paid"}
            ],
        }
    return st.session_state.sadad_v8


def calc_financing(name: str, sal: float, inst: float, obl: float, simah: str, sec: str, amt: float, months: int, ptype: str, pname: str, cfg: dict) -> dict:
    tot_obl = inst + obl
    cap = cfg["gov_dbr"] if sec == "حكومي" else cfg["priv_dbr"]
    avail = max(0.0, sal * cap - tot_obl)
    dbr = (tot_obl / sal * 100.0) if sal > 0 else 0.0
    m = max(1, min(int(months), int(cfg["max_m"])))
    r = (cfg["apr"] / 100.0) / 12.0
    fac = ((1 - (1 + r) ** (-m)) / r) if r > 0 else float(m)
    max_fin = avail * fac
    ok = (avail > 0) and (sal >= cfg["min_sal"]) and (simah != "متعثر")
    est_amt = min(amt, max_fin, cfg["max_amt"]) if ok else 0.0
    est_inst = (est_amt / fac) if (fac > 0 and est_amt > 0) else 0.0
    fee = min(est_amt * cfg["fee_pct"] / 100.0, cfg["fee_cap"])
    total_repay = est_inst * m
    profit = max(0.0, total_repay - est_amt)
    net_recv = max(0.0, est_amt - fee)
    return {
        "العميل": name, "الجهة": pname, "النوع": ptype, "المنتج": cfg["product"],
        "الراتب": round(sal, 2), "الالتزامات": round(tot_obl, 2), "الدخل المتاح": round(avail, 2),
        "نسبة العبء %": round(dbr, 2), "الأهلية": "مؤهل مبدئياً" if ok else "غير مؤهل",
        "المطلوب": round(amt, 2), "المقدر": round(est_amt, 2), "المدة": m, "APR %": cfg["apr"],
        "القسط الشهري": round(est_inst, 2), "إجمالي الربح": round(profit, 2),
        "الرسوم الإدارية": round(fee, 2), "إجمالي السداد": round(total_repay, 2), "صافي النازل": round(net_recv, 2),
    }


def voucher_html(v: dict, org: dict) -> str:
    kind_lbl = "سند قبض / Receipt Voucher" if v["kind"] == "receipt" else "سند صرف / Payment Voucher"
    return f"""
    <div style="background:#FFFFFF;color:#0F172A;border:2px solid #0F2942;border-radius:6px;padding:18px;margin-top:8px;">
        <div style="display:flex;justify-content:space-between;border-bottom:2px solid #0F2942;padding-bottom:8px;">
            <div><h3 style="margin:0;color:#0F2942;">{html.escape(org['name'])}</h3><small>س.ت: {html.escape(org['cr'])} | {html.escape(org['address'])}</small></div>
            <div style="text-align:left;"><strong>{kind_lbl}</strong><br/><small>رقم: {v['no']} | التاريخ: {v['date']} | الحالة: {v['status']}</small></div>
        </div>
        <p style="margin-top:12px;"><strong>الطرف:</strong> {html.escape(v['party'])} | <strong>المبلغ:</strong> {float(v['amount']):,.2f} {DEFAULT_CURRENCY} | <strong>الطريقة:</strong> {html.escape(v['method'])}</p>
        <p><strong>الحساب:</strong> {v['acc']} - {html.escape(v['acc_name'])} | <strong>البيان:</strong> {html.escape(v['desc'])}</p>
        <div style="display:flex;justify-content:space-between;margin-top:30px;font-size:13px;">
            <div>المحاسب ({html.escape(v['by'])}): _______________</div>
            <div>الاعتماد / المدير العام: _______________</div>
        </div>
    </div>
    """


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
st.session_state.setdefault("edit_v", None)
st.session_state.setdefault("view_v", None)
st.session_state.setdefault("show_login_cfg", False)

lang = st.session_state.lang
apply_css(st.session_state.theme, lang)
base_org = tenants["SADAD-001"]["org"]

# ==============================================================================
# شاشة الدخول + وضع التجربة + بوابة المبيعات
# ==============================================================================
if st.session_state.session is None:
    h1, h2 = st.columns([6, 2])
    h1.markdown(f'<div class="erp-top"><h3 style="margin:0;">🏛️ {html.escape(base_org["name"])}</h3><small>{APP_VERSION} — منصة المحاسبة والتمويل واشتراكات SaaS</small></div>', unsafe_allow_html=True)
    with r_top if (r_top := h2) else h2:
        c1, c2 = st.columns(2)
        if c1.button("AR / EN", use_container_width=True): st.session_state.lang = "en" if lang == "ar" else "ar"; st.rerun()
        if c2.button("⚙️", use_container_width=True): st.session_state.show_login_cfg = not st.session_state.show_login_cfg; st.rerun()

    if st.session_state.show_login_cfg:
        with st.expander("إعدادات شاشة الدخول", expanded=True):
            st.session_state.theme = st.selectbox("المظهر", ["light", "dark"], index=0 if st.session_state.theme == "light" else 1)
            st.caption(f"الإصدار: {APP_VERSION} | الدعم: {base_org['email']}")

    st.info("بيانات التطوير: مالك المنصة `owner` / `Owner@12345` — مدير المنشأة `admin` / `Admin@12345` — محاسب `accountant` / `Accountant@12345`")
    t_login, t_sales = st.tabs(["🔐 تسجيل الدخول / Login", "🛒 موقع المبيعات والاشتراكات / Sales"])

    with t_login:
        col_l, col_d = st.columns([3, 2])
        with col_l:
            with st.form("login_form"):
                scope = st.selectbox("نوع الحساب", ["منشأة (Tenant)", "مالك المنصة (Super Admin)"])
                tid = st.selectbox("المنشأة", [k for k in tenants if k != "DEMO-01"])
                u = st.text_input("اسم المستخدم / Username", value="admin")
                show_p = st.checkbox("إظهار كلمة المرور")
                pw = st.text_input("كلمة المرور / Password", value="Admin@12345", type="default" if show_p else "password")
                st.checkbox("تذكرني / Remember Me")
                if st.form_submit_button("دخول / Login", use_container_width=True):
                    if scope.startswith("مالك"):
                        ow = plat["owner"]
                        if u.strip() == ow["username"] and verify_pw(pw, ow["pw_hash"]):
                            st.session_state.session = {"scope": "owner", "tenant_id": None, "username": ow["username"], "role": "Owner", "epoch": ow["epoch"], "perms": ["ALL"]}
                            st.rerun()
                        else:
                            st.error("بيانات مالك المنصة غير صحيحة.")
                    else:
                        t_obj = tenants[tid]
                        rec = next((x for x in t_obj["users"] if x["username"] == u.strip()), None)
                        if not rec or not rec["active"] or rec["locked"]:
                            st.error("الحساب غير متاح أو مقفل.")
                        elif verify_pw(pw, rec["pw_hash"]):
                            rec["fails"] = 0
                            rec["last_login"] = datetime.now().strftime("%Y-%m-%d %H:%M")
                            rec["epoch"] += 1
                            st.session_state.session = {"scope": "tenant", "tenant_id": tid, "username": rec["username"], "role": rec["role"], "epoch": rec["epoch"], "perms": rec["perms"]}
                            st.rerun()
                        else:
                            rec["fails"] += 1
                            if rec["fails"] >= 5: rec["locked"] = True
                            st.error("كلمة المرور غير صحيحة.")
            if st.button("نسيت كلمة المرور؟"):
                st.info("يمكن لمدير المنشأة إعادة تعيين كلمات مرور المحاسبين من الإعدادات.")

        with col_d:
            st.markdown('<div class="erp-card"><h4>TRY DEMO VERSION</h4><p>بيئة معزولة ببيانات وهمية لاستكشاف المحاسبة والسندات والأهلية دون المساس بقاعدة الإنتاج.</p></div>', unsafe_allow_html=True)
            if st.button("▶️ TRY DEMO VERSION", type="primary", use_container_width=True):
                tenants["DEMO-01"] = make_org("DEMO-01", "نسخة تجريبية (بيانات وهمية)", is_demo=True)
                rebuild_ledger(tenants["DEMO-01"])
                st.session_state.session = {"scope": "tenant", "tenant_id": "DEMO-01", "username": "demo", "role": "Admin", "epoch": 1, "perms": [k for k, _, _ in NAV]}
                st.rerun()

    with t_sales:
        cols = st.columns(4)
        for i, (pname, pcfg) in enumerate(PLANS.items()):
            cols[i].markdown(f'<div class="erp-card"><h4>{pname}</h4><h3>{pcfg["price_m"]:,.0f} {DEFAULT_CURRENCY}/شهر</h3><small>{pcfg["desc_ar"] if lang=="ar" else pcfg["desc_en"]}</small></div>', unsafe_allow_html=True)
        with st.form("buy_form"):
            c1, c2, c3, c4 = st.columns(4)
            org_n = c1.text_input("اسم المنشأة")
            pl = c2.selectbox("الباقة", list(PLANS.keys()), index=1)
            bill = c3.selectbox("المدة", ["monthly", "quarterly", "annual"])
            pay_m = c4.selectbox("بوابة الدفع", ["Mada", "Visa", "Mastercard", "Apple Pay", "Bank Transfer"])
            mode = st.radio("النوع", ["شراء اشتراك بفاتورة ضريبية (15% VAT)", "تجربة مجانية 14 يوماً"], horizontal=True)
            if st.form_submit_button("إتمام التسجيل / الشراء") and org_n.strip():
                tid = f"SADAD-{len(tenants)+100}"
                is_trial = mode.startswith("تجربة")
                tenants[tid] = make_org(tid, org_n.strip(), plan=pl, status="trial" if is_trial else "active", days=14 if is_trial else 365)
                rebuild_ledger(tenants[tid])
                if not is_trial:
                    mult = {"monthly": 1, "quarterly": 3, "annual": 10}[bill]
                    sub_a = PLANS[pl]["price_m"] * mult
                    vat = round(sub_a * VAT_RATE, 2)
                    plat["invoices"].append({"inv": f"INV-{date.today().year}-{len(plat['invoices'])+1:04d}", "tenant_id": tid, "plan": pl, "billing": bill, "method": pay_m, "subtotal": sub_a, "vat": vat, "total": round(sub_a + vat, 2), "date": date.today().isoformat(), "status": "Paid"})
                st.success(f"تم إنشاء المنشأة {tid} بنجاح.")
    st.stop()

# ==============================================================================
# لوحة مالك المنصة (SUPER ADMIN)
# ==============================================================================
sess = st.session_state.session
with st.sidebar:
    st.caption(f"المستخدم: **{sess['username']}** ({sess['role']})")
    if st.button("🚪 تسجيل الخروج", use_container_width=True):
        st.session_state.session = None
        st.rerun()

if sess["scope"] == "owner":
    real_t = [t for k, t in tenants.items() if not t["is_demo"]]
    active_t = [t for t in real_t if t["sub"]["status"] == "active"]
    trial_t = [t for t in real_t if t["sub"]["status"] == "trial"]
    mrr = sum(PLANS[t["sub"]["plan"]]["price_m"] for t in active_t)
    k1, k2, k3, k4 = st.columns(4)
    k1.metric("المنشآت المسجلة", len(real_t))
    k2.metric("الاشتراكات النشطة", len(active_t))
    k3.metric("الحسابات التجريبية", len(trial_t))
    k4.metric("MRR / ARR", f"{mrr:,.0f} / {mrr*12:,.0f} {DEFAULT_CURRENCY}")
    st.dataframe(pd.DataFrame([{"Tenant": k, "المنشأة": v["org"]["name"], "الباقة": v["sub"]["plan"], "الحالة": v["sub"]["status"], "الانتهاء": v["sub"]["expiry"], "المفتاح": v["sub"]["key"]} for k, v in tenants.items() if not v["is_demo"]]), use_container_width=True)
    st.subheader("فواتير الاشتراكات (VAT 15%)")
    st.dataframe(pd.DataFrame(plat["invoices"]), use_container_width=True)
    st.stop()

# ==============================================================================
# بيئة المنشأة / مكتب ضمان السداد
# ==============================================================================
t_obj = tenants[sess["tenant_id"]]
u_rec = next((x for x in t_obj["users"] if x["username"] == sess["username"]), None)
if u_rec and u_rec.get("must_change"):
    st.warning("إلزامي: يرجى تغيير كلمة المرور المؤقتة قبل المتابعة.")
    with st.form("force_pw"):
        cur = st.text_input("الحالية", type="password")
        nw = st.text_input("الجديدة", type="password")
        cf = st.text_input("تأكيد الجديدة", type="password")
        if st.form_submit_button("تحديث"):
            ok, msg = strong_pw(nw)
            if verify_pw(cur, u_rec["pw_hash"]) and nw == cf and ok:
                u_rec["pw_hash"] = hash_pw(nw)
                u_rec["must_change"] = False
                u_rec["epoch"] += 1
                st.session_state.session = None
                st.rerun()
            else:
                st.error(msg if not ok else "تحقق من كلمة المرور.")
    st.stop()

allowed_keys = [k for k, _, _ in NAV if "ALL" in sess["perms"] or k in sess["perms"]]
labels = {k: (ar if lang == "ar" else en) for k, ar, en in NAV}

with st.sidebar:
    st.markdown(f"### 🏛️ {t_obj['org']['name']}")
    if t_obj["is_demo"]:
        st.warning("DEMO VERSION")
    st.session_state.theme = st.selectbox("المظهر", ["light", "dark"], index=0 if st.session_state.theme == "light" else 1)
    st.session_state.nav = st.radio("القائمة", allowed_keys, index=allowed_keys.index(st.session_state.nav) if st.session_state.nav in allowed_keys else 0, format_func=lambda k: labels[k])

nav = st.session_state.nav
chart = t_obj["chart"]
rev = sum(float(v["bal"]) for k, v in chart.items() if k.startswith("4"))
exp = sum(float(v["bal"]) for k, v in chart.items() if k.startswith("5"))
cash_b = float(chart["1101"]["bal"])
bank_b = float(chart["1102"]["bal"])
pos_b = float(chart["1103"]["bal"])
debt_tot = sum(float(c["debt"]) for c in t_obj["customers"])
paid_tot = sum(float(c["paid"]) for c in t_obj["customers"])
rem_tot = sum(float(c["remaining"]) for c in t_obj["customers"])
elig_cnt = sum(1 for c in t_obj["customers"] if c["eligible"] == "مؤهل")
inelig_cnt = len(t_obj["customers"]) - elig_cnt
net_p = rev - exp

st.markdown(f'<div class="erp-top"><h3 style="margin:0;">{html.escape(labels[nav])}</h3><small>{html.escape(t_obj["org"]["name"])} | {sess["tenant_id"]}</small></div>', unsafe_allow_html=True)

if nav == "dashboard":
    r1 = st.columns(5)
    r1[0].metric("العملاء", len(t_obj["customers"]))
    r1[1].metric("طلبات التمويل", len(t_obj["applications"]))
    r1[2].metric("مؤهلون", elig_cnt)
    r1[3].metric("غير مؤهلين", inelig_cnt)
    r1[4].metric("إجمالي الديون", f"{debt_tot:,.0f}")
    r2 = st.columns(5)
    r2[0].metric("المحصّل", f"{paid_tot:,.0f}")
    r2[1].metric("المتبقي", f"{rem_tot:,.0f}")
    r2[2].metric("الإيرادات", f"{rev:,.0f}")
    r2[3].metric("المصروفات", f"{exp:,.0f}")
    r2[4].metric("صافي الربح", f"{net_p:,.0f}")
    r3 = st.columns(4)
    r3[0].metric("الصندوق", f"{cash_b:,.0f}")
    r3[1].metric("البنك", f"{bank_b:,.0f}")
    r3[2].metric("الشبكة", f"{pos_b:,.0f}")
    r3[3].metric("حصة 40%", f"{net_p*0.4:,.0f}")
    st.dataframe(pd.DataFrame(t_obj["journal"]), use_container_width=True)

elif nav == "customers":
    with st.form("add_cl", clear_on_submit=True):
        c1, c2, c3, c4 = st.columns(4)
        cn = c1.text_input("اسم العميل")
        cp = c2.text_input("الجوال")
        cs = c3.selectbox("القطاع", ["حكومي", "خاص"])
        csal = c4.number_input("الراتب", min_value=0.0, step=500.0)
        c5, c6, c7 = st.columns(3)
        cinst = c5.number_input("الأقساط", min_value=0.0, step=200.0)
        cdebt = c6.number_input("إجمالي الدين", min_value=0.0, step=1000.0)
        csimah = c7.selectbox("سمة", ["منتظم", "متأخر بسيط", "متعثر"])
        if st.form_submit_button("إضافة عميل") and cn.strip():
            t_obj["customers"].append({"code": f"CL-{len(t_obj['customers'])+1:03d}", "name": cn.strip(), "phone": cp.strip(), "sector": cs, "salary": csal, "installments": cinst, "obligations": 0.0, "simah": csimah, "debt": cdebt, "paid": 0.0, "remaining": cdebt, "eligible": "مؤهل" if csimah != "متعثر" else "غير مؤهل"})
            st.rerun()
    st.dataframe(pd.DataFrame(t_obj["customers"]), use_container_width=True)

elif nav in ("banks", "fins"):
    pool = t_obj["banks"] if nav == "banks" else t_obj["fins"]
    q = st.text_input("بحث")
    st.dataframe(pd.DataFrame([{"الجهة": k, **v} for k, v in pool.items() if q.strip().lower() in k.lower()]), use_container_width=True)
    with st.form("pool_form"):
        n = st.text_input("اسم الجهة")
        prod = st.text_input("المنتج", value="التمويل الشخصي")
        apr = st.number_input("APR %", min_value=0.0, value=4.5 if nav == "banks" else 8.0)
        msal = st.number_input("الحد الأدنى للراتب", min_value=0.0, value=4500.0)
        if st.form_submit_button("حفظ الجهة") and n.strip():
            pool[n.strip()] = {"active": True, "product": prod.strip(), "gov_dbr": 0.45, "priv_dbr": 0.3333, "min_sal": msal, "apr": apr, "max_m": 60, "fee_pct": 1.0, "fee_cap": 5000.0, "max_amt": 1500000.0}
            st.rerun()

elif nav == "eligibility":
    with st.form("elig_f"):
        c1, c2, c3, c4 = st.columns(4)
        cn = c1.text_input("العميل", value="سالم فهد الدوسري")
        sal = c2.number_input("الراتب", min_value=0.0, value=16500.0, step=500.0)
        inst = c3.number_input("الأقساط", min_value=0.0, value=2100.0, step=200.0)
        obl = c4.number_input("التزامات أخرى", min_value=0.0, value=500.0, step=200.0)
        c5, c6, c7, c8 = st.columns(4)
        sec = c5.selectbox("القطاع", ["حكومي", "خاص"])
        simah = c6.selectbox("سمة", ["منتظم", "متأخر بسيط", "متعثر"])
        amt = c7.number_input("المبلغ المطلوب", min_value=0.0, value=180000.0, step=5000.0)
        m = c8.slider("الأشهر", 12, 60, 48, 6)
        all_p = [("بنك", k, v) for k, v in t_obj["banks"].items() if v["active"]] + [("شركة تمويل", k, v) for k, v in t_obj["fins"].items() if v["active"]]
        pick = st.selectbox("الجهة الأساسية", [f"{t}: {k}" for t, k, _ in all_p])
        if st.form_submit_button("احتساب ومقارنة"):
            t_p, k_p, c_p = next((t, k, v) for t, k, v in all_p if f"{t}: {k}" == pick)
            main_r = calc_financing(cn, sal, inst, obl, simah, sec, amt, m, t_p, k_p, c_p)
            st.dataframe(pd.DataFrame([main_r]).T.rename(columns={0: "القيمة"}), use_container_width=True)
            comp_df = pd.DataFrame([calc_financing(cn, sal, inst, obl, simah, sec, amt, m, t, k, v) for t, k, v in all_p])
            st.dataframe(comp_df, use_container_width=True)
            st.download_button("تصدير المقارنة CSV", comp_df.to_csv(index=False).encode("utf-8-sig"), "comparison.csv", "text/csv")

elif nav in ("receipts", "payments"):
    kind = "receipt" if nav == "receipts" else "payment"
    editing = next((v for v in t_obj["vouchers"] if v["no"] == st.session_state.edit_v and v["status"] == "Draft"), None)
    acc_opts = {f"{k} - {v['name']}": (k, v["name"]) for k, v in chart.items() if k.startswith("11")}
    off_opts = {f"{k} - {v['name']}": k for k, v in chart.items() if not k.startswith("11")}
    with st.form("v_form"):
        c1, c2, c3, c4 = st.columns(4)
        no = editing["no"] if editing else f"{'RV' if kind=='receipt' else 'PV'}-{len(t_obj['vouchers'])+1:04d}"
        c1.text_input("رقم السند", value=no, disabled=True)
        dt = c2.date_input("التاريخ", value=date.fromisoformat(editing["date"]) if editing else date.today())
        party = c3.text_input("الطرف", value=editing["party"] if editing else "")
        amt = c4.number_input("المبلغ", min_value=0.0, value=float(editing["amount"]) if editing else 0.0, step=100.0)
        c5, c6, c7 = st.columns(3)
        method = c5.selectbox("الطريقة", ["نقداً", "تحويل بنكي", "شبكة / POS", "شيك"])
        al = c6.selectbox("الحساب", list(acc_opts.keys()))
        ol = c7.selectbox("الحساب المقابل", list(off_opts.keys()))
        desc = st.text_input("البيان", value=editing["desc"] if editing else "")
        b1, b2 = st.columns(2)
        s_draft = b1.form_submit_button("حفظ مسودة")
        s_post = b2.form_submit_button("حفظ وترحيل")
        if (s_draft or s_post) and amt > 0 and party.strip():
            ac, an = acc_opts[al]
            rec = {"no": no, "kind": kind, "date": dt.isoformat(), "party": party.strip(), "amount": amt, "method": method, "acc": ac, "acc_name": an, "offset": off_opts[ol], "desc": desc.strip(), "status": "Posted" if s_post else "Draft", "by": sess["username"], "rev_of": ""}
            if editing:
                idx = next(i for i, x in enumerate(t_obj["vouchers"]) if x["no"] == editing["no"])
                t_obj["vouchers"][idx] = rec
                st.session_state.edit_v = None
            else:
                t_obj["vouchers"].append(rec)
            rebuild_ledger(t_obj)
            st.rerun()

elif nav == "register":
    q = st.text_input("بحث في سجل السندات")
    for title, k_filter in [("سجل سندات القبض", "receipt"), ("سجل سندات الصرف", "payment")]:
        st.subheader(title)
        rows = [v for v in t_obj["vouchers"] if v["kind"] == k_filter and (not q.strip() or q.strip().lower() in json.dumps(v, ensure_ascii=False).lower())]
        if not rows:
            continue
        st.dataframe(pd.DataFrame([{"رقم": r["no"], "التاريخ": r["date"], "الطرف": r["party"], "المبلغ": r["amount"], "الطريقة": r["method"], "الحساب": r["acc_name"], "الحالة": r["status"], "المنشئ": r["by"]} for r in rows]), use_container_width=True)
        pick_no = st.selectbox(f"اختر سنداً ({k_filter})", [r["no"] for r in rows], key=f"pk_{k_filter}")
        r_obj = next(r for r in rows if r["no"] == pick_no)
        c1, c2, c3, c4 = st.columns(4)
        if c1.button("عرض / طباعة", key=f"vp_{k_filter}"): st.session_state.view_v = r_obj["no"]
        if c2.button("تعديل", key=f"ep_{k_filter}", disabled=r_obj["status"] != "Draft"): st.session_state.edit_v = r_obj["no"]; st.session_state.nav = "receipts" if k_filter == "receipt" else "payments"; st.rerun()
        if c3.button("ترحيل", key=f"pp_{k_filter}", disabled=r_obj["status"] != "Draft"): r_obj["status"] = "Posted"; rebuild_ledger(t_obj); st.rerun()
        if c4.button("إلغاء / عكس", key=f"cp_{k_filter}", disabled=r_obj["status"] in ("Cancelled", "Reversed")):
            if r_obj["status"] == "Draft":
                r_obj["status"] = "Cancelled"
            else:
                r_obj["status"] = "Reversed"
                t_obj["vouchers"].append({**r_obj, "no": f"{r_obj['no']}-REV", "kind": "payment" if r_obj["kind"] == "receipt" else "receipt", "status": "Posted", "desc": f"عكس {r_obj['no']}", "rev_of": r_obj["no"]})
            rebuild_ledger(t_obj)
            st.rerun()
    if st.session_state.view_v:
        vv = next((x for x in t_obj["vouchers"] if x["no"] == st.session_state.view_v), None)
        if vv:
            st.markdown(voucher_html(vv, t_obj["org"]), unsafe_allow_html=True)

elif nav in ("journals", "coa", "ledger", "cash", "bank", "pos", "reports"):
    if nav == "journals":
        st.dataframe(pd.DataFrame(t_obj["journal"]), use_container_width=True)
    else:
        df_c = pd.DataFrame([{"الكود": k, "الحساب": v["name"], "النوع": v["type"], "الرصيد": round(v["bal"], 2)} for k, v in sorted(chart.items())])
        st.dataframe(df_c, use_container_width=True)
        st.download_button("تصدير CSV", df_c.to_csv(index=False).encode("utf-8-sig"), f"{nav}.csv", "text/csv")

elif nav in ("partners", "profit"):
    p_df = pd.DataFrame([{"الشريك": p["name"], "النسبة %": p["share"], "رأس المال": p["capital"], "حصة الربح": round(net_p * p["share"] / 100.0, 2), "المسحوبات": p["withdrawn"]} for p in t_obj["partners"]])
    st.dataframe(p_df, use_container_width=True)

elif nav == "sales":
    st.dataframe(pd.DataFrame([{"الباقة": k, **v} for k, v in PLANS.items()]), use_container_width=True)

elif nav == "subs":
    st.json(t_obj["sub"])

elif nav == "settings":
    if u_rec:
        with st.form("chg_pw"):
            cur = st.text_input("الحالية", type="password")
            nw = st.text_input("الجديدة", type="password")
            cf = st.text_input("تأكيد الجديدة", type="password")
            if st.form_submit_button("تغيير كلمة المرور"):
                ok, msg = strong_pw(nw)
                if verify_pw(cur, u_rec["pw_hash"]) and nw == cf and ok:
                    u_rec["pw_hash"] = hash_pw(nw); u_rec["must_change"] = False; u_rec["epoch"] += 1; st.session_state.session = None; st.rerun()
                else:
                    st.error(msg if not ok else "تحقق من البيانات.")
    st.download_button("نسخ احتياطي JSON", json.dumps(t_obj, ensure_ascii=False, indent=2).encode("utf-8"), f"{sess['tenant_id']}.json", "application/json")
