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
    html, body, [data-testid="stSidebar"], .stMarkdown, .stSelectbox, .stButton, div, span, label, textarea {
        font-family: 'Cairo', sans-serif !important;
        direction: RTL !important;
        text-align: right !important;
    }
    input[type="text"], input[type="number"], input[type="email"] {
        font-family: 'Cairo', sans-serif !important;
        direction: RTL !important;
        text-align: right !important;
    }
    input[type="password"] {
        direction: LTR !important;
        text-align: left !important;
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
    chart = tenant_data.get("chart", {})
    journal = tenant_data.get("journal", [])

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
        rev = sum(float(v.get("balance", 0.0)) for k, v in chart.items() if k.startswith("4"))
        exp = sum(float(v.get("balance", 0.0)) for k, v in chart.items() if k.startswith("5"))
        cash = float(chart.get("1101001", {}).get("balance", 0.0))
        bank = float(chart.get("1102001", {}).get("balance", 0.0))
        net = float(chart.get("1102002", {}).get("balance", 0.0))
        liq = cash + bank + net
        deb_sum = sum(float(j.get("debit", 0.0)) for j in journal)
        cre_sum = sum(float(j.get("credit", 0.0)) for j in journal)
        diff = abs(deb_sum - cre_sum)
        lines = [
            f"### 🤖 قراءة الذكاء الاصطناعي للمحاسبة ({tenant_data.get('name', '')})",
            f"- **توازن اليومية:** إجمالي المدين **{deb_sum:,.2f} {cur}** مقابل الدائن **{cre_sum:,.2f} {cur}** (الفرق: **{diff:,.2f} {cur}**).",
            f"- **السيولة الإجمالية:** **{liq:,.2f} {cur}** (صندوق {cash:,.2f} + بنك {bank:,.2f} + شبكة {net:,.2f}).",
            f"- **الأداء التشغيلي:** الإيرادات **{rev:,.2f} {cur}** والمصروفات **{exp:,.2f} {cur}** والصافي **{(rev - exp):,.2f} {cur}**.",
            "- **توصية:** راجع تسوية حساب الشبكة (مدى) نهاية كل يوم وطابق مستحقات العمولات قبل اعتماد الإغلاق.",
        ]
        return "\n".join(lines)

    if mode == "partners":
        partners = tenant_data.get("partners", [])
        total_pct = sum(float(p.get("share_pct", 0.0)) for p in partners)
        rev = sum(float(v.get("balance", 0.0)) for k, v in chart.items() if k.startswith("4"))
        exp = sum(float(v.get("balance", 0.0)) for k, v in chart.items() if k.startswith("5"))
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


def ensure_tenant_defaults(t_data: dict) -> dict:
    t_data.setdefault("name", "منشأة")
    t_data.setdefault("buyer_name", t_data["name"])
    t_data.setdefault("phone", "")
    t_data.setdefault("logo", "https://cdn-icons-png.flaticon.com/512/2830/2830284.png")
    t_data.setdefault("admin_email", "admin@sadad.sa")
    t_data.setdefault("accountant_email", "acc@sadad.sa")
    t_data.setdefault("accountant_pass", "123456")
    t_data.setdefault("password_hash", hash_pass("123456"))
    t_data.setdefault("plan", "الباقة المتقدمة")
    t_data.setdefault("edition_type", "أصلية")
    t_data.setdefault("start_date", str(date.today()))
    t_data.setdefault("trial_days", 30)
    t_data.setdefault("expiry_date", str(date.today() + timedelta(days=365)))
    t_data.setdefault("currency", "ر.س")
    t_data.setdefault("share_link", "https://gdp-dashboard-7pagcfzag6b.streamlit.app/")
    t_data.setdefault("chart", base_daman_chart())
    t_data.setdefault("clients", [])
    t_data.setdefault("employees", [])
    t_data.setdefault("non_employees", [])
    t_data.setdefault("commissions", [])
    t_data.setdefault("partners", [])
    t_data.setdefault("vouchers", [])
    t_data.setdefault("journal", [])
    return t_data


def rebuild_tenant_accounting(t_data: dict) -> None:
    ensure_tenant_defaults(t_data)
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

st.session_state.setdefault("current_tenant", None)
st.session_state.setdefault("user_role", None)
st.session_state.setdefault("logged_user_name", None)
st.session_state.setdefault("eligibility_records", [])
st.session_state.setdefault("tenants", {})

# ==========================================
# الشاشة الرئيسية (تسجيل الدخول / إدارة المشترين)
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
        try:
            st.subheader("تسجيل الدخول الآمن")
            tenant_keys = list(st.session_state.tenants.keys())
            if not tenant_keys:
                st.warning("لا توجد حسابات مسجلة. انتقل إلى تبويب تسجيل مشتري / مكتب جديد.")
            else:
                tenant_labels = {}
                for k in tenant_keys:
                    t_item = ensure_tenant_defaults(st.session_state.tenants[k])
                    tenant_labels[k] = f"{t_item['name']} [{t_item.get('edition_type', 'أصلية')}]"

                chosen_t_id = st.selectbox("اختر الحساب / النسخة:", tenant_keys, format_func=lambda x: tenant_labels[x])
                chosen_t = ensure_tenant_defaults(st.session_state.tenants[chosen_t_id])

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

                login_email = st.text_input("البريد الإلكتروني", value=default_em, key="login_email_input")
                login_pass = st.text_input(
                    "كلمة المرور",
                    type="password",
                    value="123" if user_type == "موظف تحصيل" else "123456",
                    key="login_pass_input",
                )

                if st.button("دخول المنصة 🔓", key="login_submit_btn"):
                    if not is_valid_lic and "إدارة" not in user_type:
                        st.error("انتهت صلاحية النسخة التجريبية لهذا الحساب.")
                    else:
                        ok_admin = (
                            login_email.strip() == chosen_t["admin_email"]
                            and chosen_t["password_hash"] == hash_pass(login_pass)
                        )
                        ok_acc = (
                            login_email.strip() == chosen_t.get("accountant_email")
                            and login_pass == chosen_t.get("accountant_pass")
                        )
                        ok_partner = "شريك" in user_type and login_pass == "123456"
                        ok_emp = any(
                            e.get("email") == login_email.strip() and e.get("password") == login_pass
                            for e in chosen_t.get("employees", [])
                        )
                        if ok_admin or ok_acc or ok_partner or ok_emp:
                            st.session_state.current_tenant = chosen_t_id
                            st.session_state.user_role = user_type
                            st.session_state.logged_user_name = login_email.strip() or chosen_t["name"]
                            st.rerun()
                        else:
                            st.error("بيانات الدخول غير صحيحة!")
        except Exception as e:
            st.error(f"خطأ في شاشة الدخول: {e}")

    with tab_buyers_ctrl:
        try:
            st.subheader("🎛️ التحكم في المشترين، مد الفترة، عمر النسخة، والتحويل من تجريبية إلى أصلية")
            b_keys = list(st.session_state.tenants.keys())
            if not b_keys:
                st.info("لا توجد حسابات حالياً.")
            else:
                sel_b_id = st.selectbox(
                    "اختر المشتري / الحساب للتحكم في إعداداته:",
                    b_keys,
                    format_func=lambda k: f"{ensure_tenant_defaults(st.session_state.tenants[k]).get('buyer_name', st.session_state.tenants[k]['name'])} — {st.session_state.tenants[k]['name']}",
                    key="ctrl_buyer_sel",
                )
                b_data = ensure_tenant_defaults(st.session_state.tenants[sel_b_id])
                _, b_status_txt = get_license_status(b_data)
                st.success(f"الحالة الحالية: {b_status_txt}")

                with st.form("buyer_control_form"):
                    c1, c2, c3 = st.columns(3)
                    b_buyer_name = c1.text_input("اسم المشتري", value=b_data.get("buyer_name", b_data["name"]))
                    b_office_name = c2.text_input("اسم المكتب / الشركة", value=b_data["name"])
                    b_phone = c3.text_input("رقم جوال المشتري", value=b_data.get("phone", ""))

                    c4, c5, c6 = st.columns(3)
                    b_email = c4.text_input("بريد الدخول للمشتري", value=b_data["admin_email"])
                    b_new_pass = c5.text_input("كلمة مرور جديدة (اتركها فارغة للإبقاء الحالية)", type="password")
                    plans_list = ["الباقة الأساسية", "الباقة المتقدمة", "باقة المؤسسات"]
                    cur_plan = b_data.get("plan", "الباقة المتقدمة")
                    b_plan = c6.selectbox("الباقة", plans_list, index=plans_list.index(cur_plan) if cur_plan in plans_list else 1)

                    c7, c8, c9 = st.columns(3)
                    ed_opts = ["تجريبية", "أصلية"]
                    cur_ed = b_data.get("edition_type", "أصلية")
                    b_edition = c7.selectbox("نوع النسخة", ed_opts, index=ed_opts.index(cur_ed) if cur_ed in ed_opts else 1)
                    b_start = c8.date_input("تاريخ بداية النسخة", value=parse_date_safe(b_data.get("start_date", str(date.today()))))
                    b_expiry = c9.date_input("تاريخ نهاية النسخة / عمرها", value=parse_date_safe(b_data.get("expiry_date", str(date.today() + timedelta(days=30)))))

                    extend_days = st.number_input("مد الفترة بإضافة أيام إضافية (اختياري)", min_value=0, max_value=3650, value=0, step=1)
                    convert_to_orig = st.checkbox("تحويل النسخة فوراً إلى (أصلية) دائمة")

                    if st.form_submit_button("💾 حفظ إعدادات المشتري والنسخة"):
                        b_data["buyer_name"] = b_buyer_name.strip() or b_data["name"]
                        b_data["name"] = b_office_name.strip() or b_data["name"]
                        b_data["phone"] = b_phone.strip()
                        b_data["admin_email"] = b_email.strip() or b_data["admin_email"]
                        b_data["plan"] = b_plan
                        b_data["start_date"] = str(b_start)
                        final_exp = b_expiry + timedelta(days=int(extend_days))
                        b_data["expiry_date"] = str(final_exp)
                        b_data["trial_days"] = max(0, (final_exp - b_start).days)
                        b_data["edition_type"] = "أصلية" if convert_to_orig else b_edition
                        if b_new_pass.strip():
                            b_data["password_hash"] = hash_pass(b_new_pass.strip())
                        st.success("تم حفظ تحديثات المشتري وفترة النسخة بنجاح!")
                        st.rerun()

                st.markdown("---")
                summary_buyers = [
                    {
                        "المعرف": k,
                        "اسم المشتري": ensure_tenant_defaults(v).get("buyer_name", v["name"]),
                        "اسم المكتب / الشركة": v["name"],
                        "البريد": v["admin_email"],
                        "نوع النسخة": v.get("edition_type", "أصلية"),
                        "البداية": v.get("start_date", ""),
                        "تاريخ الانتهاء": v.get("expiry_date", ""),
                        "الباقة": v.get("plan", ""),
                    }
                    for k, v in st.session_state.tenants.items()
                ]
                st.dataframe(pd.DataFrame(summary_buyers), use_container_width=True)
        except Exception as e:
            st.error(f"خطأ في إعدادات المشترين: {e}")

    with tab_register:
        try:
            col_r, _ = st.columns([1, 1])
            with col_r:
                st.subheader("إضافة مشتري / مكتب جديد")
                new_buyer = st.text_input("اسم المشتري", key="reg_buyer")
                new_comp_name = st.text_input("اسم المؤسسة / المكتب", key="reg_comp")
                new_phone = st.text_input("رقم الجوال", key="reg_phone")
                new_email = st.text_input("البريد الإلكتروني للإدارة", key="reg_email")
                new_pass = st.text_input("كلمة المرور المطلوبة", type="password", key="reg_pass")
                new_ed = st.selectbox("نوع النسخة عند الإنشاء", ["تجريبية", "أصلية"], key="reg_ed")
                new_days = st.number_input("عمر النسخة التجريبية (بالأيام)", min_value=1, max_value=3650, value=14, key="reg_days")
                selected_plan = st.selectbox("اختر باقة الاشتراك:", ["الباقة الأساسية", "الباقة المتقدمة", "باقة المؤسسات"], key="reg_plan")
                if st.button("إنشاء الحساب وبدء التشغيل 🚀", key="reg_btn"):
                    if new_comp_name and new_email and new_pass:
                        t_id = f"buyer_{len(st.session_state.tenants) + 101}"
                        st_d = date.today()
                        ex_d = st_d + timedelta(days=int(new_days))
                        acc_domain = new_email.split("@")[-1] if "@" in new_email else "office.sa"
                        st.session_state.tenants[t_id] = ensure_tenant_defaults(
                            {
                                "name": new_comp_name.strip(),
                                "buyer_name": new_buyer.strip() or new_comp_name.strip(),
                                "phone": new_phone.strip(),
                                "logo": "https://cdn-icons-png.flaticon.com/512/2830/2830284.png",
                                "admin_email": new_email.strip(),
                                "accountant_email": f"acc@{acc_domain}",
                                "accountant_pass": new_pass,
                                "password_hash": hash_pass(new_pass),
                                "plan": selected_plan,
                                "edition_type": new_ed,
                                "start_date": str(st_d),
                                "trial_days": int(new_days),
                                "expiry_date": str(ex_d),
                                "currency": "ر.س",
                                "share_link": f"https://gdp-dashboard-7pagcfzag6b.streamlit.app/?view={t_id}",
                                "chart": base_daman_chart(),
                            }
                        )
                        st.session_state.current_tenant = t_id
                        st.session_state.user_role = "إدارة"
                        st.session_state.logged_user_name = new_comp_name.strip()
                        st.rerun()
                    else:
                        st.error("يرجى ملء اسم المكتب والبريد وكلمة المرور.")
        except Exception as e:
            st.error(f"خطأ في تسجيل مشتري جديد: {e}")

    with tab_pricing:
        try:
            st.subheader("باقات الاشتراك في منصة سداد")
            p_col1, p_col2, p_col3 = st.columns(3)
            with p_col1:
                st.markdown('<div class="plan-card"><h3>الباقة الأساسية</h3><h2 style="color:#1e3a8a;">299 ر.س <span style="font-size:14px;">/ شهرياً</span></h2><hr><p>مستخدم واحد (مدير)</p><p>حتى 50 عميل مديونية</p><p>سندات قبض وصرف</p><p>شجرة الحسابات واليومية</p></div>', unsafe_allow_html=True)
            with p_col2:
                st.markdown('<div class="plan-card" style="border: 2px solid #1e3a8a;"><span style="background:#1e3a8a; color:white; padding:3px 10px; border-radius:15px; font-size:12px;">الأكثر طلباً ⭐</span><h3>الباقة المتقدمة</h3><h2 style="color:#1e3a8a;">699 ر.س <span style="font-size:14px;">/ شهرياً</span></h2><hr><p>مستخدمين وموظفين غير محدودين</p><p>عملاء مديونية غير محدودين</p><p><b>عمولات الموظفين وغير الموظفين</b></p><p><b>دراسة التمويل والالتزامات</b></p><p>توزيع أرباح الشركاء والتقارير</p></div>', unsafe_allow_html=True)
            with p_col3:
                st.markdown('<div class="plan-card"><h3>باقة المؤسسات</h3><h2 style="color:#1e3a8a;">1,499 ر.س <span style="font-size:14px;">/ شهرياً</span></h2><hr><p>كل ميزات الباقة المتقدمة</p><p>تخصيص الشعار والهوية بالكامل</p><p>ربط نطاق خاص (Domain)</p><p>دعم فني مخصص 24/7</p><p>نسخ احتياطي سحابي تلقائي</p></div>', unsafe_allow_html=True)
        except Exception as e:
            st.error(f"خطأ في عرض الباقات: {e}")
    st.stop()

# ==========================================
# النظام الداخلي للمنشأة / المشتري
# ==========================================
tenant_id = st.session_state.current_tenant
if tenant_id not in st.session_state.tenants:
    st.session_state.current_tenant = None
    st.rerun()

tenant_data = ensure_tenant_defaults(st.session_state.tenants[tenant_id])
cur = tenant_data["currency"]
role = st.session_state.user_role or "إدارة"

for _, v_acc in tenant_data["chart"].items():
    if "opening_balance" not in v_acc:
        v_acc["opening_balance"] = float(v_acc.get("balance", 0.0))

_, active_lic_note = get_license_status(tenant_data)

with st.sidebar:
    st.image(tenant_data["logo"], width=65)
    st.markdown(f"<h3 style='color:#1e3a8a; margin:0;'>{tenant_data['name']}</h3>", unsafe_allow_html=True)
    st.markdown(f"👤 المستخدم: **{st.session_state.logged_user_name}**")
    st.markdown(f"🛡️ الصلاحية: **{role}**")
    st.markdown(f"🏷️ {active_lic_note}")

    if st.button("🚪 تسجيل الخروج", key="logout_btn"):
        st.session_state.current_tenant = None
        st.session_state.user_role = None
        st.rerun()

    st.markdown("---")
    if role in ["إدارة", "محاسب (تحكم وإدخال كامل)"]:
        menu_options = [
            "📊 لوحة التحكم والمؤشرات",
            "🔔 تنبيهات الاستحقاق والواتساب",
            "🌳 شجرة الحسابات",
            "📝 سندات القبض والصرف",
            "📖 دفتر اليومية العامة",
            "⚖️ ميزان المراجعة",
            "👥 إدارة العملاء والديون",
            "💳 دراسة التمويل والالتزامات",
            "🤖 مساعد الذكاء الاصطناعي الشامل",
            "🧑‍💼 إدارة الموظفين والعمولات",
            "🏦 الخزينة والبنك والشبكة",
            "💰 توزيع أرباح الشركاء",
            "📈 التقارير المالية الختامية",
            "⚙️ إعدادات الشركة والشعار والروابط",
        ]
    elif "شريك" in role:
        menu_options = [
            "📊 لوحة التحكم والمؤشرات",
            "💰 توزيع أرباح الشركاء",
            "📈 التقارير المالية الختامية",
            "🤖 مساعد الذكاء الاصطناعي الشامل",
            "📖 دفتر اليومية العامة",
            "⚖️ ميزان المراجعة",
        ]
    else:
        menu_options = [
            "📊 لوحة الموظف وعمولاتي",
            "🔔 تنبيهات الاستحقاق والواتساب",
            "📝 سندات القبض والصرف",
            "👥 إدارة العملاء والديون",
            "💳 دراسة التمويل والالتزامات",
            "📖 دفتر اليومية العامة",
        ]
    menu = st.radio("الخيارات المتاحة:", menu_options, key="main_menu_radio")

st.markdown(
    f"<div class='smak-bar'>🏛️ {tenant_data['name']} &nbsp;|&nbsp; واجهة محاسبية بنمط سماك &nbsp;|&nbsp; {active_lic_note}</div>",
    unsafe_allow_html=True,
)

try:
    if menu == "📊 لوحة التحكم والمؤشرات":
        st.title("📊 لوحة التحكم والملخص المالي للمنشأة")
        total_debts = sum(float(c.get("total_debt", 0.0)) for c in tenant_data["clients"])
        total_paid = sum(float(c.get("paid", 0.0)) for c in tenant_data["clients"])
        remaining_debts = sum(float(c.get("remaining", 0.0)) for c in tenant_data["clients"])
        cash_bal = float(tenant_data["chart"].get("1101001", {}).get("balance", 0.0))
        bank_bal = float(tenant_data["chart"].get("1102001", {}).get("balance", 0.0))
        net_bal = float(tenant_data["chart"].get("1102002", {}).get("balance", 0.0))

        c1, c2, c3, c4 = st.columns(4)
        c1.markdown(f"<div class='metric-card'><h4 style='color:#1e3a8a; margin:0;'>إجمالي الديون</h4><h2 style='margin:10px 0;'>{total_debts:,.2f} {cur}</h2><small>قيد المتابعة</small></div>", unsafe_allow_html=True)
        pct_paid = (total_paid / total_debts * 100) if total_debts > 0 else 0.0
        c2.markdown(f"<div class='metric-card' style='border-right-color:#10b981;'><h4 style='color:#10b981; margin:0;'>المحصل والمسدد</h4><h2 style='margin:10px 0;'>{total_paid:,.2f} {cur}</h2><small>بنسبة تحصيل {pct_paid:.1f}%</small></div>", unsafe_allow_html=True)
        c3.markdown(f"<div class='metric-card' style='border-right-color:#ef4444;'><h4 style='color:#ef4444; margin:0;'>المتبقي المستحق</h4><h2 style='margin:10px 0;'>{remaining_debts:,.2f} {cur}</h2><small>ديون جارية</small></div>", unsafe_allow_html=True)
        c4.markdown(f"<div class='metric-card' style='border-right-color:#f59e0b;'><h4 style='color:#f59e0b; margin:0;'>إجمالي السيولة</h4><h2 style='margin:10px 0;'>{cash_bal + bank_bal + net_bal:,.2f} {cur}</h2><small>صندوق + بنك + شبكة</small></div>", unsafe_allow_html=True)

        st.markdown("---")
        col_chan1, col_chan2, col_chan3 = st.columns(3)
        col_chan1.info(f"💵 الصندوق (كاش): {cash_bal:,.2f} {cur}")
        col_chan2.success(f"🏦 الحساب البنكي: {bank_bal:,.2f} {cur}")
        col_chan3.warning(f"📶 حساب الشبكة (مدى): {net_bal:,.2f} {cur}")

        st.markdown("---")
        if tenant_data["vouchers"]:
            st.dataframe(pd.DataFrame(tenant_data["vouchers"]), use_container_width=True)
        else:
            st.info("لا توجد سندات مسجلة حتى الآن.")

    elif menu == "🔔 تنبيهات الاستحقاق والواتساب":
        st.title("🔔 تنبيهات مواعيد الاستحقاق وإرسال تنبيهات الواتساب للعملاء")
        if not tenant_data["clients"]:
            st.info("لا يوجد عملاء مسجلون حالياً.")
        else:
            today_d = date.today()
            alert_rows = []
            for c in tenant_data["clients"]:
                rem = float(c.get("remaining", 0.0))
                due_str = str(c.get("due_date", str(today_d)))
                days_left = (parse_date_safe(due_str) - today_d).days
                if rem > 0:
                    alert_state = (
                        f"متأخر ({abs(days_left)} يوم)"
                        if days_left < 0
                        else (f"مستحق قريباً (خلال {days_left} يوم)" if days_left <= 3 else f"قادم (بعد {days_left} يوم)")
                    )
                    alert_rows.append(
                        {
                            "العميل": c["name"],
                            "الجوال": c.get("phone", ""),
                            "المتبقي": f"{rem:,.2f} {cur}",
                            "تاريخ الاستحقاق": due_str[:10],
                            "حالة التنبيه": alert_state,
                        }
                    )
            if alert_rows:
                st.dataframe(pd.DataFrame(alert_rows), use_container_width=True)
            else:
                st.success("جميع المديونيات مسددة ولا توجد مستحقات متبقية.")
            st.markdown("---")
            c_pick = st.selectbox("اختر العميل:", [c["name"] for c in tenant_data["clients"]])
            c_obj = next(c for c in tenant_data["clients"] if c["name"] == c_pick)
            default_msg = (
                f"السلام عليكم {c_obj['name']}، نذكركم من {tenant_data['name']} "
                f"بأن المبلغ المتبقي المستحق هو {float(c_obj.get('remaining', 0.0)):,.2f} {cur} "
                f"بتاريخ استحقاق {c_obj.get('due_date', str(today_d))}."
            )
            wa_msg = st.text_area("نص رسالة التنبيه:", value=default_msg, height=110)
            st.link_button("💬 فتح واتساب وإرسال التنبيه الآن", whatsapp_url(c_obj.get("phone", ""), wa_msg))

    elif menu == "📊 لوحة الموظف وعمولاتي":
        st.title(f"🧑‍💼 لوحة تحكم الموظف: {st.session_state.logged_user_name}")
        emp_obj = next(
            (
                e
                for e in tenant_data["employees"]
                if e["name"] == st.session_state.logged_user_name or e.get("email") == st.session_state.logged_user_name
            ),
            None,
        )
        if emp_obj:
            col_e1, col_e2, col_e3 = st.columns(3)
            col_e1.metric("إجمالي العمولات المستحقة", f"{float(emp_obj.get('total_earned_comm', 0.0)):,.2f} {cur}")
            col_e2.metric("طريقة الاحتساب", f"{emp_obj.get('comm_type', '')}")
            col_e3.metric("قيمة العمولة الأساسية", f"{emp_obj.get('comm_val', 0.0)}")
        my_vouchers = [
            v for v in tenant_data["vouchers"] if str(st.session_state.logged_user_name) in str(v.get("employee", ""))
        ]
        if my_vouchers:
            st.dataframe(pd.DataFrame(my_vouchers), use_container_width=True)
        else:
            st.info("لا توجد سندات مسجلة باسمك حتى الآن.")

    elif menu == "🌳 شجرة الحسابات":
        st.title("🌳 شجرة ودليل الحسابات المحاسبية")
        with st.expander("➕ إضافة حساب جديد"):
            with st.form("حساب_جديد"):
                code = st.text_input("رمز الحساب")
                name = st.text_input("اسم الحساب")
                acc_type = st.selectbox("نوع الحساب", ["أصول متداولة", "التزامات متداولة", "حقوق ملكية", "إيرادات", "مصروفات"])
                nature = st.selectbox("طبيعة الحساب", ["مدين", "دائن"])
                bal = st.number_input("الرصيد الافتتاحي", min_value=0.0)
                if st.form_submit_button("حفظ الحساب"):
                    if code.strip() and name.strip():
                        tenant_data["chart"][code.strip()] = {
                            "name": name.strip(),
                            "type": acc_type,
                            "balance_type": nature,
                            "opening_balance": float(bal),
                            "balance": float(bal),
                        }
                        rebuild_tenant_accounting(tenant_data)
                        st.success("تم الحفظ بنجاح.")
                        st.rerun()
        acc_rows = [
            {
                "الرمز": k,
                "اسم الحساب": v["name"],
                "التصنيف": v["type"],
                "الطبيعة": v["balance_type"],
                "الرصيد الافتتاحي": float(v.get("opening_balance", 0.0)),
                "الرصيد الحالي": float(v.get("balance", 0.0)),
            }
            for k, v in tenant_data["chart"].items()
        ]
        edited_acc = st.data_editor(pd.DataFrame(acc_rows), num_rows="dynamic", use_container_width=True, key="chart_editor")
        if st.button("💾 حفظ التعديلات / الحذف في شجرة الحسابات والأرصدة الافتتاحية"):
            new_chart = {}
            for _, r in edited_acc.iterrows():
                c_code = str(r.get("الرمز", "")).strip()
                c_name = str(r.get("اسم الحساب", "")).strip()
                if c_code and c_name:
                    op_bal = float(r.get("الرصيد الافتتاحي", 0.0) or 0.0)
                    new_chart[c_code] = {
                        "name": c_name,
                        "type": r.get("التصنيف", "أصول متداولة"),
                        "balance_type": r.get("الطبيعة", "مدين"),
                        "opening_balance": op_bal,
                        "balance": op_bal,
                    }
            tenant_data["chart"] = new_chart
            rebuild_tenant_accounting(tenant_data)
            st.success("تم تحديث شجرة الحسابات وإعادة ترحيل القيود!")
            st.rerun()

    elif menu == "📝 سندات القبض والصرف":
        st.title("📝 سندات القبض والصرف والفوترة الإلكترونية")
        tab1, tab2, tab3, tab4 = st.tabs(
            ["💵 سند قبض جديد", "💸 سند صرف جديد", "✏️ تعديل / حذف السندات", "📋 طباعة السندات والواتساب"]
        )
        with tab1:
            client_names = [c["name"] for c in tenant_data["clients"]]
            if not client_names:
                st.warning("يرجى إضافة عميل أولاً من قائمة (إدارة العملاء والديون).")
            else:
                with st.form("سند_قبض"):
                    c_sel = st.selectbox("العميل", client_names)
                    amount_val = st.number_input("المبلغ المقبوض", min_value=1.0, value=1000.0)
                    pay_m = st.selectbox("طريقة السداد", ["الصندوق", "البنك", "الشبكة"])
                    beneficiary_choices = (
                        ["بدون عمولة"]
                        + [f"موظف: {e['name']}" for e in tenant_data["employees"]]
                        + [f"غير موظف: {ne['name']}" for ne in tenant_data.get("non_employees", [])]
                    )
                    benef_sel = (
                        st.selectbox("العمولة (موظف / غير موظف / بدون عمولة)", beneficiary_choices)
                        if role != "موظف تحصيل"
                        else f"موظف: {st.session_state.logged_user_name}"
                    )
                    custom_comm_mode = st.selectbox(
                        "طريقة احتساب العمولة لهذا السند:",
                        ["تلقائي حسب إعداد المنفذ", "مبلغ مالي ثابت (مثال: 1 ر.س من 5 ر.س)", "بدون عمولة (0 ر.س)"],
                    )
                    col_c1, col_c2 = st.columns(2)
                    total_deal_comm = col_c1.number_input("إجمالي عمولة العملية (ر.س)", min_value=0.0, value=0.0, step=1.0)
                    fixed_benef_comm = col_c2.number_input("مبلغ عمولة الموظف / غير الموظف (ر.س)", min_value=0.0, value=0.0, step=1.0)
                    notes_val = st.text_input("البيان", "قسط سداد مديونية")
                    date_val = st.date_input("التاريخ", datetime.now())
                    if st.form_submit_button("حفظ وترحيل سند القبض"):
                        comm_amt = 0.0
                        display_benef = "بدون عمولة"
                        if custom_comm_mode != "بدون عمولة (0 ر.س)" and benef_sel != "بدون عمولة":
                            display_benef = benef_sel
                            if custom_comm_mode == "مبلغ مالي ثابت (مثال: 1 ر.س من 5 ر.س)":
                                comm_amt = float(fixed_benef_comm)
                            elif benef_sel.startswith("موظف: "):
                                emp_n = benef_sel.replace("موظف: ", "", 1)
                                emp_obj = next((e for e in tenant_data["employees"] if e["name"] == emp_n), None)
                                if emp_obj:
                                    if emp_obj["comm_type"] == "مبلغ مقطوع":
                                        comm_amt = float(emp_obj["comm_val"])
                                    elif emp_obj["comm_type"] == "نسبة مئوية":
                                        comm_amt = amount_val * (float(emp_obj["comm_val"]) / 100.0)
                                    elif emp_obj["comm_type"] == "مبلغ + نسبة":
                                        comm_amt = float(emp_obj["comm_val"]) + (
                                            amount_val * (float(emp_obj.get("comm_pct", 0.0)) / 100.0)
                                        )
                                    emp_obj["total_earned_comm"] = float(emp_obj.get("total_earned_comm", 0.0)) + comm_amt
                            elif benef_sel.startswith("غير موظف: "):
                                ne_n = benef_sel.replace("غير موظف: ", "", 1)
                                ne_obj = next((ne for ne in tenant_data.get("non_employees", []) if ne["name"] == ne_n), None)
                                if ne_obj:
                                    comm_amt = float(ne_obj.get("fixed_comm", 0.0))
                        pool_base = total_deal_comm if total_deal_comm > 0 else amount_val
                        rem_for_partners = max(0.0, pool_base - comm_amt)
                        bank_code = "1101001" if pay_m == "الصندوق" else ("1102001" if pay_m == "البنك" else "1102002")
                        v_id = f"REC-{len(tenant_data['vouchers']) + 1:03d}"
                        tenant_data["vouchers"].append(
                            {
                                "id": v_id,
                                "date": str(date_val),
                                "type": "سند قبض",
                                "client": c_sel,
                                "amount": float(amount_val),
                                "payment_method": pay_m,
                                "bank_acc": bank_code,
                                "employee": display_benef,
                                "partner_exp": "",
                                "emp_comm": float(comm_amt),
                                "total_deal_comm": float(total_deal_comm),
                                "rem_for_partners": float(rem_for_partners),
                                "net_to_partners": float(amount_val - comm_amt),
                                "notes": notes_val,
                                "posted": True,
                            }
                        )
                        if comm_amt > 0 or total_deal_comm > 0:
                            tenant_data["commissions"].append(
                                {
                                    "voucher_id": v_id,
                                    "date": str(date_val),
                                    "client": c_sel,
                                    "beneficiary": display_benef,
                                    "total_comm": float(total_deal_comm),
                                    "benef_comm": float(comm_amt),
                                    "partners_share_pool": float(rem_for_partners),
                                    "notes": notes_val,
                                }
                            )
                        rebuild_tenant_accounting(tenant_data)
                        st.success(f"تم حفظ السند {v_id} بنجاح!")
                        st.rerun()

        with tab2:
            partner_names = [""] + [p["name"] for p in tenant_data["partners"]]
            with st.form("سند_صرف"):
                payee = st.text_input("المستفيد")
                amt_s = st.number_input("المبلغ", min_value=1.0, value=500.0)
                from_acc = st.selectbox("الصرف من:", ["1101001 - صندوق النقدية الرئيسي", "1102001 - الحساب البنكي الرئيسي", "1102002 - حساب الشبكة (مدى)"])
                exp_choices = [f"{k} - {v['name']}" for k, v in tenant_data["chart"].items() if k.startswith(("5", "2", "3"))]
                to_acc = st.selectbox("الحساب المدين (نوع المصروف):", exp_choices if exp_choices else ["5101002 - مصروفات إدارية وتشغيلية"])
                partner_payer = st.selectbox("مصروف دفعه شريك (لتقرير الشركاء):", partner_names)
                notes_s = st.text_input("البيان ")
                date_s = st.date_input("التاريخ ", datetime.now())
                if st.form_submit_button("حفظ وترحيل سند الصرف"):
                    from_code = from_acc.split(" - ")[0]
                    to_code = to_acc.split(" - ")[0]
                    v_id = f"PAY-{len(tenant_data['vouchers']) + 1:03d}"
                    tenant_data["vouchers"].append(
                        {
                            "id": v_id,
                            "date": str(date_s),
                            "type": "سند صرف",
                            "client": payee,
                            "amount": float(amt_s),
                            "payment_method": from_acc.split(" - ")[1],
                            "bank_acc": from_code,
                            "debit_acc": to_code,
                            "employee": st.session_state.logged_user_name,
                            "partner_exp": partner_payer,
                            "emp_comm": 0.0,
                            "net_to_partners": 0.0,
                            "notes": notes_s,
                            "posted": True,
                        }
                    )
                    rebuild_tenant_accounting(tenant_data)
                    st.success(f"تم حفظ السند {v_id} وترحيله!")
                    st.rerun()

        with tab3:
            if tenant_data["vouchers"]:
                edited_v = st.data_editor(pd.DataFrame(tenant_data["vouchers"]), num_rows="dynamic", use_container_width=True, key="vouchers_editor")
                if st.button("💾 حفظ التعديلات / الحذف على السندات"):
                    tenant_data["vouchers"] = edited_v.to_dict(orient="records")
                    rebuild_tenant_accounting(tenant_data)
                    st.success("تم تحديث السندات وإعادة الترحيل!")
                    st.rerun()
            else:
                st.info("لا توجد سندات للتعديل أو الحذف.")

        with tab4:
            if tenant_data["vouchers"]:
                v_sel_id = st.selectbox("اختر السند للاستعراض والطباعة / الإشعار:", [v["id"] for v in tenant_data["vouchers"]])
                v_data = next(v for v in tenant_data["vouchers"] if v["id"] == v_sel_id)
                st.markdown(
                    f'<div class="receipt-box"><table style="width:100%; border-collapse: collapse;"><tr>'
                    f'<td style="text-align:right; font-weight:bold; font-size:18px;">{tenant_data["name"]}</td>'
                    f'<td style="text-align:left;"><img src="{tenant_data["logo"]}" width="50"></td></tr></table>'
                    f'<hr style="border: 1px dashed #1e3a8a;">'
                    f'<h3 style="text-align:center; color:#1e3a8a;">{str(v_data["type"]).upper()} (رقم: {v_data["id"]})</h3>'
                    f'<p><b>التاريخ:</b> {v_data["date"]}</p>'
                    f'<p><b>العميل / المستلم:</b> {v_data["client"]}</p>'
                    f'<p><b>المبلغ:</b> {float(v_data["amount"]):,.2f} {cur}</p>'
                    f'<p><b>طريقة الدفع:</b> {v_data["payment_method"]}</p>'
                    f'<p><b>المنفذ / الموظف:</b> {v_data.get("employee", "")}</p>'
                    f'<p><b>البيان:</b> {v_data["notes"]}</p></div>',
                    unsafe_allow_html=True,
                )
                render_barcode_block(tenant_id, "VOUCHER", str(v_data["id"]), "الباركود الموحّد للسند المحاسبي")
                render_signature_block("توقيع المحاسب", "اعتماد المدير العام")
                client_phone = next((c["phone"] for c in tenant_data["clients"] if c["name"] == v_data["client"]), "")
                wa_txt = f"مرحباً {v_data['client']}، تم إصدار {v_data['type']} رقم {v_data['id']} بمبلغ {float(v_data['amount']):,.2f} {cur} من {tenant_data['name']}."
                col_b1, col_b2 = st.columns(2)
                with col_b1:
                    render_print_button("🖨️ طباعة السند")
                with col_b2:
                    st.link_button("💬 إرسال إشعار سداد عبر WhatsApp", whatsapp_url(client_phone, wa_txt))
            else:
                st.info("لا توجد سندات لعرضها.")

    elif menu == "📖 دفتر اليومية العامة":
        st.title("📖 دفتر اليومية العامة")
        render_print_button("🖨️ طباعة دفتر اليومية")
        if tenant_data["journal"]:
            df_j = pd.DataFrame(tenant_data["journal"])
            st.dataframe(
                df_j.rename(
                    columns={
                        "entry_id": "رقم القيد",
                        "date": "التاريخ",
                        "voucher_id": "المستند",
                        "acc_code": "الحساب",
                        "acc_name": "اسم الحساب",
                        "debit": "مدين",
                        "credit": "دائن",
                        "notes": "البيان",
                    }
                ),
                use_container_width=True,
            )
            render_barcode_block(tenant_id, "JOURNAL", str(date.today()), "الباركود الموحّد لدفتر اليومية")
        else:
            st.info("لا توجد قيود حالياً.")

    elif menu == "⚖️ ميزان المراجعة":
        st.title("⚖️ ميزان المراجعة بالأرصدة")
        render_print_button("🖨️ طباعة ميزان المراجعة")
        tb = [
            {
                "كود الحساب": k,
                "اسم الحساب": v["name"],
                "الرصيد الافتتاحي": float(v.get("opening_balance", 0.0)),
                "مجموع مدين": sum(j["debit"] for j in tenant_data["journal"] if j["acc_code"] == k),
                "مجموع دائن": sum(j["credit"] for j in tenant_data["journal"] if j["acc_code"] == k),
                "الرصيد الحالي": float(v.get("balance", 0.0)),
            }
            for k, v in tenant_data["chart"].items()
        ]
        st.dataframe(pd.DataFrame(tb), use_container_width=True)
        render_barcode_block(tenant_id, "TRIAL_BALANCE", str(date.today()), "الباركود الموحّد لميزان المراجعة")

    elif menu == "👥 إدارة العملاء والديون":
        st.title("👥 إدارة العملاء ومتابعة تحصيل الديون وكشف الحساب")
        t_c1, t_c2, t_c3 = st.tabs(["➕ تسجيل عميل وتعديل/حذف", "📄 كشف حساب عميل", "📥 إدخالات وعمليات العميل"])
        with t_c1:
            with st.expander("➕ تسجيل عميل مديونية جديد"):
                with st.form("عميل"):
                    c_name = st.text_input("اسم العميل")
                    c_phone = st.text_input("رقم الجوال", value="0500000000")
                    c_debt = st.number_input("إجمالي الدين", min_value=0.0)
                    c_comm = st.number_input("نسبة عمولة التحصيل للشركة (%)", min_value=0.0, value=10.0)
                    c_due = st.date_input("تاريخ الاستحقاق القادم", value=date.today() + timedelta(days=7))
                    if st.form_submit_button("حفظ"):
                        if c_name.strip():
                            code = f"1103{len(tenant_data['clients']) + 1:03d}"
                            tenant_data["chart"][code] = {
                                "name": f"ذمم - {c_name.strip()}",
                                "type": "أصول متداولة",
                                "balance_type": "مدين",
                                "opening_balance": float(c_debt),
                                "balance": float(c_debt),
                            }
                            tenant_data["clients"].append(
                                {
                                    "id": f"C{len(tenant_data['clients']) + 1:03d}",
                                    "name": c_name.strip(),
                                    "acc_code": code,
                                    "phone": c_phone,
                                    "total_debt": float(c_debt),
                                    "paid": 0.0,
                                    "remaining": float(c_debt),
                                    "commission_rate": float(c_comm),
                                    "due_date": str(c_due),
                                    "status": "نشط",
                                }
                            )
                            rebuild_tenant_accounting(tenant_data)
                            st.success("تم الحفظ بنجاح.")
                            st.rerun()
            if tenant_data["clients"]:
                edited_clients = st.data_editor(pd.DataFrame(tenant_data["clients"]), num_rows="dynamic", use_container_width=True, key="clients_editor")
                if st.button("💾 حفظ التعديلات / الحذف على العملاء"):
                    tenant_data["clients"] = edited_clients.to_dict(orient="records")
                    rebuild_tenant_accounting(tenant_data)
                    st.success("تم تحديث بيانات العملاء!")
                    st.rerun()
        with t_c2:
            if tenant_data["clients"]:
                sel_c = st.selectbox("اختر العميل لكشف الحساب:", [c["name"] for c in tenant_data["clients"]], key="stmt_client")
                c_rec = next(c for c in tenant_data["clients"] if c["name"] == sel_c)
                c_vouchers = [v for v in tenant_data["vouchers"] if v.get("client") == sel_c]
                render_print_button("🖨️ طباعة كشف حساب العميل")
                m1, m2, m3 = st.columns(3)
                m1.metric("إجمالي المديونية", f"{float(c_rec.get('total_debt', 0.0)):,.2f} {cur}")
                m2.metric("إجمالي المسدد / المقبوض", f"{float(c_rec.get('paid', 0.0)):,.2f} {cur}")
                m3.metric("المتبقي", f"{float(c_rec.get('remaining', 0.0)):,.2f} {cur}")
                if c_vouchers:
                    st.dataframe(pd.DataFrame(c_vouchers), use_container_width=True)
                render_barcode_block(tenant_id, "STATEMENT", str(c_rec.get("id", sel_c)), "الباركود الموحّد لكشف حساب العميل")
        with t_c3:
            if tenant_data["clients"]:
                sel_c_entry = st.selectbox("اختر العميل لإضافة إدخال / دفعة:", [c["name"] for c in tenant_data["clients"]], key="entry_client")
                with st.form("ادخال_عميل_سريع"):
                    e_amt = st.number_input("مبلغ الدفعة المحصلة من العميل", min_value=1.0, value=500.0)
                    e_pay = st.selectbox("قناة التحصيل", ["الصندوق", "البنك", "الشبكة"])
                    e_note = st.text_input("بيان الإدخال", "دفعة سداد عميل")
                    e_date = st.date_input("تاريخ الإدخال", datetime.now())
                    if st.form_submit_button("ترحيل إدخال العميل"):
                        b_code = "1101001" if e_pay == "الصندوق" else ("1102001" if e_pay == "البنك" else "1102002")
                        v_id = f"REC-{len(tenant_data['vouchers']) + 1:03d}"
                        tenant_data["vouchers"].append(
                            {
                                "id": v_id,
                                "date": str(e_date),
                                "type": "سند قبض",
                                "client": sel_c_entry,
                                "amount": float(e_amt),
                                "payment_method": e_pay,
                                "bank_acc": b_code,
                                "employee": "بدون عمولة",
                                "partner_exp": "",
                                "emp_comm": 0.0,
                                "net_to_partners": float(e_amt),
                                "notes": e_note,
                                "posted": True,
                            }
                        )
                        rebuild_tenant_accounting(tenant_data)
                        st.success(f"تم ترحيل الإدخال {v_id} لحساب العميل {sel_c_entry}.")
                        st.rerun()

    elif menu == "💳 دراسة التمويل والالتزامات":
        st.title("💳 التحقق من الأهلية ودراسة التمويل (يدوي + مستندات + ذكاء اصطناعي)")

        st.subheader("1️⃣ رفع مستندات التحقق (تعريف الراتب / برنت سمة / تقرير ملم)")
        u1, u2, u3 = st.columns(3)
        f_salary_cert = u1.file_uploader("تعريف راتب", type=["pdf", "png", "jpg", "jpeg", "txt", "csv"], key="doc_sal")
        f_simah = u2.file_uploader("برنت سمة (SIMAH)", type=["pdf", "png", "jpg", "jpeg", "txt", "csv"], key="doc_simah")
        f_elm = u3.file_uploader("تقرير ملم (ELM)", type=["pdf", "png", "jpg", "jpeg", "txt", "csv"], key="doc_elm")

        parsed_all = {}
        uploaded_names = []
        for tag, f_obj in [("تعريف الراتب", f_salary_cert), ("برنت سمة", f_simah), ("تقرير ملم", f_elm)]:
            if f_obj is not None:
                uploaded_names.append(f"{tag}: {f_obj.name}")
                parsed_all.update(parse_doc_metrics(extract_text_from_upload(f_obj)))

        if uploaded_names:
            st.success("المستندات المرفوعة: " + " | ".join(uploaded_names))
            if parsed_all:
                st.caption(f"استخراج أولي من المستندات: {parsed_all}")

        col_f1, col_f2 = st.columns(2)
        with col_f1:
            st.subheader("2️⃣ إدخال بيانات العميل يدويًا")
            client_name = st.text_input("اسم العميل", value="عميل جديد")
            default_basic = float(parsed_all.get("salary", 10000.0))
            default_commit = float(parsed_all.get("commitments", 3700.0))
            basic = st.number_input("الراتب الأساسي (ر.س)", min_value=0.0, value=default_basic, step=500.0)
            allowance = st.number_input("البدلات (ر.س)", min_value=0.0, value=2500.0, step=250.0)
            tot_inc = basic + allowance
            st.info(f"إجمالي الراتب: {tot_inc:,.2f} {cur}")
            bank_loan = st.number_input("قسط التمويل البنكي الحالي", min_value=0.0, value=default_commit * 0.65, step=250.0)
            car_loan = st.number_input("قسط السيارة / التزامات أخرى", min_value=0.0, value=default_commit * 0.35, step=250.0)
            tot_commit = bank_loan + car_loan
            simah_score = st.number_input(
                "درجة الائتمان في سمة (300 - 850)", min_value=0, max_value=850, value=int(parsed_all.get("simah_score", 720))
            )
            has_default = st.checkbox("يوجد تعثر أو متأخرات في سمة / ملم", value=bool(parsed_all.get("default_flag", False)))
            is_retiree = st.checkbox("متقاعد (سقف استقطاع استهلاكي 25%)")

        with col_f2:
            st.subheader("3️⃣ اختيار البنك أو شركة التمويل")
            entity_filter = st.radio("تصفية الجهات:", ["الكل", "البنوك المعتمدة فقط", "شركات التمويل فقط"], horizontal=True)
            if entity_filter == "البنوك المعتمدة فقط":
                entity_names = [k for k, v in FINANCE_ENTITIES.items() if v["category"] == "بنك"]
            elif entity_filter == "شركات التمويل فقط":
                entity_names = [k for k, v in FINANCE_ENTITIES.items() if v["category"] == "شركة تمويل"]
            else:
                entity_names = list(FINANCE_ENTITIES.keys())

            selected_entity = st.selectbox("اختر البنك أو الشركة:", entity_names)
            ent_cfg = FINANCE_ENTITIES[selected_entity]
            has_real_estate = st.checkbox("يشمل تمويل عقاري")
            tenure_months = st.slider(
                "مدة التمويل المطلوبة (بالأشهر)",
                min_value=12,
                max_value=int(ent_cfg["max_tenure_months"]),
                value=min(60, int(ent_cfg["max_tenure_months"])),
                step=6,
            )
            use_custom_apr = st.checkbox("تعديل معدل النسبة السنوية (APR) يدوياً")
            custom_apr = (
                st.number_input(
                    "معدل النسبة السنوية المخصص (%)", min_value=0.0, max_value=60.0, value=float(ent_cfg["base_apr"]), step=0.25
                )
                if use_custom_apr
                else None
            )

        offer = calculate_entity_offer(
            entity_name=selected_entity,
            tot_inc=tot_inc,
            tot_commit=tot_commit,
            has_real_estate=has_real_estate,
            tenure_months=tenure_months,
            custom_apr=custom_apr,
            is_retiree=is_retiree,
        )

        st.markdown("---")
        render_print_button("🖨️ طباعة تقرير الأهلية والتمويل")
        st.markdown(
            f'<div class="printable-report"><h3>📄 تقرير الأهلية والتمويل — {client_name} ({selected_entity})</h3></div>',
            unsafe_allow_html=True,
        )
        r1, r2, r3, r4 = st.columns(4)
        r1.metric("القسط الشهري المتاح", f"{offer['القسط الشهري المتاح']:,.2f} {cur}")
        r2.metric("صافي النازل للعميل", f"{offer['صافي النازل للعميل']:,.2f} {cur}")
        r3.metric("إجمالي الربح (الهامش)", f"{offer['إجمالي الربح']:,.2f} {cur}")
        r4.metric("إجمالي السداد", f"{offer['إجمالي السداد']:,.2f} {cur}")

        docs_summary = ", ".join(uploaded_names) if uploaded_names else "لم تُرفع مستندات بعد (اعتماد الإدخال اليدوي)"
        ai_text = ai_synthesize_analysis(
            "eligibility",
            tenant_data,
            {
                "client_name": client_name,
                "offer": offer,
                "tot_inc": tot_inc,
                "tot_commit": tot_commit,
                "docs_summary": docs_summary,
                "simah_score": simah_score,
                "has_default": has_default,
            },
        )
        st.markdown(f"<div class='ai-panel'>{ai_text.replace(chr(10), '<br>')}</div>", unsafe_allow_html=True)
        render_barcode_block(tenant_id, "ELIGIBILITY", f"{client_name}-{selected_entity}", "الباركود الموحّد لدراسة الأهلية")
        render_signature_block("معد الدراسة / المحاسب", "اعتماد المدير")

        if st.button("💾 حفظ هذه الدراسة في سجل التقييمات"):
            st.session_state.eligibility_records.append(
                {
                    "التاريخ": str(date.today()),
                    "العميل": client_name,
                    "الجهة": selected_entity,
                    "الأهلية": offer["الأهلية"],
                    "القسط": offer["القسط الشهري المتاح"],
                    "صافي النازل": offer["صافي النازل للعميل"],
                    "الربح": offer["إجمالي الربح"],
                    "سمة": simah_score,
                    "المستندات": docs_summary,
                }
            )
            st.success("تم حفظ الدراسة في السجل.")

        st.markdown("---")
        comp_rows = [
            calculate_entity_offer(
                entity_name=k,
                tot_inc=tot_inc,
                tot_commit=tot_commit,
                has_real_estate=has_real_estate,
                tenure_months=tenure_months,
                custom_apr=custom_apr if (use_custom_apr and k == selected_entity) else None,
                is_retiree=is_retiree,
            )
            for k in FINANCE_ENTITIES.keys()
        ]
        comp_df = pd.DataFrame(comp_rows)
        st.dataframe(comp_df, use_container_width=True)
        st.download_button(
            "📥 تحميل تقرير مقارنة الجهات التمويلية (CSV)",
            data=comp_df.to_csv(index=False).encode("utf-8-sig"),
            file_name="finance_comparison_sadad.csv",
            mime="text/csv",
        )

    elif menu == "🤖 مساعد الذكاء الاصطناعي الشامل":
        st.title("🤖 مساعد الذكاء الاصطناعي للمحاسبة والشركاء والتقارير")
        render_print_button("🖨️ طباعة تحليل الذكاء الاصطناعي")
        scope = st.selectbox("اختر مجال التحليل:", ["المحاسبة والميزان والسيولة", "إدارة وتقرير الشركاء", "التقارير الختامية والعمولات"])
        if scope == "المحاسبة والميزان والسيولة":
            txt = ai_synthesize_analysis("accounting", tenant_data, {})
        elif scope == "إدارة وتقرير الشركاء":
            txt = ai_synthesize_analysis("partners", tenant_data, {})
        else:
            txt = ai_synthesize_analysis("reports", tenant_data, {})
        st.markdown(f"<div class='printable-report'><div class='ai-panel'>{txt.replace(chr(10), '<br>')}</div></div>", unsafe_allow_html=True)
        render_barcode_block(tenant_id, "AI_REPORT", scope, "الباركود الموحّد لتحليل الذكاء الاصطناعي")
        render_signature_block("المحاسب", "المدير العام")

    elif menu == "🧑‍💼 إدارة الموظفين والعمولات":
        st.title("🧑‍💼 إدارة الموظفين وغير الموظفين والعمولات")
        t_e1, t_e2 = st.tabs(["الموظفون", "غير الموظفين (وسطاء / متعاونون)"])
        with t_e1:
            with st.expander("➕ إضافة موظف"):
                with st.form("موظف_جديد"):
                    e_name = st.text_input("اسم الموظف")
                    e_email = st.text_input("البريد الإلكتروني للدخول")
                    e_pass = st.text_input("كلمة المرور", value="123")
                    e_role = st.text_input("المسمى الوظيفي", value="مسؤول تحصيل")
                    c_type = st.selectbox("نوع العمولة", ["مبلغ مقطوع", "نسبة مئوية", "مبلغ + نسبة", "بدون عمولة"])
                    c_val = st.number_input("قيمة المبلغ المقطوع / النسبة الأساسية", min_value=0.0, value=1.0, step=0.5)
                    c_pct = st.number_input("نسبة إضافية % (إن وجدت)", min_value=0.0, value=0.0, step=0.5)
                    if st.form_submit_button("حفظ الموظف"):
                        if e_name.strip():
                            tenant_data["employees"].append(
                                {
                                    "id": f"EMP{len(tenant_data['employees']) + 1:02d}",
                                    "name": e_name.strip(),
                                    "email": e_email.strip(),
                                    "password": e_pass,
                                    "role": e_role.strip(),
                                    "comm_type": c_type,
                                    "comm_val": float(c_val),
                                    "comm_pct": float(c_pct),
                                    "total_earned_comm": 0.0,
                                }
                            )
                            st.success("تمت إضافة الموظف.")
                            st.rerun()
            if tenant_data["employees"]:
                ed_emp = st.data_editor(pd.DataFrame(tenant_data["employees"]), num_rows="dynamic", use_container_width=True, key="emp_editor")
                if st.button("💾 حفظ تعديلات الموظفين"):
                    tenant_data["employees"] = ed_emp.to_dict(orient="records")
                    st.success("تم حفظ التعديلات.")
        with t_e2:
            with st.expander("➕ إضافة شخص غير موظف (وسيط / متعاون)"):
                with st.form("غير_موظف_جديد"):
                    ne_name = st.text_input("الاسم")
                    ne_phone = st.text_input("رقم الجوال")
                    ne_comm = st.number_input("عمولة ثابتة للعملية (ر.س)", min_value=0.0, value=1.0, step=0.5)
                    if st.form_submit_button("حفظ"):
                        if ne_name.strip():
                            tenant_data["non_employees"].append({"name": ne_name.strip(), "phone": ne_phone.strip(), "fixed_comm": float(ne_comm)})
                            st.success("تمت الإضافة.")
                            st.rerun()
            if tenant_data.get("non_employees"):
                ed_ne = st.data_editor(pd.DataFrame(tenant_data["non_employees"]), num_rows="dynamic", use_container_width=True, key="ne_editor")
                if st.button("💾 حفظ تعديلات غير الموظفين"):
                    tenant_data["non_employees"] = ed_ne.to_dict(orient="records")
                    st.success("تم حفظ التعديلات.")
        if tenant_data.get("commissions"):
            st.markdown("---")
            st.dataframe(pd.DataFrame(tenant_data["commissions"]), use_container_width=True)

    elif menu == "🏦 الخزينة والبنك والشبكة":
        st.title("🏦 أرصدة الخزينة والبنك والشبكة")
        for code in ["1101001", "1102001", "1102002"]:
            acc = tenant_data["chart"].get(code)
            if acc:
                st.metric(f"{code} - {acc['name']}", f"{float(acc.get('balance', 0.0)):,.2f} {cur}")

    elif menu == "💰 توزيع أرباح الشركاء":
        st.title("💰 الشركاء وتقرير توزيع الأرباح والمصروفات وروابط الاطلاع")
        render_print_button("🖨️ طباعة تقرير الشركاء")
        if "شريك" not in role:
            with st.expander("➕ إضافة شريك جديد"):
                with st.form("شريك_جديد"):
                    p_name = st.text_input("اسم الشريك")
                    p_phone = st.text_input("رقم جوال الشريك (لإرسال رابط الاطلاع عبر واتساب)")
                    p_share = st.number_input("نسبة توزيع الأرباح %", min_value=0.0, max_value=100.0, value=50.0, step=1.0)
                    p_cap = st.number_input("رأس المال (ر.س)", min_value=0.0, value=0.0, step=1000.0)
                    p_withdrawn = st.number_input("مسحوبات سابقة (ر.س)", min_value=0.0, value=0.0, step=500.0)
                    if st.form_submit_button("حفظ الشريك"):
                        if p_name.strip():
                            p_code = f"3101{len(tenant_data['partners']) + 1:03d}"
                            tenant_data["chart"][p_code] = {
                                "name": f"رأس مال الشريك ({p_name.strip()})",
                                "type": "حقوق ملكية",
                                "balance_type": "دائن",
                                "opening_balance": float(p_cap),
                                "balance": float(p_cap),
                            }
                            tenant_data["partners"].append(
                                {
                                    "name": p_name.strip(),
                                    "phone": p_phone.strip(),
                                    "acc_code": p_code,
                                    "share_pct": float(p_share),
                                    "capital": float(p_cap),
                                    "withdrawn": float(p_withdrawn),
                                }
                            )
                            rebuild_tenant_accounting(tenant_data)
                            st.success("تمت إضافة الشريك.")
                            st.rerun()

        if tenant_data["partners"]:
            if "شريك" not in role:
                ed_p = st.data_editor(pd.DataFrame(tenant_data["partners"]), num_rows="dynamic", use_container_width=True, key="partners_editor")
                if st.button("💾 حفظ تعديلات الشركاء والنسب"):
                    tenant_data["partners"] = ed_p.to_dict(orient="records")
                    st.success("تم حفظ نسب توزيع الأرباح وبيانات الشركاء.")
                    st.rerun()
            total_share = sum(float(p.get("share_pct", 0.0)) for p in tenant_data["partners"])
            if abs(total_share - 100.0) > 0.01:
                st.warning(f"⚠️ مجموع نسب الشركاء حالياً = {total_share:.2f}% (يفضل أن يكون 100%).")
            rev_tot = sum(float(v.get("balance", 0.0)) for k, v in tenant_data["chart"].items() if k.startswith("4"))
            exp_tot = sum(float(v.get("balance", 0.0)) for k, v in tenant_data["chart"].items() if k.startswith("5"))
            net_profit = rev_tot - exp_tot
            rep_rows = []
            for p in tenant_data["partners"]:
                p_name = p["name"]
                pct = float(p.get("share_pct", 0.0))
                cap = float(p.get("capital", tenant_data["chart"].get(p.get("acc_code", ""), {}).get("balance", 0.0)))
                withdrawn = float(p.get("withdrawn", 0.0))
                paid_exp = sum(float(v.get("amount", 0.0)) for v in tenant_data["vouchers"] if v.get("type") == "سند صرف" and v.get("partner_exp") == p_name)
                profit_share = net_profit * (pct / 100.0)
                rep_rows.append(
                    {
                        "الشريك": p_name,
                        "نسبة الأرباح %": pct,
                        "رأس المال": cap,
                        "حصة الأرباح": round(profit_share, 2),
                        "مصروفات صرفها الشريك": round(paid_exp, 2),
                        "المسحوبات": round(withdrawn, 2),
                        "صافي المستحق": round(profit_share + paid_exp - withdrawn, 2),
                    }
                )
            st.markdown("<div class='printable-report'>", unsafe_allow_html=True)
            st.dataframe(pd.DataFrame(rep_rows), use_container_width=True)
            render_barcode_block(tenant_id, "PARTNERS", str(date.today()), "الباركود الموحّد لتقرير الشركاء")
            render_signature_block("المحاسب القانوني / المالي", "اعتماد الشركاء والمدير")
            st.markdown("</div>", unsafe_allow_html=True)
            s_link = tenant_data.get("share_link", "https://gdp-dashboard-7pagcfzag6b.streamlit.app/")
            st.code(s_link, language="text")
            pick_p = st.selectbox("اختر الشريك لإرسال رابط الاطلاع والتقرير عبر واتساب:", [p["name"] for p in tenant_data["partners"]])
            p_obj = next(p for p in tenant_data["partners"] if p["name"] == pick_p)
            p_msg = f"مرحباً {p_obj['name']}، هذا رابط الاطلاع على تقارير {tenant_data['name']} (نسبة الشراكة {p_obj.get('share_pct', 0)}%): {s_link}"
            st.link_button("📲 إرسال رابط الشريك عبر WhatsApp", whatsapp_url(p_obj.get("phone", ""), p_msg))
        else:
            st.info("لا يوجد شركاء مضافون بعد.")

    elif menu == "📈 التقارير المالية الختامية":
        st.title("📈 التقارير المالية الختامية وتصدير البيانات")
        render_print_button("🖨️ طباعة التقارير الختامية")
        rev = sum(float(v.get("balance", 0.0)) for k, v in tenant_data["chart"].items() if k.startswith("4"))
        exp = sum(float(v.get("balance", 0.0)) for k, v in tenant_data["chart"].items() if k.startswith("5"))
        assets = sum(float(v.get("balance", 0.0)) for k, v in tenant_data["chart"].items() if k.startswith("1"))
        liab = sum(float(v.get("balance", 0.0)) for k, v in tenant_data["chart"].items() if k.startswith("2"))
        eq = sum(float(v.get("balance", 0.0)) for k, v in tenant_data["chart"].items() if k.startswith("3"))
        st.markdown("<div class='printable-report'>", unsafe_allow_html=True)
        c1, c2, c3 = st.columns(3)
        c1.metric("إجمالي الإيرادات", f"{rev:,.2f} {cur}")
        c2.metric("إجمالي المصروفات", f"{exp:,.2f} {cur}")
        c3.metric("صافي الربح / الخسارة", f"{rev - exp:,.2f} {cur}")
        st.markdown("---")
        c4, c5, c6 = st.columns(3)
        c4.metric("إجمالي الأصول", f"{assets:,.2f} {cur}")
        c5.metric("إجمالي الالتزامات", f"{liab:,.2f} {cur}")
        c6.metric("حقوق الملكية", f"{eq:,.2f} {cur}")
        render_barcode_block(tenant_id, "FINAL_REPORTS", str(date.today()), "الباركود الموحّد للتقارير الختامية")
        render_signature_block("المحاسب", "المدير العام")
        st.markdown("</div>", unsafe_allow_html=True)
        if tenant_data["vouchers"]:
            st.download_button(
                "📥 تحميل السندات (CSV)",
                data=pd.DataFrame(tenant_data["vouchers"]).to_csv(index=False).encode("utf-8-sig"),
                file_name="vouchers_sadad.csv",
                mime="text/csv",
            )

    elif menu == "⚙️ إعدادات الشركة والشعار والروابط":
        st.title("⚙️ إعدادات الشركة والشعار وحساب المحاسب والروابط")
        with st.form("company_settings_form"):
            new_name = st.text_input("اسم الشركة / المكتب", value=tenant_data["name"])
            new_logo_url = st.text_input("رابط الشعار (URL)", value=tenant_data["logo"])
            uploaded_logo = st.file_uploader("أو رفع ملف شعار جديد (PNG / JPG)", type=["png", "jpg", "jpeg"])
            new_acc_email = st.text_input("بريد يوزر المحاسب", value=tenant_data.get("accountant_email", "acc@sadad.sa"))
            new_acc_pass = st.text_input("كلمة مرور يوزر المحاسب", value=tenant_data.get("accountant_pass", "123456"))
            new_share_link = st.text_input("رابط الدخول والاطلاع للشركاء", value=tenant_data.get("share_link", "https://gdp-dashboard-7pagcfzag6b.streamlit.app/"))
            if st.form_submit_button("💾 حفظ إعدادات الشركة"):
                tenant_data["name"] = new_name.strip() or tenant_data["name"]
                tenant_data["accountant_email"] = new_acc_email.strip()
                tenant_data["accountant_pass"] = new_acc_pass
                tenant_data["share_link"] = new_share_link.strip()
                if uploaded_logo is not None:
                    b64 = base64.b64encode(uploaded_logo.getvalue()).decode()
                    mime = uploaded_logo.type or "image/png"
                    tenant_data["logo"] = f"data:{mime};base64,{b64}"
                elif new_logo_url.strip():
                    tenant_data["logo"] = new_logo_url.strip()
                st.session_state.logged_user_name = tenant_data["name"]
                st.success("تم حفظ إعدادات الشركة والشعار والروابط بنجاح!")
                st.rerun()
        render_barcode_block(tenant_id, "COMPANY_ID", tenant_id, "الباركود الموحّد لهوية المنشأة")
except Exception as err:
    st.error(f"حدث خطأ غير متوقع وتم احتواؤه بأمان: {err}")
    st.info("يمكنك إعادة تحميل الصفحة أو العودة إلى لوحة التحكم.")
