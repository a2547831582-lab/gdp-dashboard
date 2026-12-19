import base64
from datetime import date, datetime, timedelta
import hashlib
import io
import re
import urllib.parse

import pandas as pd
import streamlit as st

st.set_page_config(
    page_title="منصة سداد السحابية - نظام إدارة الديون والمحاسبة المتكامل",
    page_icon="💼",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown(
    """
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Cairo:wght@400;600;700;800&display=swap');
    html, body, [data-testid="stSidebar"], .stMarkdown, .stSelectbox, .stButton, div, span, label, input, textarea {
        font-family: 'Cairo', sans-serif !important;
        direction: RTL !important;
        text-align: right !important;
    }
    .stApp {
        background-color: #f8fafc;
        color: #0f172a;
    }
    .saas-header {
        background: linear-gradient(135deg, #0f172a 0%, #1e3a8a 60%, #0284c7 100%);
        color: #ffffff;
        padding: 26px 30px;
        border-radius: 16px;
        margin-bottom: 20px;
        text-align: center !important;
        box-shadow: 0 8px 20px rgba(15, 23, 42, 0.14);
        border-bottom: 4px solid #38bdf8;
    }
    .saas-header h1, .saas-header h2, .saas-header p {
        text-align: center !important;
        color: #ffffff !important;
    }
    .smak-bar {
        background-color: #ffffff;
        border: 1px solid #cbd5e1;
        border-right: 6px solid #0f172a;
        padding: 11px 16px;
        border-radius: 10px;
        margin-bottom: 14px;
        font-weight: 700;
        color: #0f172a;
        box-shadow: 0 2px 6px rgba(15, 23, 42, 0.04);
    }
    .metric-card {
        background-color: #ffffff;
        border: 1px solid #e2e8f0;
        border-radius: 14px;
        padding: 18px;
        box-shadow: 0 3px 10px rgba(15, 23, 42, 0.05);
        border-right: 6px solid #1e3a8a;
        margin-bottom: 12px;
    }
    .plan-card {
        background-color: #ffffff;
        border: 1px solid #cbd5e1;
        border-radius: 14px;
        padding: 20px;
        text-align: center;
        box-shadow: 0 4px 10px rgba(15, 23, 42, 0.04);
    }
    .ai-panel {
        background-color: #ffffff;
        border: 1px solid #bfdbfe;
        border-right: 6px solid #0284c7;
        border-radius: 14px;
        padding: 18px 20px;
        margin-top: 12px;
        box-shadow: 0 4px 12px rgba(2, 132, 199, 0.07);
        line-height: 1.8;
    }
    .receipt-box, .printable-report {
        background-color: #ffffff !important;
        color: #0f172a !important;
        border: 2px solid #1e3a8a;
        border-radius: 12px;
        padding: 24px;
        margin-top: 14px;
        box-shadow: 0 4px 12px rgba(15, 23, 42, 0.06);
    }
    .barcode-box {
        background: #ffffff;
        border: 1px solid #cbd5e1;
        border-radius: 10px;
        padding: 10px 14px;
        margin-top: 14px;
        text-align: center !important;
    }
    .sig-grid {
        display: grid;
        grid-template-columns: 1fr 1fr;
        gap: 24px;
        margin-top: 22px;
        padding-top: 16px;
        border-top: 1px dashed #94a3b8;
    }
    .sig-box {
        text-align: center;
        padding: 10px;
        border: 1px solid #e2e8f0;
        border-radius: 10px;
        background: #f8fafc;
    }
    .stButton > button {
        width: 100%;
        font-family: 'Cairo', sans-serif;
        font-weight: 700;
        border-radius: 10px;
        padding: 0.55rem 1rem;
    }
    @media print {
        [data-testid="stSidebar"], .stDeployButton, header, footer, .stButton, .stDownloadButton, .stTextInput, .stTextArea, .stSelectbox, .stMultiSelect, .stFileUploader, .no-print {
            display: none !important;
        }
        .stApp {
            background-color: #ffffff !important;
        }
        .printable-report, .receipt-box, .barcode-box {
            box-shadow: none !important;
            border: 1px solid #0f172a !important;
        }
    }
    </style>
    """,
    unsafe_allow_html=True,
)

# ==========================================
# قاعدة بيانات استرشادية للجهات التمويلية (بنوك + شركات)
# ==========================================
FINANCE_ENTITIES = {
    "مصرف الراجحي": {
        "category": "بنك",
        "max_tenure_months": 60,
        "base_apr": 6.43,
        "admin_fee_pct": 0.50,
        "admin_fee_cap": 2500.0,
        "dbr_personal": 0.3333,
        "dbr_total_no_re": 0.45,
        "dbr_total_re_low": 0.55,
        "dbr_total_re_high": 0.65,
        "notes": "تمويل شخصي حتى 60 شهرًا وفق ضوابط ساما مع مراعاة تحويل الراتب والتقييم الائتماني.",
    },
    "البنك الأهلي السعودي": {
        "category": "بنك",
        "max_tenure_months": 60,
        "base_apr": 6.62,
        "admin_fee_pct": 0.50,
        "admin_fee_cap": 2500.0,
        "dbr_personal": 0.3333,
        "dbr_total_no_re": 0.45,
        "dbr_total_re_low": 0.55,
        "dbr_total_re_high": 0.65,
        "notes": "رسوم إدارية استرشادية 0.50% أو 2,500 ر.س أيهما أقل؛ تختلف النسبة حسب البرنامج والراتب.",
    },
    "بنك الرياض": {
        "category": "بنك",
        "max_tenure_months": 60,
        "base_apr": 6.85,
        "admin_fee_pct": 0.50,
        "admin_fee_cap": 2500.0,
        "dbr_personal": 0.3333,
        "dbr_total_no_re": 0.45,
        "dbr_total_re_low": 0.55,
        "dbr_total_re_high": 0.65,
        "notes": "تخضع الموافقة لنطاق الاستقطاع المعتمد لدى البنك وجهة العمل.",
    },
    "بنك البلاد": {
        "category": "بنك",
        "max_tenure_months": 60,
        "base_apr": 6.65,
        "admin_fee_pct": 0.50,
        "admin_fee_cap": 2500.0,
        "dbr_personal": 0.3333,
        "dbr_total_no_re": 0.45,
        "dbr_total_re_low": 0.55,
        "dbr_total_re_high": 0.65,
        "notes": "منتجات تمويل متوافقة مع الشريعة؛ يختلف الهامش حسب جهة العمل ومدة السداد.",
    },
    "البنك السعودي الأول (ساب)": {
        "category": "بنك",
        "max_tenure_months": 60,
        "base_apr": 6.50,
        "admin_fee_pct": 0.50,
        "admin_fee_cap": 2500.0,
        "dbr_personal": 0.3333,
        "dbr_total_no_re": 0.45,
        "dbr_total_re_low": 0.55,
        "dbr_total_re_high": 0.65,
        "notes": "حساب استرشادي ضمن سقوف الاستقطاع النظامية.",
    },
    "البنك العربي الوطني": {
        "category": "بنك",
        "max_tenure_months": 60,
        "base_apr": 6.75,
        "admin_fee_pct": 0.50,
        "admin_fee_cap": 2500.0,
        "dbr_personal": 0.3333,
        "dbr_total_no_re": 0.45,
        "dbr_total_re_low": 0.55,
        "dbr_total_re_high": 0.65,
        "notes": "تعتمد العروض النهائية على سجل سمة ونوع التحويل.",
    },
    "إمكان للتمويل": {
        "category": "شركة تمويل",
        "max_tenure_months": 60,
        "base_apr": 16.23,
        "admin_fee_pct": 0.50,
        "admin_fee_cap": 2500.0,
        "dbr_personal": 0.3333,
        "dbr_total_no_re": 0.45,
        "dbr_total_re_low": 0.55,
        "dbr_total_re_high": 0.65,
        "notes": "شركة تمويل مرخصة؛ هامش APR أعلى من البنوك التقليدية مع مرونة في بعض المنتجات.",
    },
    "جيبي (JB)": {
        "category": "شركة تمويل",
        "max_tenure_months": 36,
        "base_apr": 18.50,
        "admin_fee_pct": 0.50,
        "admin_fee_cap": 2500.0,
        "dbr_personal": 0.3333,
        "dbr_total_no_re": 0.45,
        "dbr_total_re_low": 0.55,
        "dbr_total_re_high": 0.65,
        "notes": "تخضع لسياسة الاستقطاع (حدود ساما) وضريبة القيمة المضافة على الخدمات التمويلية.",
    },
}


def build_barcode_code(tenant_id: str, doc_type: str, ref_id: str) -> str:
    clean_ref = re.sub(r"[^A-Za-z0-9\-]", "", str(ref_id or "DOC")).upper()
    digest = hashlib.sha256(f"{tenant_id}|{doc_type}|{clean_ref}".encode("utf-8")).hexdigest()[:8].upper()
    return f"SADAD-{clean_ref}-{digest}"


def build_barcode_svg(code_value: str) -> str:
    digest = hashlib.sha256(str(code_value).encode("utf-8")).digest()
    bars = []
    x = 6
    bars.append(f'<rect x="{x}" y="6" width="2" height="44" fill="#0f172a"/>')
    x += 4
    bars.append(f'<rect x="{x}" y="6" width="2" height="44" fill="#0f172a"/>')
    x += 5

    for byte in digest:
        for bit_idx in range(8):
            bit = (byte >> (7 - bit_idx)) & 1
            width = 3 if bit == 1 else 1
            if bit_idx % 2 == 0:
                bars.append(f'<rect x="{x}" y="6" width="{width}" height="44" fill="#0f172a"/>')
            x += width + 1
            if x > 286:
                break
        if x > 286:
            break

    bars.append(f'<rect x="{x}" y="6" width="2" height="44" fill="#0f172a"/>')
    x += 4
    bars.append(f'<rect x="{x}" y="6" width="2" height="44" fill="#0f172a"/>')
    total_w = max(300, x + 10)
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{total_w}" height="56" '
        f'viewBox="0 0 {total_w} 56" style="max-width:100%; height:auto;">'
        f'{"".join(bars)}</svg>'
    )


def render_barcode_block(tenant_id: str, doc_type: str, ref_id: str, label: str = "الباركود الموحّد للمستند") -> None:
    code_val = build_barcode_code(tenant_id, doc_type, ref_id)
    svg_html = build_barcode_svg(code_val)
    st.markdown(
        f'<div class="barcode-box"><div style="font-size:12px; color:#475569; margin-bottom:4px;">{label}</div>'
        f'{svg_html}<div style="font-family:monospace; font-size:13px; font-weight:700; color:#0f172a; margin-top:4px;">{code_val}</div></div>',
        unsafe_allow_html=True,
    )


def render_print_button(label: str = "🖨️ طباعة المستند / التقرير") -> None:
    st.markdown(
        f'<div class="no-print" style="margin: 8px 0;">'
        f'<button onclick="window.print()" style="width:100%; background:#0f172a; color:#ffffff; border:none; padding:10px 16px; border-radius:10px; font-family:\'Cairo\',sans-serif; font-weight:700; cursor:pointer;">{label}</button>'
        f'</div>',
        unsafe_allow_html=True,
    )


def render_signature_block(left_title: str = "المحاسب", right_title: str = "المدير العام") -> None:
    st.markdown(
        f'<div class="sig-grid"><div class="sig-box"><b>{left_title}</b><br><br>_________________</div>'
        f'<div class="sig-box"><b>{right_title}</b><br><br>_________________</div></div>',
        unsafe_allow_html=True,
    )


def extract_text_from_upload(uploaded_file) -> str:
    if uploaded_file is None:
        return ""
    raw = uploaded_file.getvalue()
    name = (uploaded_file.name or "").lower()
    if name.endswith((".txt", ".csv", ".json", ".log")):
        return raw.decode("utf-8", errors="ignore")
    if name.endswith(".pdf"):
        try:
            from pypdf import PdfReader  # type: ignore

            reader = PdfReader(io.BytesIO(raw))
            return "\n".join((p.extract_text() or "") for p in reader.pages)
        except Exception:
            pass
    matches = re.findall(r"[A-Za-z0-9\u0600-\u06FF.,:/\-]{3,}", raw.decode("latin-1", errors="ignore"))
    return " ".join(matches[:400])


def parse_doc_metrics(doc_text: str) -> dict:
    info = {}
    if not doc_text:
        return info

    salary_m = re.search(r"(?:الراتب|راتب|salary)[^\d]{0,20}([\d,]+(?:\.\d+)?)", doc_text, re.I)
    if salary_m:
        try:
            info["salary"] = float(salary_m.group(1).replace(",", ""))
        except ValueError:
            pass

    commit_m = re.search(r"(?:التزامات|قسط|obligation|installment)[^\d]{0,20}([\d,]+(?:\.\d+)?)", doc_text, re.I)
    if commit_m:
        try:
            info["commitments"] = float(commit_m.group(1).replace(",", ""))
        except ValueError:
            pass

    score_m = re.search(r"(?:سمة|simah|score|ائتماني)[^\d]{0,20}(\d{3})", doc_text, re.I)
    if score_m:
        try:
            val = int(score_m.group(1))
            if 300 <= val <= 850:
                info["simah_score"] = val
        except ValueError:
            pass

    if re.search(r"(?:تعثر|متعثر|default|overdue)", doc_text, re.I):
        info["default_flag"] = True
    return info


def ai_synthesize_analysis(mode: str, tenant_data: dict, payload: dict) -> str:
    cur = tenant_data.get("currency", "ر.س")
    if mode == "eligibility":
        offer = payload["offer"]
        docs = payload["docs_summary"]
        lines = [
            f"### 🤖 تقرير الذكاء الاصطناعي — دراسة أهلية العميل ({payload.get('client_name', 'عميل')})",
            f"- **الجهة المختارة:** {offer['الجهة']} ({offer['النوع']}) — الحالة: **{offer['الأهلية']}**.",
            f"- **القدرة الائتمانية:** إجمالي الدخل **{payload['tot_inc']:,.2f} {cur}** مقابل التزامات **{payload['tot_commit']:,.2f} {cur}** (نسبة الاستقطاع **{offer['نسبة الاستقطاع الحالية %']}%**).",
            f"- **النتيجة التقديرية:** القسط المتاح **{offer['القسط الشهري المتاح']:,.2f} {cur}**، وصافي النازل بعد الرسوم **{offer['صافي النازل للعميل']:,.2f} {cur}**، وإجمالي الربح **{offer['إجمالي الربح']:,.2f} {cur}**.",
            f"- **فحص المستندات المرفوعة:** {docs}",
        ]
        if payload.get("simah_score", 0) and payload["simah_score"] < 650:
            lines.append("- **تنبيه مخاطر:** درجة سمة أقل من 650؛ يُنصح بتسوية المتأخرات الصغيرة قبل رفع الطلب النهائي.")
        if payload.get("has_default"):
            lines.append("- **تنبيه تعثر:** رُصد مؤشر تعثر في المستندات أو الإدخال؛ الأولوية لجدولة أو تسوية المديونية أولاً.")
        if offer["النوع"] == "شركة تمويل" and offer["APR التقريبي %"] > 14:
            lines.append("- **توصية مقارنة:** هامش شركة التمويل مرتفع مقارنة بالبنوك؛ قارن بعروض البنوك المعتمدة إذا كان العميل مؤهلاً لتحويل الراتب.")
        return "\n".join(lines)

    if mode == "accounting":
        rev = sum(float(v.get("balance", 0.0)) for k, v in tenant_data["chart"].items() if k.startswith("4"))
        exp = sum(float(v.get("balance", 0.0)) for k, v in tenant_data["chart"].items() if k.startswith("5"))
        cash = float(tenant_data["chart"].get("1101001", {}).get("balance", 0.0))
        bank = float(tenant_data["chart"].get("1102001", {}).get("balance", 0.0))
        net = float(tenant_data["chart"].get("1102002", {}).get("balance", 0.0))
        liq = cash + bank + net
        deb_sum = sum(j["debit"] for j in tenant_data["journal"])
        cre_sum = sum(j["credit"] for j in tenant_data["journal"])
        diff = abs(deb_sum - cre_sum)
        lines = [
            f"### 🤖 قراءة الذكاء الاصطناعي للمحاسبة ({tenant_data['name']})",
            f"- **توازن اليومية:** إجمالي المدين **{deb_sum:,.2f} {cur}** مقابل الدائن **{cre_sum:,.2f} {cur}** (الفرق: **{diff:,.2f} {cur}**).",
            f"- **السيولة الإجمالية:** **{liq:,.2f} {cur}** (صندوق {cash:,.2f} + بنك {bank:,.2f} + شبكة {net:,.2f}).",
            f"- **الأداء التشغيلي:** الإيرادات **{rev:,.2f} {cur}** والمصروفات **{exp:,.2f} {cur}** والصافي **{(rev - exp):,.2f} {cur}**.",
            "- **توصية:** راجع تسوية حساب الشبكة (مدى) نهاية كل يوم وطابق مستحقات العمولات قبل اعتماد الإغلاق.",
        ]
        return "\n".join(lines)

    if mode == "partners":
        partners = tenant_data.get("partners", [])
        total_pct = sum(float(p.get("share_pct", 0.0)) for p in partners)
        rev = sum(float(v.get("balance", 0.0)) for k, v in tenant_data["chart"].items() if k.startswith("4"))
        exp = sum(float(v.get("balance", 0.0)) for k, v in tenant_data["chart"].items() if k.startswith("5"))
        net_p = rev - exp
        lines = [
            "### 🤖 تحليل الذكاء الاصطناعي لإدارة وتقرير الشركاء",
            f"- **عدد الشركاء:** {len(partners)} — **إجمالي نسب التوزيع:** {total_pct:.2f}%.",
            f"- **صافي الربح القابل للتوزيع (تقديري):** **{net_p:,.2f} {cur}**.",
        ]
        if partners and abs(total_pct - 100.0) > 0.01:
            lines.append("- **تنبيه حوكمة:** مجموع نسب الشركاء لا يساوي 100%؛ يُنصح بتعديل النسب قبل اعتماد التوزيع.")
        else:
            lines.append("- **حالة التوزيع:** النسب متوازنة وجاهزة لإصدار كشوفات المستحقات والروابط.")
        return "\n".join(lines)

    return "### 🤖 ملخص التقارير\n- جميع البيانات جاهزة للمراجعة والطباعة والتصدير."


def calculate_entity_offer(
    entity_name: str,
    tot_inc: float,
    tot_commit: float,
    has_real_estate: bool,
    tenure_months: int,
    custom_apr: float | None = None,
    is_retiree: bool = False,
) -> dict:
    cfg = FINANCE_ENTITIES[entity_name]
    apr = float(custom_apr) if custom_apr is not None else float(cfg["base_apr"])
    effective_months = min(int(tenure_months), int(cfg["max_tenure_months"]))

    personal_cap_pct = 0.25 if is_retiree else float(cfg["dbr_personal"])

    if has_real_estate:
        total_cap_pct = (
            float(cfg["dbr_total_re_high"]) if tot_inc >= 15000 else float(cfg["dbr_total_re_low"])
        )
    else:
        total_cap_pct = float(cfg["dbr_total_no_re"])

    max_total_installment = tot_inc * total_cap_pct
    available_by_total = max(0.0, max_total_installment - tot_commit)
    max_personal_installment = tot_inc * personal_cap_pct
    available_installment = min(available_by_total, max_personal_installment)

    current_ratio = (tot_commit / tot_inc * 100.0) if tot_inc > 0 else 0.0
    eligible = tot_inc > 0 and current_ratio <= (total_cap_pct * 100.0) and available_installment > 50

    years = effective_months / 12.0
    denom = 1.0 + (apr / 100.0) * years
    principal = (available_installment * effective_months) / denom if denom > 0 else 0.0

    admin_fee = min(principal * (float(cfg["admin_fee_pct"]) / 100.0), float(cfg["admin_fee_cap"]))
    net_disbursed = max(0.0, principal - admin_fee)
    total_repayment = available_installment * effective_months
    total_profit = max(0.0, total_repayment - principal)

    return {
        "الجهة": entity_name,
        "النوع": cfg["category"],
        "الأهلية": "مؤهل" if eligible else "محدود / غير مؤهل",
        "المدة المعتمدة (شهر)": effective_months,
        "APR التقريبي %": round(apr, 2),
        "القسط الشهري المتاح": round(available_installment, 2),
        "مبلغ التمويل": round(principal, 2),
        "الرسوم الإدارية": round(admin_fee, 2),
        "صافي النازل للعميل": round(net_disbursed, 2),
        "إجمالي الربح": round(total_profit, 2),
        "إجمالي السداد": round(total_repayment, 2),
        "نسبة الاستقطاع الحالية %": round(current_ratio, 1),
        "سقف إجمالي الالتزامات %": round(total_cap_pct * 100.0, 1),
        "ملاحظات": cfg["notes"],
    }


def hash_pass(p: str) -> str:
    return hashlib.sha256(str(p).encode("utf-8")).hexdigest()


def base_daman_chart() -> dict:
    return {
        "1101001": {"name": "صندوق النقدية الرئيسي", "type": "أصول متداولة", "balance_type": "مدين", "opening_balance": 0.0, "balance": 0.0},
        "1102001": {"name": "الحساب البنكي الرئيسي", "type": "أصول متداولة", "balance_type": "مدين", "opening_balance": 0.0, "balance": 0.0},
        "1102002": {"name": "حساب الشبكة (مدى)", "type": "أصول متداولة", "balance_type": "مدين", "opening_balance": 0.0, "balance": 0.0},
        "1103001": {"name": "ذمم العملاء والمديونيات", "type": "أصول متداولة", "balance_type": "مدين", "opening_balance": 0.0, "balance": 0.0},
        "2101001": {"name": "جهات التمويل والبنوك", "type": "التزامات متداولة", "balance_type": "دائن", "opening_balance": 0.0, "balance": 0.0},
        "2102001": {"name": "مستحقات العمولات", "type": "التزامات متداولة", "balance_type": "دائن", "opening_balance": 0.0, "balance": 0.0},
        "3101001": {"name": "رأس المال", "type": "حقوق ملكية", "balance_type": "دائن", "opening_balance": 0.0, "balance": 0.0},
        "3102001": {"name": "أرباح موزعة ومسحوبات الشركاء", "type": "حقوق ملكية", "balance_type": "دائن", "opening_balance": 0.0, "balance": 0.0},
        "4101001": {"name": "إيرادات عمولات السداد والتمويل", "type": "إيرادات", "balance_type": "دائن", "opening_balance": 0.0, "balance": 0.0},
        "5101001": {"name": "مصروفات عمولات الموظفين وغير الموظفين", "type": "مصروفات", "balance_type": "مدين", "opening_balance": 0.0, "balance": 0.0},
        "5101002": {"name": "مصروفات إدارية وتشغيلية", "type": "مصروفات", "balance_type": "مدين", "opening_balance": 0.0, "balance": 0.0},
    }


def whatsapp_url(phone: str, message: str) -> str:
    clean_phone = "".join(ch for ch in str(phone or "") if ch.isdigit())
    if clean_phone.startswith("05") and len(clean_phone) == 10:
        clean_phone = "966" + clean_phone[1:]
    encoded_msg = urllib.parse.quote(message)
    return f"https://wa.me/{clean_phone}?text={encoded_msg}" if clean_phone else f"https://wa.me/?text={encoded_msg}"


def parse_date_safe(d_str: str) -> date:
    try:
        return date.fromisoformat(str(d_str)[:10])
    except Exception:
        return date.today()


def get_license_status(t_data: dict) -> tuple[bool, str]:
    edition = t_data.get("edition_type", "أصلية")
    if edition == "أصلية":
        return True, "نسخة أصلية مفعّلة بالكامل"
    exp_d = parse_date_safe(t_data.get("expiry_date", str(date.today())))
    days_left = (exp_d - date.today()).days
    if days_left < 0:
        return False, f"انتهت فترة النسخة التجريبية بتاريخ {exp_d} (منذ {abs(days_left)} يوم)"
    return True, f"نسخة تجريبية نشطة — متبقي {days_left} يوم (تنتهي في {exp_d})"


def rebuild_tenant_accounting(t_data: dict) -> None:
    for _, acc in t_data["chart"].items():
        if "opening_balance" not in acc:
            acc["opening_balance"] = float(acc.get("balance", 0.0))
        acc["balance"] = float(acc["opening_balance"])

    t_data["journal"] = []
    entry_counter = 1

    for v in t_data["vouchers"]:
        amt = float(v.get("amount", 0.0))
        v_date = str(v.get("date", ""))
        v_id = str(v.get("id", ""))
        v_type = v.get("type", "سند قبض")
        bank_code = str(v.get("bank_acc", "1101001"))
        client_name = v.get("client", "")
        notes = v.get("notes", "")
        emp_comm = float(v.get("emp_comm", 0.0))
        emp_name = v.get("employee", "")

        client_obj = next((c for c in t_data["clients"] if c["name"] == client_name), None)
        if client_obj and client_obj.get("acc_code") in t_data["chart"]:
            client_code = client_obj["acc_code"]
        elif "1103001" in t_data["chart"]:
            client_code = "1103001"
        else:
            client_code = None

        if v_type == "سند قبض":
            debit_acc = bank_code if bank_code in t_data["chart"] else None
            credit_acc = client_code if client_code else ("4101001" if "4101001" in t_data["chart"] else None)
        else:
            debit_acc = str(v.get("debit_acc", "5101002"))
            if debit_acc not in t_data["chart"]:
                debit_acc = "5101002" if "5101002" in t_data["chart"] else None
            credit_acc = bank_code if bank_code in t_data["chart"] else None

        if debit_acc and credit_acc and amt > 0:
            t_data["journal"].append(
                {
                    "entry_id": entry_counter,
                    "date": v_date,
                    "voucher_id": v_id,
                    "acc_code": debit_acc,
                    "acc_name": t_data["chart"][debit_acc]["name"],
                    "debit": amt,
                    "credit": 0.0,
                    "notes": f"{v_type} {v_id}: {notes}",
                }
            )
            if t_data["chart"][debit_acc]["balance_type"] == "مدين":
                t_data["chart"][debit_acc]["balance"] += amt
            else:
                t_data["chart"][debit_acc]["balance"] -= amt

            t_data["journal"].append(
                {
                    "entry_id": entry_counter,
                    "date": v_date,
                    "voucher_id": v_id,
                    "acc_code": credit_acc,
                    "acc_name": t_data["chart"][credit_acc]["name"],
                    "debit": 0.0,
                    "credit": amt,
                    "notes": f"{v_type} {v_id}: {notes}",
                }
            )
            if t_data["chart"][credit_acc]["balance_type"] == "دائن":
                t_data["chart"][credit_acc]["balance"] += amt
            else:
                t_data["chart"][credit_acc]["balance"] -= amt

            if emp_comm > 0 and "5101001" in t_data["chart"] and "2102001" in t_data["chart"]:
                t_data["journal"].append(
                    {
                        "entry_id": entry_counter,
                        "date": v_date,
                        "voucher_id": v_id,
                        "acc_code": "5101001",
                        "acc_name": t_data["chart"]["5101001"]["name"],
                        "debit": emp_comm,
                        "credit": 0.0,
                        "notes": f"عمولة ({emp_name}) - {v_id}",
                    }
                )
                t_data["chart"]["5101001"]["balance"] += emp_comm
                t_data["journal"].append(
                    {
                        "entry_id": entry_counter,
                        "date": v_date,
                        "voucher_id": v_id,
                        "acc_code": "2102001",
                        "acc_name": t_data["chart"]["2102001"]["name"],
                        "debit": 0.0,
                        "credit": emp_comm,
                        "notes": f"مستحق عمولة ({emp_name}) - {v_id}",
                    }
                )
                t_data["chart"]["2102001"]["balance"] += emp_comm

            entry_counter += 1

    for c in t_data["clients"]:
        paid_sum = sum(
            float(v.get("amount", 0.0))
            for v in t_data["vouchers"]
            if v.get("type") == "سند قبض" and v.get("client") == c["name"]
        )
        c["paid"] = paid_sum
        c["remaining"] = max(0.0, float(c.get("total_debt", 0.0)) - paid_sum)


if "saas_initialized" not in st.session_state:
    st.session_state.saas_initialized = True
    st.session_state.current_tenant = None
    st.session_state.user_role = None
    st.session_state.logged_user_name = None
    st.session_state.eligibility_records = []

    st.session_state.tenants = {
        "daman_office": {
            "name": "مكتب ضمان السداد لتحصيل وسداد الديون",
            "buyer_name": "مكتب ضمان السداد",
            "phone": "0500000000",
            "logo": "https://cdn-icons-png.flaticon.com/512/2830/2830284.png",
            "admin_email": "daman@sadad.sa",
            "accountant_email": "acc@sadad.sa",
            "accountant_pass": "123456",
            "password_hash": hash_pass("123456"),
            "plan": "الباقة المتقدمة",
            "edition_type": "أصلية",
            "start_date": str(date.today()),
            "trial_days": 30,
            "expiry_date": str(date.today() + timedelta(days=365)),
            "currency": "ر.س",
            "share_link": "https://gdp-dashboard-7pagcfzag6b.streamlit.app/?view=partner_daman",
            "chart": base_daman_chart(),
            "clients": [],
            "employees": [],
            "non_employees": [],
            "commissions": [],
            "partners": [],
            "vouchers": [],
            "journal": [],
        },
        "preview_demo": {
            "name": "نسخة المعاينة الجاهزة (مكتب ضمان السداد)",
            "buyer_name": "معاينة العمليات والتمويل",
            "phone": "0550000000",
            "logo": "https://cdn-icons-png.flaticon.com/512/2830/2830284.png",
            "admin_email": "preview@sadad.sa",
            "accountant_email": "acc.preview@sadad.sa",
            "accountant_pass": "123456",
            "password_hash": hash_pass("123456"),
            "plan": "الباقة المتقدمة",
            "edition_type": "تجريبية",
            "start_date": str(date.today()),
            "trial_days": 14,
            "expiry_date": str(date.today() + timedelta(days=14)),
            "currency": "ر.س",
            "share_link": "https://gdp-dashboard-7pagcfzag6b.streamlit.app/?view=preview_demo",
            "chart": {
                "1101001": {"name": "صندوق النقدية الرئيسي", "type": "أصول متداولة", "balance_type": "مدين", "opening_balance": 25000.0, "balance": 25000.0},
                "1102001": {"name": "الحساب البنكي الرئيسي", "type": "أصول متداولة", "balance_type": "مدين", "opening_balance": 120000.0, "balance": 120000.0},
                "1102002": {"name": "حساب الشبكة (مدى)", "type": "أصول متداولة", "balance_type": "مدين", "opening_balance": 15000.0, "balance": 15000.0},
                "1103001": {"name": "ذمم العملاء - عميل معاينة 1", "type": "أصول متداولة", "balance_type": "مدين", "opening_balance": 60000.0, "balance": 60000.0},
                "2101001": {"name": "جهات التمويل والبنوك", "type": "التزامات متداولة", "balance_type": "دائن", "opening_balance": 10000.0, "balance": 10000.0},
                "2102001": {"name": "مستحقات العمولات", "type": "التزامات متداولة", "balance_type": "دائن", "opening_balance": 0.0, "balance": 0.0},
                "3101001": {"name": "رأس المال", "type": "حقوق ملكية", "balance_type": "دائن", "opening_balance": 210000.0, "balance": 210000.0},
                "3102001": {"name": "أرباح موزعة ومسحوبات الشركاء", "type": "حقوق ملكية", "balance_type": "دائن", "opening_balance": 0.0, "balance": 0.0},
                "4101001": {"name": "إيرادات عمولات السداد والتمويل", "type": "إيرادات", "balance_type": "دائن", "opening_balance": 15000.0, "balance": 15000.0},
                "5101001": {"name": "مصروفات عمولات الموظفين وغير الموظفين", "type": "مصروفات", "balance_type": "مدين", "opening_balance": 0.0, "balance": 0.0},
                "5101002": {"name": "مصروفات إدارية وتشغيلية", "type": "مصروفات", "balance_type": "مدين", "opening_balance": 2000.0, "balance": 2000.0},
            },
            "clients": [
                {"id": "C001", "name": "عميل معاينة 1", "acc_code": "1103001", "phone": "0501112233", "total_debt": 60000.0, "paid": 10000.0, "remaining": 50000.0, "commission_rate": 10.0, "due_date": str(date.today() + timedelta(days=2)), "status": "نشط"}
            ],
            "employees": [
                {"id": "EMP01", "name": "موظف معاينة", "email": "emp@sadad.sa", "password": "123", "role": "مسؤول تحصيل", "comm_type": "مبلغ مقطوع", "comm_val": 1.0, "comm_pct": 0.0, "total_earned_comm": 0.0}
            ],
            "non_employees": [{"name": "وسيط خارجي (غير موظف)", "phone": "0552223344", "fixed_comm": 1.0}],
            "commissions": [],
            "partners": [
                {"name": "شريك أول", "phone": "0503334455", "acc_code": "3101001", "share_pct": 50.0, "capital": 105000.0, "withdrawn": 0.0},
                {"name": "شريك ثاني", "phone": "0504445566", "acc_code": "3101001", "share_pct": 50.0, "capital": 105000.0, "withdrawn": 0.0},
            ],
            "vouchers": [
                {"id": "REC-001", "date": str(date.today()), "type": "سند قبض", "client": "عميل معاينة 1", "amount": 10000.0, "payment_method": "البنك", "bank_acc": "1102001", "employee": "موظف معاينة", "partner_exp": "", "emp_comm": 1.0, "total_deal_comm": 5.0, "rem_for_partners": 4.0, "net_to_partners": 9999.0, "notes": "دفعة معاينة مع عمولة 1 ر.س من 5 ر.س", "posted": True}
            ],
            "journal": [],
        },
    }
    rebuild_tenant_accounting(st.session_state.tenants["preview_demo"])

if "eligibility_records" not in st.session_state:
    st.session_state.eligibility_records = []

# ==========================================
# الشاشة الرئيسية
# ==========================================
if st.session_state.current_tenant is None:
    st.markdown(
        '<div class="saas-header"><h1>منصة سداد السحابية المتكاملة 💼</h1>'
        '<p style="font-size: 18px;">نظام سداد الديون والمحاسبة متعدد المكاتب والشركات - الإصدار الاحترافي (بأسلوب سماك المحاسبي)</p></div>',
        unsafe_allow_html=True,
    )

    tab_login, tab_buyers_ctrl, tab_register, tab_pricing = st.tabs(
        [
            "🔐 تسجيل دخول المكاتب والموظفين",
            "🎛️ إعدادات المشترين والنسخة التجريبية",
            "✨ تسجيل مشتري / مكتب جديد",
            "💳 باقات الاشتراك",
        ]
    )

    with tab_login:
        st.subheader("تسجيل الدخول الآمن")
        tenant_keys = list(st.session_state.tenants.keys())
        tenant_labels = {
            k: f"{st.session_state.tenants[k]['name']} [{st.session_state.tenants[k].get('edition_type', 'أصلية')}]"
            for k in tenant_keys
        }
        chosen_t_id = st.selectbox("اختر الحساب / النسخة:", tenant_keys, format_func=lambda x: tenant_labels[x])
        chosen_t = st.session_state.tenants[chosen_t_id]

        is_valid_lic, lic_msg = get_license_status(chosen_t)
        if is_valid_lic:
            st.info(f"📌 حالة النسخة: **{lic_msg}**")
        else:
            st.error(f"⛔ {lic_msg} — يمكنك مد الفترة أو تحويلها لأصلية من تبويب (إعدادات المشترين والنسخة التجريبية).")

        user_type = st.selectbox(
            "نوع الحساب / الصلاحية:",
            ["إدارة", "محاسب (تحكم وإدخال كامل)", "شريك (اطلاع وتقارير)", "موظف تحصيل"],
        )
        default_em = (
            chosen_t["admin_email"]
            if user_type != "محاسب (تحكم وإدخال كامل)"
            else chosen_t.get("accountant_email", chosen_t["admin_email"])
        )
        if user_type == "موظف تحصيل" and chosen_t.get("employees"):
            default_em = chosen_t["employees"][0].get("email", default_em)

        login_email = st.text_input("البريد الإلكتروني", value=default_em)
        login_pass = st.text_input(
            "كلمة المرور", type="password", value="123" if user_type == "موظف تحصيل" else "123456"
        )

        if st.button("دخول المنصة 🔓"):
            if not is_valid_lic and "إدارة" not in user_type:
                st.error("انتهت صلاحية النسخة التجريبية لهذا الحساب.")
            else:
                ok_admin = login_email == chosen_t["admin_email"] and chosen_t["password_hash"] == hash_pass(login_pass)
                ok_acc = login_email == chosen_t.get("accountant_email") and login_pass == chosen_t.get("accountant_pass")
                ok_partner = "شريك" in user_type and login_pass == "123456"
                ok_emp = any(
                    e.get("email") == login_email and e.get("password") == login_pass
                    for e in chosen_t.get("employees", [])
                )
                if ok_admin or ok_acc or ok_partner or ok_emp:
                    st.session_state.current_tenant = chosen_t_id
                    st.session_state.user_role = user_type
                    st.session_state.logged_user_name = login_email or chosen_t["name"]
                    st.rerun()
                else:
                    st.error("بيانات الدخول غير صحيحة!")
        
