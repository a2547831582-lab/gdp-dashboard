import base64
import hashlib
import html
import io
import json
import urllib.parse
from datetime import date, datetime, timedelta

import pandas as pd
import streamlit as st

# ==============================================================================
# 1. إعدادات الصفحة والهوية البصرية (مستوحاة من برامج المحاسبة الكلاسيكية)
# ==============================================================================
st.set_page_config(
    page_title="سداد | نظام المحاسبة وتسوية المديونيات",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded",
)

APP_VERSION = "3.4-UNIFIED"
DEFAULT_CURRENCY = "ر.س"

CUSTOM_CSS = """
<style>
    @import url('https://fonts.googleapis.com/css2?family=Cairo:wght@400;600;700;800&display=swap');

    html, body, [class*="css"] {
        font-family: 'Cairo', sans-serif;
        direction: rtl;
        text-align: right;
    }
    .stApp {
        background-color: #f4f6f9;
    }
    .brand-banner {
        background: linear-gradient(135deg, #0f2942 0%, #1b4965 100%);
        color: #ffffff;
        padding: 18px 24px;
        border-radius: 12px;
        border-right: 6px solid #d4af37;
        margin-bottom: 16px;
        box-shadow: 0 4px 14px rgba(15, 41, 66, 0.12);
    }
    .kpi-card {
        background: #ffffff;
        border: 1px solid #dce3ec;
        border-top: 4px solid #1b4965;
        border-radius: 10px;
        padding: 14px 16px;
        margin-bottom: 10px;
    }
    .kpi-title {
        font-size: 13px;
        color: #52606d;
        font-weight: 600;
    }
    .kpi-value {
        font-size: 22px;
        color: #0f2942;
        font-weight: 800;
        margin-top: 4px;
    }
    .kpi-sub {
        font-size: 12px;
        color: #7b8794;
        margin-top: 2px;
    }
    .print-box {
        background: #ffffff;
        color: #111827;
        border: 1px solid #cbd5e1;
        padding: 20px;
        border-radius: 8px;
    }
    @media print {
        [data-testid="stSidebar"], .stButton, .stDownloadButton, header, footer {
            display: none !important;
        }
        .stApp {
            background: #ffffff !important;
        }
    }
</style>
"""
st.markdown(CUSTOM_CSS, unsafe_allow_html=True)

# ==============================================================================
# 2. دليل البنوك والجهات التمويلية السعودية (حدود DBR والرسوم)
# ==============================================================================
SAUDI_FINANCE_ENTITIES = {
    "مصرف الراجحي": {
        "category": "بنك تجاري",
        "max_dbr_gov": 0.45,
        "max_dbr_private": 0.3333,
        "min_salary": 4000.0,
        "apr": 4.25,
        "max_months": 60,
        "admin_fee_pct": 1.0,
        "admin_fee_cap": 5000.0,
    },
    "البنك الأهلي السعودي (SNB)": {
        "category": "بنك تجاري",
        "max_dbr_gov": 0.45,
        "max_dbr_private": 0.3333,
        "min_salary": 5000.0,
        "apr": 4.45,
        "max_months": 60,
        "admin_fee_pct": 1.0,
        "admin_fee_cap": 5000.0,
    },
    "بنك الرياض": {
        "category": "بنك تجاري",
        "max_dbr_gov": 0.45,
        "max_dbr_private": 0.3333,
        "min_salary": 5000.0,
        "apr": 4.65,
        "max_months": 60,
        "admin_fee_pct": 1.0,
        "admin_fee_cap": 5000.0,
    },
    "بنك البلاد": {
        "category": "بنك تجاري",
        "max_dbr_gov": 0.45,
        "max_dbr_private": 0.3333,
        "min_salary": 4500.0,
        "apr": 4.35,
        "max_months": 60,
        "admin_fee_pct": 1.0,
        "admin_fee_cap": 5000.0,
    },
    "مصرف الإنماء": {
        "category": "بنك تجاري",
        "max_dbr_gov": 0.45,
        "max_dbr_private": 0.3333,
        "min_salary": 4500.0,
        "apr": 4.40,
        "max_months": 60,
        "admin_fee_pct": 1.0,
        "admin_fee_cap": 5000.0,
    },
    "البنك السعودي الفرنسي": {
        "category": "بنك تجاري",
        "max_dbr_gov": 0.45,
        "max_dbr_private": 0.3333,
        "min_salary": 6000.0,
        "apr": 4.75,
        "max_months": 60,
        "admin_fee_pct": 1.0,
        "admin_fee_cap": 5000.0,
    },
    "سلفة للتمويل": {
        "category": "شركة تمويل",
        "max_dbr_gov": 0.45,
        "max_dbr_private": 0.3333,
        "min_salary": 4000.0,
        "apr": 8.90,
        "max_months": 36,
        "admin_fee_pct": 1.0,
        "admin_fee_cap": 5000.0,
    },
    "تمويل الأولى": {
        "category": "شركة تمويل",
        "max_dbr_gov": 0.45,
        "max_dbr_private": 0.3333,
        "min_salary": 5000.0,
        "apr": 7.95,
        "max_months": 48,
        "admin_fee_pct": 1.0,
        "admin_fee_cap": 5000.0,
    },
}

DEFAULT_CHART = {
    "1101": {"name": "الصندوق الرئيسي", "type": "أصول", "balance_type": "مدين", "opening_balance": 50000.0, "balance": 50000.0},
    "1102": {"name": "البنك / شبكة مدى", "type": "أصول", "balance_type": "مدين", "opening_balance": 120000.0, "balance": 120000.0},
    "1201": {"name": "ذمم العملاء (المديونيات)", "type": "أصول", "balance_type": "مدين", "opening_balance": 0.0, "balance": 0.0},
    "2101": {"name": "دائنون / جهات تمويلية", "type": "خصوم", "balance_type": "دائن", "opening_balance": 0.0, "balance": 0.0},
    "3100": {"name": "رأس المال التأسيسي", "type": "حقوق ملكية", "balance_type": "دائن", "opening_balance": 170000.0, "balance": 170000.0},
    "4101": {"name": "إيرادات أتعاب التسوية", "type": "إيرادات", "balance_type": "دائن", "opening_balance": 0.0, "balance": 0.0},
    "4102": {"name": "إيرادات عمولات التحصيل", "type": "إيرادات", "balance_type": "دائن", "opening_balance": 0.0, "balance": 0.0},
    "5101": {"name": "مصروفات رواتب وأجور", "type": "مصروفات", "balance_type": "مدين", "opening_balance": 0.0, "balance": 0.0},
    "5102": {"name": "مصروفات إيجار ومرافق", "type": "مصروفات", "balance_type": "مدين", "opening_balance": 0.0, "balance": 0.0},
    "5103": {"name": "مصروفات تشغيلية وشركاء", "type": "مصروفات", "balance_type": "مدين", "opening_balance": 0.0, "balance": 0.0},
}


# ==============================================================================
# 3. دوال التهيئة والمحاسبة والترخيص
# ==============================================================================
def make_tenant_template(
    tenant_id: str,
    company_name: str,
    plan: str = "trial",
    days_valid: int = 30,
    accountant_user: str = "acc1",
    accountant_pass: str = "1234",
) -> dict:
    expiry = (date.today() + timedelta(days=days_valid)).isoformat()
    chart = {k: dict(v) for k, v in DEFAULT_CHART.items()}
    return {
        "tenant_id": tenant_id,
        "license": {
            "plan": plan,  # trial | full
            "active": True,
            "expiry_date": expiry,
        },
        "company": {
            "name": company_name,
            "cr_number": "1010998877",
            "address": "الرياض - طريق الملك فهد",
            "phone": "0500000000",
            "email": "info@sadad-sa.com",
            "logo_b64": "",
            "accountant_user": accountant_user,
            "accountant_pass": accountant_pass,
        },
        "chart": chart,
        "clients": [
            {
                "id": "CL-1001",
                "name": "عبدالله محمد القحطاني",
                "phone": "0551112233",
                "sector": "حكومي",
                "salary": 14500.0,
                "existing_installment": 2800.0,
                "total_debt": 95000.0,
                "paid": 20000.0,
                "remaining": 75000.0,
                "status": "قيد التسوية",
            }
        ],
        "partners": [
            {
                "name": "الشريك الأول",
                "phone": "0501111111",
                "acc_code": "3101001",
                "share_pct": 50.0,
                "capital": 100000.0,
                "withdrawn": 0.0,
                "token": "P-DEMO1001",
            },
            {
                "name": "الشريك الثاني",
                "phone": "0502222222",
                "acc_code": "3101002",
                "share_pct": 50.0,
                "capital": 70000.0,
                "withdrawn": 0.0,
                "token": "P-DEMO1002",
            },
        ],
        "vouchers": [],
        "journal": [],
    }


def init_store() -> dict:
    if "store" not in st.session_state:
        demo_tenant = make_tenant_template(
            tenant_id="OFFICE-01",
            company_name="مكتب ضمان السداد للتسويات المالية",
            plan="full",
            days_valid=365,
        )
        demo_tenant["chart"]["3101001"] = {
            "name": "رأس مال الشريك (الشريك الأول)",
            "type": "حقوق ملكية",
            "balance_type": "دائن",
            "opening_balance": 100000.0,
            "balance": 100000.0,
        }
        demo_tenant["chart"]["3101002"] = {
            "name": "رأس مال الشريك (الشريك الثاني)",
            "type": "حقوق ملكية",
            "balance_type": "دائن",
            "opening_balance": 70000.0,
            "balance": 70000.0,
        }
        st.session_state.store = {
            "master_admin_pass": "admin123",
            "tenants": {
                "OFFICE-01": demo_tenant,
            },
        }
    return st.session_state.store


def rebuild_tenant_accounting(t_data: dict) -> None:
    chart = t_data.setdefault("chart", {k: dict(v) for k, v in DEFAULT_CHART.items()})
    for code, acc in chart.items():
        acc["balance"] = float(acc.get("opening_balance", 0.0))

    journal = []
    for idx, v in enumerate(t_data.get("vouchers", []), start=1):
        amt = float(v.get("amount", 0.0))
        dr = str(v.get("debit_acc", "")).strip()
        cr = str(v.get("credit_acc", "")).strip()
        v_no = v.get("voucher_no") or f"JV-{idx:04d}"
        v_date = v.get("date", date.today().isoformat())
        desc = v.get("desc", "")

        if dr in chart:
            acc = chart[dr]
            acc["balance"] = acc["balance"] + amt if acc.get("balance_type") == "مدين" else acc["balance"] - amt
        if cr in chart:
            acc = chart[cr]
            acc["balance"] = acc["balance"] + amt if acc.get("balance_type") == "دائن" else acc["balance"] - amt

        journal.append(
            {
                "قيد": v_no,
                "التاريخ": v_date,
                "النوع": v.get("type", "قيد"),
                "مدين": dr,
                "دائن": cr,
                "المبلغ": round(amt, 2),
                "البيان": desc,
            }
        )
    t_data["journal"] = journal


def is_license_valid(t_data: dict) -> tuple[bool, str]:
    lic = t_data.get("license", {})
    if not lic.get("active", True):
        return False, "الترخيص موقوف من الإدارة."
    exp_str = lic.get("expiry_date")
    if exp_str:
        try:
            exp_date = date.fromisoformat(exp_str)
            if date.today() > exp_date:
                return False, f"انتهت صلاحية الترخيص بتاريخ {exp_str}."
        except ValueError:
            pass
    plan_label = "نسخة كاملة" if lic.get("plan") == "full" else "نسخة تجريبية"
    return True, f"{plan_label} — سارية حتى {exp_str or 'غير محدد'}"


def build_partner_portal_link(t_data: dict, tenant_id: str, token: str) -> str:
    base_url = st.secrets.get("APP_BASE_URL", "https://gdp-dashboard.streamlit.app")
    query = urllib.parse.urlencode({"tenant": tenant_id, "role": "partner", "token": token})
    return f"{base_url}/?{query}"


def generate_barcode_svg(value: str) -> str:
    digest = hashlib.sha256(value.encode("utf-8")).hexdigest()
    bars = []
    x = 8
    for ch in digest[:32]:
        w = 2 if int(ch, 16) % 2 == 0 else 4
        bars.append(f'<rect x="{x}" y="6" width="{w}" height="44" fill="#0f2942"/>')
        x += w + 2
    safe_txt = html.escape(value)
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{x + 12}" height="72" style="background:#fff;border:1px solid #cbd5e1;border-radius:6px;">'
        f'{"".join(bars)}'
        f'<text x="{(x + 12) // 2}" y="66" font-size="11" text-anchor="middle" fill="#1e293b" font-family="monospace">{safe_txt}</text>'
        f"</svg>"
    )


def calc_financing_eligibility(
    entity_name: str,
    sector: str,
    salary: float,
    other_income: float,
    existing_installment: float,
    desired_months: int,
) -> dict:
    cfg = SAUDI_FINANCE_ENTITIES[entity_name]
    tot_inc = max(0.0, float(salary) + float(other_income))
    dbr_cap = cfg["max_dbr_gov"] if sector == "حكومي" else cfg["max_dbr_private"]
    max_installment = tot_inc * dbr_cap
    avail = max(0.0, max_installment - float(existing_installment))

    months = max(1, min(int(desired_months), int(cfg["max_months"])))
    annual_rate = float(cfg["apr"]) / 100.0
    monthly_rate = annual_rate / 12.0

    if monthly_rate > 0:
        factor = (1.0 - (1.0 + monthly_rate) ** (-months)) / monthly_rate
    else:
        factor = float(months)

    principal = avail * factor
    admin_fee = min(principal * (cfg["admin_fee_pct"] / 100.0), cfg["admin_fee_cap"])
    total_repayment = avail * months
    meets_salary = tot_inc >= float(cfg.get("min_salary", 0.0))

    if avail > 0 and meets_salary:
        status = "مؤهل مبدئياً"
    elif avail > 0:
        status = "غير مكتمل (الحد الأدنى للراتب)"
    else:
        status = "غير مؤهل حالياً"

    return {
        "الجهة": entity_name,
        "الفئة": cfg["category"],
        "الأهلية": status,
        "النسبة السنوية %": round(cfg["apr"], 2),
        "الحد الأقصى للقسط": round(max_installment, 2),
        "القسط الشهري المتاح": round(avail, 2),
        "صافي النازل للعميل": round(max(0.0, principal - admin_fee), 2),
        "إجمالي الربح": round(max(0.0, total_repayment - principal), 2),
        "إجمالي السداد": round(total_repayment, 2),
    }


def build_admin_reports(t_data: dict, cur: str) -> dict[str, pd.DataFrame]:
    clients = t_data.get("clients", [])
    vouchers = t_data.get("vouchers", [])
    partners = t_data.get("partners", [])
    journal = t_data.get("journal", [])

    debts_df = (
        pd.DataFrame(
            [
                {
                    "العميل": c.get("name", ""),
                    "إجمالي الدين": float(c.get("total_debt", 0.0)),
                    "المسدد": float(c.get("paid", 0.0)),
                    "المتبقي": float(c.get("remaining", 0.0)),
                    "العملة": cur,
                }
                for c in clients
            ]
        )
        if clients
        else pd.DataFrame(columns=["العميل", "إجمالي الدين", "المسدد", "المتبقي", "العملة"])
    )

    chart = t_data.get("chart", {})
    rev = sum(float(v.get("balance", 0.0)) for k, v in chart.items() if str(k).startswith("4"))
    exp = sum(float(v.get("balance", 0.0)) for k, v in chart.items() if str(k).startswith("5"))
    net_profit = rev - exp

    shares_df = (
        pd.DataFrame(
            [
                {
                    "الشريك": p.get("name", ""),
                    "النسبة %": float(p.get("share_pct", 0.0)),
                    "رأس المال": float(p.get("capital", 0.0)),
                    "حصة الربح": round(net_profit * float(p.get("share_pct", 0.0)) / 100.0, 2),
                    "المسحوبات": float(p.get("withdrawn", 0.0)),
                }
                for p in partners
            ]
        )
        if partners
        else pd.DataFrame(columns=["الشريك", "النسبة %", "رأس المال", "حصة الربح", "المسحوبات"])
    )

    vouchers_df = (
        pd.DataFrame(vouchers)
        if vouchers
        else pd.DataFrame(columns=["voucher_no", "date", "type", "debit_acc", "credit_acc", "amount", "desc"])
    )
    journal_df = (
        pd.DataFrame(journal)
        if journal
        else pd.DataFrame(columns=["قيد", "التاريخ", "النوع", "مدين", "دائن", "المبلغ", "البيان"])
    )

    return {
        "debts": debts_df,
        "shares": shares_df,
        "vouchers": vouchers_df,
        "journal": journal_df,
    }


def render_printable_report(title: str, company: dict, df: pd.DataFrame, cur: str) -> None:
    safe_title = html.escape(title)
    safe_company = html.escape(company.get("name", ""))
    safe_cr = html.escape(company.get("cr_number", ""))
    safe_phone = html.escape(company.get("phone", ""))
    table_html = df.to_html(index=False, border=1) if not df.empty else "<p>لا توجد بيانات للعرض.</p>"

    report_html = f"""
    <div class="print-box">
        <div style="display:flex;justify-content:space-between;border-bottom:2px solid #0f2942;padding-bottom:10px;margin-bottom:14px;">
            <div>
                <h3 style="margin:0;color:#0f2942;">{safe_company}</h3>
                <div style="font-size:12px;color:#475569;">سجل تجاري: {safe_cr} | هاتف: {safe_phone}</div>
            </div>
            <div style="text-align:left;">
                <strong>{safe_title}</strong><br/>
                <span style="font-size:12px;color:#475569;">التاريخ: {date.today().isoformat()} | العملة: {html.escape(cur)}</span>
            </div>
        </div>
        {table_html}
        <div style="display:flex;justify-content:space-between;margin-top:36px;font-size:13px;">
            <div>توقيع المحاسب: ______________________</div>
            <div>اعتماد المدير العام: ______________________</div>
        </div>
    </div>
    """
    st.markdown(report_html, unsafe_allow_html=True)
    st.download_button(
        label="⬇️ تحميل CSV",
        data=df.to_csv(index=False).encode("utf-8-sig"),
        file_name=f"{title}_{date.today().isoformat()}.csv",
        mime="text/csv",
    )
    st.download_button(
        label="⬇️ تحميل تقرير HTML للطباعة",
        data=report_html.encode("utf-8"),
        file_name=f"{title}_{date.today().isoformat()}.html",
        mime="text/html",
    )


# ==============================================================================
# 4. التحقق من رابط بوابة الشريك المباشر (?tenant=...&role=partner&token=...)
# ==============================================================================
store = init_store()
tenants = store["tenants"]
qp = st.query_params

qp_tenant = qp.get("tenant", "")
qp_role = qp.get("role", "")
qp_token = qp.get("token", "")

if qp_role == "partner" and qp_tenant in tenants and qp_token:
    t_data = tenants[qp_tenant]
    partner_match = next((p for p in t_data.get("partners", []) if p.get("token") == qp_token), None)
    if partner_match:
        company = t_data["company"]
        chart = t_data.get("chart", {})
        rev = sum(float(v.get("balance", 0.0)) for k, v in chart.items() if str(k).startswith("4"))
        exp = sum(float(v.get("balance", 0.0)) for k, v in chart.items() if str(k).startswith("5"))
        net_profit = rev - exp
        share_pct = float(partner_match.get("share_pct", 0.0))
        capital = float(partner_match.get("capital", 0.0))
        withdrawn = float(partner_match.get("withdrawn", 0.0))
        paid_exp = sum(
            float(v.get("amount", 0.0))
            for v in t_data.get("vouchers", [])
            if v.get("type") == "سند صرف" and v.get("partner_exp") == partner_match.get("name")
        )
        profit_share = net_profit * share_pct / 100.0
        net_due = profit_share + paid_exp - withdrawn

        st.markdown(
            f'<div class="brand-banner"><h2>بوابة الشريك — {html.escape(company["name"])}</h2>'
            f'<div>مرحباً {html.escape(partner_match["name"])} | عرض قراءة فقط</div></div>',
            unsafe_allow_html=True,
        )
        c1, c2, c3, c4 = st.columns(4)
        c1.metric("نسبة الشراكة", f"{share_pct:.2f}%")
        c2.metric("رأس المال", f"{capital:,.2f} {DEFAULT_CURRENCY}")
        c3.metric("حصة الربح المقدرة", f"{profit_share:,.2f} {DEFAULT_CURRENCY}")
        c4.metric("صافي المستحق", f"{net_due:,.2f} {DEFAULT_CURRENCY}")
        st.info("هذه البوابة مخصصة لمتابعة مستحقات الشريك فقط ولا تسمح بإجراء قيود أو تعديلات.")
        st.stop()


# ==============================================================================
# 5. الشريط الجانبي: المكتب، الصلاحيات، والدخول
# ==============================================================================
st.session_state.setdefault("auth_role", "Guest")
st.session_state.setdefault("active_tenant", "OFFICE-01")

with st.sidebar:
    st.markdown("### 🏢 إدارة المكتب والترخيص")
    tenant_ids = list(tenants.keys())
    selected_tenant = st.selectbox(
        "المكتب / الترخيص",
        options=tenant_ids,
        index=tenant_ids.index(st.session_state.active_tenant) if st.session_state.active_tenant in tenant_ids else 0,
    )
    st.session_state.active_tenant = selected_tenant
    t_data = tenants[selected_tenant]
    company = t_data["company"]

    if company.get("logo_b64"):
        st.image(base64.b64decode(company["logo_b64"]), width=140)

    lic_ok, lic_msg = is_license_valid(t_data)
    if lic_ok:
        st.success(lic_msg)
    else:
        st.error(lic_msg)

    st.markdown("---")
    st.markdown("### 🔐 تسجيل الدخول")
    role_choice = st.selectbox("الدور", ["Admin", "Accountant", "Collector", "Partner"])
    pass_input = st.text_input("كلمة المرور / الرمز", type="password")

    if st.button("دخول", use_container_width=True):
        if role_choice == "Admin" and pass_input == store["master_admin_pass"]:
            st.session_state.auth_role = "Admin"
            st.success("تم الدخول كمدير نظام.")
        elif role_choice == "Accountant" and pass_input == company.get("accountant_pass"):
            st.session_state.auth_role = "Accountant"
            st.success("تم الدخول كمحاسب.")
        elif role_choice == "Collector" and pass_input in ("1234", company.get("accountant_pass")):
            st.session_state.auth_role = "Collector"
            st.success("تم الدخول كمحصل.")
        elif role_choice == "Partner":
            matched = next((p for p in t_data.get("partners", []) if p.get("token") == pass_input.strip()), None)
            if matched:
                st.session_state.auth_role = "Partner"
                st.success(f"مرحباً {matched['name']}")
            else:
                st.error("رمز الشريك غير صحيح.")
        else:
            st.error("بيانات الدخول غير صحيحة.")

    if st.session_state.auth_role != "Guest":
        st.caption(f"الدور الحالي: **{st.session_state.auth_role}**")
        if st.button("خروج", use_container_width=True):
            st.session_state.auth_role = "Guest"
            st.rerun()

auth_role = st.session_state.auth_role
if auth_role == "Guest":
    auth_role = "Accountant" if lic_ok else "Partner"

# ==============================================================================
# 6. الترويسة الرئيسية ومؤشرات الأداء
# ==============================================================================
st.markdown(
    f'<div class="brand-banner">'
    f'<h2 style="margin:0;">سداد — {html.escape(company["name"])}</h2>'
    f'<div style="font-size:13px;opacity:0.9;">إصدار {APP_VERSION} | المكتب: {html.escape(selected_tenant)} | الصلاحية: {html.escape(auth_role)}</div>'
    f'</div>',
    unsafe_allow_html=True,
)

if not lic_ok and auth_role != "Admin":
    st.warning("الترخيص غير سارٍ لهذا المكتب. يمكن لمدير النظام تجديده أو تحويله من تبويب إدارة التراخيص.")

chart = t_data.get("chart", {})
cash_bal = float(chart.get("1101", {}).get("balance", 0.0)) + float(chart.get("1102", {}).get("balance", 0.0))
rev_total = sum(float(v.get("balance", 0.0)) for k, v in chart.items() if str(k).startswith("4"))
exp_total = sum(float(v.get("balance", 0.0)) for k, v in chart.items() if str(k).startswith("5"))
net_profit = rev_total - exp_total
debt_remaining = sum(float(c.get("remaining", 0.0)) for c in t_data.get("clients", []))

k1, k2, k3, k4 = st.columns(4)
k1.markdown(f'<div class="kpi-card"><div class="kpi-title">السيولة (الصندوق والبنك)</div><div class="kpi-value">{cash_bal:,.2f} {DEFAULT_CURRENCY}</div><div class="kpi-sub">1101 + 1102</div></div>', unsafe_allow_html=True)
k2.markdown(f'<div class="kpi-card"><div class="kpi-title">إجمالي الإيرادات</div><div class="kpi-value">{rev_total:,.2f} {DEFAULT_CURRENCY}</div><div class="kpi-sub">حسابات 4xxx</div></div>', unsafe_allow_html=True)
k3.markdown(f'<div class="kpi-card"><div class="kpi-title">صافي الربح / الخسارة</div><div class="kpi-value">{net_profit:,.2f} {DEFAULT_CURRENCY}</div><div class="kpi-sub">الإيرادات - المصروفات</div></div>', unsafe_allow_html=True)
k4.markdown(f'<div class="kpi-card"><div class="kpi-title">المتبقي من المديونيات</div><div class="kpi-value">{debt_remaining:,.2f} {DEFAULT_CURRENCY}</div><div class="kpi-sub">{len(t_data.get("clients", []))} عميل</div></div>', unsafe_allow_html=True)

# ==============================================================================
# 7. التبويبات المحاسبية والتشغيلية
# ==============================================================================
tabs = st.tabs(
    [
        "🧾 السندات واليومية",
        "⚖️ ميزان المراجعة",
        "👥 العملاء والمديونيات",
        "💰 الشركاء وروابط الدخول",
        "🏦 التمويل والأهلية (DBR)",
        "📊 التقارير والطباعة",
        "⚙️ إعدادات المنشأة والتراخيص",
    ]
)

# --- تبويب 1: السندات واليومية ---
with tabs[0]:
    st.subheader("إصدار سندات القبض والصرف والقيود اليومية")
    acc_codes = list(chart.keys())
    with st.form("voucher_form", clear_on_submit=True):
        c1, c2, c3 = st.columns(3)
        v_type = c1.selectbox("نوع السند", ["سند قبض", "سند صرف", "قيد يومية"])
        v_date = c2.date_input("التاريخ", value=date.today())
        v_amount = c3.number_input("المبلغ", min_value=0.0, step=100.0)

        c4, c5, c6 = st.columns(3)
        debit_acc = c4.selectbox("حساب مدين", acc_codes, index=acc_codes.index("1101") if "1101" in acc_codes else 0)
        credit_acc = c5.selectbox("حساب دائن", acc_codes, index=acc_codes.index("4101") if "4101" in acc_codes else 0)
        partner_names = [""] + [p["name"] for p in t_data.get("partners", [])]
        partner_exp = c6.selectbox("مصروف مدفوع عن شريك (اختياري)", partner_names)

        v_desc = st.text_input("البيان / الوصف")
        submitted = st.form_submit_button("ترحيل السند")

        if submitted:
            if auth_role not in ("Admin", "Accountant"):
                st.error("الترحيل متاح للمحاسب أو مدير النظام فقط.")
            elif v_amount <= 0:
                st.error("أدخل مبلغاً أكبر من صفر.")
            else:
                v_no = f"V-{len(t_data['vouchers']) + 1:04d}"
                t_data["vouchers"].append(
                    {
                        "voucher_no": v_no,
                        "date": v_date.isoformat(),
                        "type": v_type,
                        "debit_acc": debit_acc,
                        "credit_acc": credit_acc,
                        "amount": float(v_amount),
                        "partner_exp": partner_exp,
                        "desc": v_desc.strip(),
                    }
                )
                rebuild_tenant_accounting(t_data)
                st.success(f"تم ترحيل السند {v_no} وتحديث اليومية.")
                st.rerun()

    st.markdown("#### دفتر اليومية العامة")
    st.dataframe(pd.DataFrame(t_data.get("journal", [])), use_container_width=True)

# --- تبويب 2: ميزان المراجعة ---
with tabs[1]:
    st.subheader("ميزان المراجعة (شجرة الحسابات)")
    tb_rows = []
    tot_dr = 0.0
    tot_cr = 0.0
    for code, acc in sorted(chart.items()):
        bal = float(acc.get("balance", 0.0))
        dr = bal if acc.get("balance_type") == "مدين" and bal >= 0 else (-bal if acc.get("balance_type") == "دائن" and bal < 0 else 0.0)
        cr = bal if acc.get("balance_type") == "دائن" and bal >= 0 else (-bal if acc.get("balance_type") == "مدين" and bal < 0 else 0.0)
        tot_dr += dr
        tot_cr += cr
        tb_rows.append(
            {
                "رقم الحساب": code,
                "اسم الحساب": acc.get("name", ""),
                "التصنيف": acc.get("type", ""),
                "مدين": round(dr, 2),
                "دائن": round(cr, 2),
            }
        )
    st.dataframe(pd.DataFrame(tb_rows), use_container_width=True)
    m1, m2, m3 = st.columns(3)
    m1.metric("إجمالي المدين", f"{tot_dr:,.2f}")
    m2.metric("إجمالي الدائن", f"{tot_cr:,.2f}")
    m3.metric("الفرق", f"{tot_dr - tot_cr:,.2f}")

# --- تبويب 3: العملاء والمديونيات ---
with tabs[2]:
    st.subheader("إدارة العملاء والمديونيات")
    with st.form("client_form", clear_on_submit=True):
        c1, c2, c3 = st.columns(3)
        cl_name = c1.text_input("اسم العميل")
        cl_phone = c2.text_input("رقم الجوال")
        cl_sector = c3.selectbox("القطاع", ["حكومي", "خاص"])
        c4, c5, c6 = st.columns(3)
        cl_salary = c4.number_input("الراتب الشهري", min_value=0.0, step=500.0)
        cl_inst = c5.number_input("القسط الحالي", min_value=0.0, step=100.0)
        cl_debt = c6.number_input("إجمالي المديونية", min_value=0.0, step=1000.0)
        if st.form_submit_button("إضافة عميل"):
            if cl_name.strip():
                t_data["clients"].append(
                    {
                        "id": f"CL-{1001 + len(t_data['clients'])}",
                        "name": cl_name.strip(),
                        "phone": cl_phone.strip(),
                        "sector": cl_sector,
                        "salary": float(cl_salary),
                        "existing_installment": float(cl_inst),
                        "total_debt": float(cl_debt),
                        "paid": 0.0,
                        "remaining": float(cl_debt),
                        "status": "جديد",
                    }
                )
                st.success("تمت إضافة العميل.")
                st.rerun()
    st.dataframe(pd.DataFrame(t_data.get("clients", [])), use_container_width=True)

# --- تبويب 4: الشركاء وروابط الدخول ---
with tabs[3]:
    st.subheader("الشركاء، رؤوس الأموال، وروابط الدخول المباشرة")
    with st.form("partner_form", clear_on_submit=True):
        c1, c2, c3 = st.columns(3)
        p_name = c1.text_input("اسم الشريك")
        p_phone = c2.text_input("جوال الشريك (واتساب)")
        p_share = c3.number_input("نسبة الشراكة %", min_value=0.0, max_value=100.0, value=25.0)
        c4, c5 = st.columns(2)
        p_cap = c4.number_input("رأس المال", min_value=0.0, value=0.0)
        p_wd = c5.number_input("مسحوبات سابقة", min_value=0.0, value=0.0)

        if st.form_submit_button("➕ إضافة شريك"):
            if p_name.strip():
                p_code = f"3101{len(t_data['partners']) + 1:03d}"
                t_data["chart"][p_code] = {
                    "name": f"رأس مال الشريك ({p_name.strip()})",
                    "type": "حقوق ملكية",
                    "balance_type": "دائن",
                    "opening_balance": float(p_cap),
                    "balance": float(p_cap),
                }
                partner_seed = f"{selected_tenant}-{p_name.strip()}-{len(t_data['partners'])}".encode("utf-8")
                tok = f"P-{hashlib.sha256(partner_seed).hexdigest()[:8].upper()}"
                t_data["partners"].append(
                    {
                        "name": p_name.strip(),
                        "phone": p_phone.strip(),
                        "acc_code": p_code,
                        "share_pct": float(p_share),
                        "capital": float(p_cap),
                        "withdrawn": float(p_wd),
                        "token": tok,
                    }
                )
                rebuild_tenant_accounting(t_data)
                st.success("تمت إضافة الشريك.")
                st.rerun()

    if t_data.get("partners"):
        rev = sum(float(v.get("balance", 0.0)) for k, v in chart.items() if str(k).startswith("4"))
        exp = sum(float(v.get("balance", 0.0)) for k, v in chart.items() if str(k).startswith("5"))
        net_profit = rev - exp

        rows = []
        for p in t_data["partners"]:
            tok = p.get("token") or "P-GEN"
            link = build_partner_portal_link(t_data, selected_tenant, tok)
            paid_exp = sum(
                float(v.get("amount", 0.0))
                for v in t_data.get("vouchers", [])
                if v.get("type") == "سند صرف" and v.get("partner_exp") == p.get("name")
            )
            p_share_amt = net_profit * float(p.get("share_pct", 0.0)) / 100.0
            rows.append(
                {
                    "الشريك": p["name"],
                    "النسبة %": float(p.get("share_pct", 0.0)),
                    "رأس المال": float(p.get("capital", 0.0)),
                    "حصة الأرباح": round(p_share_amt, 2),
                    "مصروفات دفعها": round(paid_exp, 2),
                    "المسحوبات": round(float(p.get("withdrawn", 0.0)), 2),
                    "صافي المستحق": round(p_share_amt + paid_exp - float(p.get("withdrawn", 0.0)), 2),
                    "الرمز": tok,
                    "رابط الدخول": link,
                }
            )
        df_p = pd.DataFrame(rows)
        st.dataframe(df_p, use_container_width=True)

        pick = st.selectbox("إرسال رابط الدخول لشريك عبر واتساب:", [p["name"] for p in t_data["partners"]])
        picked_obj = next(p for p in t_data["partners"] if p["name"] == pick)
        portal_url = build_partner_portal_link(t_data, selected_tenant, picked_obj["token"])
        phone_clean = "".join(ch for ch in picked_obj.get("phone", "") if ch.isdigit())
        msg = urllib.parse.quote(f"مرحباً {picked_obj['name']}، رابط بوابة الشريك في {company['name']}:\n{portal_url}")
        wa_url = f"https://wa.me/{phone_clean}?text={msg}" if phone_clean else f"https://wa.me/?text={msg}"
        st.link_button("📲 إرسال عبر واتساب", wa_url)
        st.markdown(generate_barcode_svg(picked_obj["token"]), unsafe_allow_html=True)

# --- تبويب 5: التمويل والأهلية (DBR) ---
with tabs[4]:
    st.subheader("حاسبة الأهلية التمويلية ودليل الجهات السعودية")
    c1, c2, c3 = st.columns(3)
    sector = c1.selectbox("قطاع العمل", ["حكومي", "خاص"])
    salary = c2.number_input("الراتب الأساسي + البدلات", min_value=0.0, value=15000.0, step=500.0)
    other_inc = c3.number_input("دخل إضافي", min_value=0.0, value=0.0, step=500.0)
    c4, c5 = st.columns(2)
    curr_inst = c4.number_input("الالتزامات الشهرية الحالية", min_value=0.0, value=2500.0, step=250.0)
    months = c5.slider("مدة التمويل (أشهر)", min_value=12, max_value=60, value=48, step=6)

    results = [
        calc_financing_eligibility(name, sector, salary, other_inc, curr_inst, months)
        for name in SAUDI_FINANCE_ENTITIES
    ]
    st.dataframe(pd.DataFrame(results), use_container_width=True)

# --- تبويب 6: التقارير والطباعة ---
with tabs[5]:
    st.subheader("التقارير الإدارية والتصدير والطباعة")
    reports = build_admin_reports(t_data, DEFAULT_CURRENCY)
    rep_choice = st.selectbox(
        "اختر التقرير",
        ["المديونيات", "حصص الشركاء", "السندات", "اليومية العامة"],
    )
    rep_map = {
        "المديونيات": reports["debts"],
        "حصص الشركاء": reports["shares"],
        "السندات": reports["vouchers"],
        "اليومية العامة": reports["journal"],
    }
    render_printable_report(rep_choice, company, rep_map[rep_choice], DEFAULT_CURRENCY)

# --- تبويب 7: إعدادات المنشأة والتراخيص ---
with tabs[6]:
    st.subheader("إعدادات المنشأة وبيانات المحاسب")
    with st.form("company_settings_form"):
        c1, c2 = st.columns(2)
        comp_name = c1.text_input("اسم المنشأة", value=company.get("name", ""))
        comp_cr = c2.text_input("السجل التجاري", value=company.get("cr_number", ""))
        c3, c4 = st.columns(2)
        comp_phone = c3.text_input("الهاتف", value=company.get("phone", ""))
        comp_email = c4.text_input("البريد الإلكتروني", value=company.get("email", ""))
        comp_addr = st.text_input("العنوان", value=company.get("address", ""))
        c5, c6 = st.columns(2)
        acc_user = c5.text_input("اسم مستخدم المحاسب", value=company.get("accountant_user", "acc1"))
        acc_pass = c6.text_input("كلمة مرور المحاسب", value=company.get("accountant_pass", "1234"))
        logo_file = st.file_uploader("شعار المنشأة (PNG/JPG)", type=["png", "jpg", "jpeg"])

        if st.form_submit_button("حفظ إعدادات المنشأة"):
            company["name"] = comp_name.strip() or company["name"]
            company["cr_number"] = comp_cr.strip()
            company["phone"] = comp_phone.strip()
            company["email"] = comp_email.strip()
            company["address"] = comp_addr.strip()
            company["accountant_user"] = acc_user.strip()
            company["accountant_pass"] = acc_pass.strip()
            if logo_file is not None:
                company["logo_b64"] = base64.b64encode(logo_file.getvalue()).decode("utf-8")
            st.success("تم حفظ إعدادات المنشأة.")
            st.rerun()

    if auth_role == "Admin":
        st.markdown("---")
        st.subheader("إدارة التراخيص والمكاتب (مدير النظام)")
        with st.form("new_tenant_form"):
            t_id = st.text_input("رمز المكتب الجديد (مثال: OFFICE-02)")
            t_name = st.text_input("اسم المكتب")
            t_plan = st.selectbox("الباقة", ["trial", "full"])
            t_days = st.number_input("مدة الصلاحية (أيام)", min_value=1, value=30)
            if st.form_submit_button("إنشاء ترخيص مكتب"):
                tid = t_id.strip().upper()
                if tid and tid not in tenants:
                    tenants[tid] = make_tenant_template(tid, t_name.strip() or tid, plan=t_plan, days_valid=int(t_days))
                    st.session_state.active_tenant = tid
                    st.success(f"تم إنشاء المكتب {tid}.")
                    st.rerun()
                else:
                    st.error("الرمز فارغ أو مستخدم مسبقاً.")

        lic = t_data["license"]
        c1, c2, c3 = st.columns(3)
        lic["plan"] = c1.selectbox("نوع الترخيص الحالي", ["trial", "full"], index=0 if lic.get("plan") == "trial" else 1)
        lic["active"] = c2.checkbox("تفعيل الترخيص", value=bool(lic.get("active", True)))
        if c3.button("تمديد 30 يوماً"):
            base_d = date.fromisoformat(lic["expiry_date"]) if lic.get("expiry_date") else date.today()
            lic["expiry_date"] = (max(base_d, date.today()) + timedelta(days=30)).isoformat()
            st.rerun()

    st.markdown("---")
    st.download_button(
        label="💾 نسخ احتياطي للبيانات (JSON)",
        data=json.dumps(t_data, ensure_ascii=False, indent=2).encode("utf-8"),
        file_name=f"{selected_tenant}_backup_{date.today().isoformat()}.json",
        mime="application/json",
    )
