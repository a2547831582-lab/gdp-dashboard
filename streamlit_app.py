import base64
from datetime import date, datetime, timedelta
import hashlib
import io
import json
import os
import re
import urllib.parse
import urllib.request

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


def build_printable_html(title: str, company_name: str, barcode_code: str, body_html: str) -> str:
    return f"""<!DOCTYPE html>
<html lang="ar" dir="rtl">
<head>
<meta charset="utf-8">
<title>{title}</title>
<style>
  body {{ font-family: Tahoma, Arial, sans-serif; direction: rtl; background: #fff; color: #0f172a; padding: 24px; }}
  .hdr {{ display: flex; justify-content: space-between; border-bottom: 2px solid #1e3a8a; padding-bottom: 12px; margin-bottom: 18px; }}
  .box {{ border: 1px solid #cbd5e1; border-radius: 10px; padding: 16px; margin-bottom: 16px; }}
  table {{ width: 100%; border-collapse: collapse; margin-top: 12px; font-size: 13px; }}
  th, td {{ border: 1px solid #cbd5e1; padding: 8px; text-align: right; }}
  th {{ background: #f1f5f9; }}
  .sigs {{ display: flex; justify-content: space-between; margin-top: 32px; }}
  .sig {{ width: 45%; text-align: center; border-top: 1px dashed #64748b; padding-top: 8px; }}
  .print-btn {{ background: #0f172a; color: #fff; border: none; padding: 10px 18px; border-radius: 8px; cursor: pointer; font-weight: bold; }}
  @media print {{ .print-btn {{ display: none; }} }}
</style>
</head>
<body>
  <button class="print-btn" onclick="window.print()">طباعة الآن</button>
  <div class="hdr">
    <div><h2>{company_name}</h2><div>{title}</div></div>
    <div style="text-align:left;"><div>التاريخ: {date.today()}</div><div style="font-family:monospace;">{barcode_code}</div></div>
  </div>
  <div class="box">{body_html}</div>
  <div class="sigs">
    <div class="sig">المحاسب / معد التقرير<br><br>________________</div>
    <div class="sig">المدير العام / الاعتماد<br><br>________________</div>
  </div>
</body>
</html>"""


def render_print_actions(
    key_prefix: str,
    title: str,
    company_name: str,
    tenant_id: str,
    doc_type: str,
    ref_id: str,
    body_html: str,
    plain_text: str,
) -> None:
    barcode_code = build_barcode_code(tenant_id, doc_type, ref_id)
    html_doc = build_printable_html(title, company_name, barcode_code, body_html)
    c1, c2 = st.columns(2)
    with c1:
        st.download_button(
            "🖨️ تحميل تقرير قابل للطباعة (HTML)",
            data=html_doc.encode("utf-8"),
            file_name=f"{doc_type.lower()}_{ref_id}.html",
            mime="text/html",
            key=f"{key_prefix}_html_dl",
        )
    with c2:
        st.download_button(
            "📄 تحميل نسخة نصية (TXT)",
            data=plain_text.encode("utf-8-sig"),
            file_name=f"{doc_type.lower()}_{ref_id}.txt",
            mime="text/plain",
            key=f"{key_prefix}_txt_dl",
        )


def render_signature_block(left_title: str = "المحاسب", right_title: str = "المدير العام") -> None:
    st.markdown(
        f'<div class="sig-grid"><div class="sig-box"><b>{left_title}</b><br><br>_________________</div>'
        f'<div class="sig-box"><b>{right_title}</b><br><br>_________________</div></div>',
        unsafe_allow_html=True,
    )


def extract_text_from_upload(uploaded_file) -> tuple[str, str]:
    if uploaded_file is None:
        return "", "لم يتم رفع ملف"
    raw = uploaded_file.getvalue()
    name = (uploaded_file.name or "").lower()

    if name.endswith((".txt", ".csv", ".json", ".log")):
        return raw.decode("utf-8", errors="ignore"), "قراءة نصية مباشرة"

    if name.endswith(".pdf"):
        try:
            import fitz  # type: ignore

            doc = fitz.open(stream=raw, filetype="pdf")
            txt = "\n".join((page.get_text("text") or "") for page in doc)
            if txt.strip():
                return txt, "استخراج PDF عبر PyMuPDF"
        except Exception:
            pass
        try:
            from pypdf import PdfReader  # type: ignore

            reader = PdfReader(io.BytesIO(raw))
            txt = "\n".join((p.extract_text() or "") for p in reader.pages)
            if txt.strip():
                return txt, "استخراج PDF عبر pypdf"
        except Exception:
            pass
        return (
            "",
            "ملف PDF قد يكون مصوراً (Scan) أو محمياً بدون طبقة نصية؛ الصق نص التعريف في حقل المراجعة بالأسفل.",
        )

    matches = re.findall(r"[A-Za-z0-9\u0600-\u06FF.,:/\-]{3,}", raw.decode("latin-1", errors="ignore"))
    return " ".join(matches[:500]), "استخراج أولي من ملف مرفق"


def parse_doc_metrics(doc_text: str) -> dict:
    info = {}
    if not doc_text:
        return info

    name_m = re.search(
        r"(?:الاسم|المشترك|الموظف|العميل|name)\s*[:：\-]?\s*([\u0600-\u06FFa-zA-Z]{2,}(?:\s+[\u0600-\u06FFa-zA-Z]{2,}){1,3})",
        doc_text,
        re.I,
    )
    if name_m:
        candidate = name_m.group(1).strip()
        if not any(bad in candidate for bad in ["التأمينات", "الاجتماعية", "تعريف", "الراتب", "شهادة"]):
            info["client_name"] = candidate

    basic_m = re.search(r"(?:الراتب\s*الأساسي|الأجر\s*الأساسي|basic\s*salary)[^\d]{0,25}([\d,]+(?:\.\d+)?)", doc_text, re.I)
    if basic_m:
        try:
            info["basic_salary"] = float(basic_m.group(1).replace(",", ""))
        except ValueError:
            pass

    allow_m = re.search(r"(?:بدل\s*السكن|البدلات|allowance)[^\d]{0,25}([\d,]+(?:\.\d+)?)", doc_text, re.I)
    if allow_m:
        try:
            info["allowance"] = float(allow_m.group(1).replace(",", ""))
        except ValueError:
            pass

    salary_m = re.search(r"(?:إجمالي\s*الراتب|الراتب|الأجر\s*الخاضع|salary)[^\d]{0,25}([\d,]+(?:\.\d+)?)", doc_text, re.I)
    if salary_m and "basic_salary" not in info:
        try:
            info["basic_salary"] = float(salary_m.group(1).replace(",", ""))
        except ValueError:
            pass

    commit_m = re.search(r"(?:التزامات|قسط|obligation|installment)[^\d]{0,25}([\d,]+(?:\.\d+)?)", doc_text, re.I)
    if commit_m:
        try:
            info["commitments"] = float(commit_m.group(1).replace(",", ""))
        except ValueError:
            pass

    score_m = re.search(r"(?:سمة|simah|score|ائتماني)[^\d]{0,25}(\d{3})", doc_text, re.I)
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


def get_configured_ai_key() -> tuple[str, str]:
    try:
        gemini_key = st.secrets.get("GEMINI_API_KEY", "") or os.environ.get("GEMINI_API_KEY", "")
        if gemini_key:
            return "gemini", str(gemini_key).strip()
    except Exception:
        pass
    try:
        openai_key = st.secrets.get("OPENAI_API_KEY", "") or os.environ.get("OPENAI_API_KEY", "")
        if openai_key:
            return "openai", str(openai_key).strip()
    except Exception:
        pass
    return "local", ""


def call_live_ai_or_fallback(prompt: str, fallback_text: str) -> tuple[str, str]:
    provider, api_key = get_configured_ai_key()
    if provider == "gemini" and api_key:
        try:
            url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent?key={urllib.parse.quote(api_key)}"
            payload = {"contents": [{"parts": [{"text": prompt}]}]}
            req = urllib.request.Request(
                url,
                data=json.dumps(payload).encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=15) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                parts = data.get("candidates", [{}])[0].get("content", {}).get("parts", [])
                text_out = "".join(p.get("text", "") for p in parts).strip()
                if text_out:
                    return text_out, "تحليل حي عبر Gemini API"
        except Exception:
            pass

    if provider == "openai" and api_key:
        try:
            req = urllib.request.Request(
                "https://api.openai.com/v1/chat/completions",
                data=json.dumps(
                    {
                        "model": "gpt-4o-mini",
                        "messages": [{"role": "user", "content": prompt}],
                        "temperature": 0.2,
                    }
                ).encode("utf-8"),
                headers={
                    "Content-Type": "application/json",
                    "Authorization": f"Bearer {api_key}",
                },
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=15) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                text_out = data.get("choices", [{}])[0].get("message", {}).get("content", "").strip()
                if text_out:
                    return text_out, "تحليل حي عبر OpenAI API"
        except Exception:
            pass

    return fallback_text, "تحليل فعلي من البيانات والمستندات المستخرجة (بدون مفتاح API خارجي)"


def ai_synthesize_analysis(mode: str, tenant_data: dict, payload: dict) -> tuple[str, str]:
    cur = tenant_data.get("currency", "ر.س")
    chart = tenant_data.get("chart", {})
    journal = tenant_data.get("journal", [])

    if mode == "eligibility":
        offer = payload["offer"]
        docs = payload["docs_summary"]
        extracted_excerpt = (payload.get("extracted_text") or "").strip()
        excerpt_preview = extracted_excerpt[:400] + ("..." if len(extracted_excerpt) > 400 else "") if extracted_excerpt else "لا يوجد نص مقروء من المستندات"

        lines = [
            f"### تقرير دراسة الأهلية — {payload.get('client_name', 'عميل')}",
            f"- **الجهة:** {offer['الجهة']} ({offer['النوع']}) — **{offer['الأهلية']}**",
            f"- **الدخل والالتزامات:** إجمالي الدخل **{payload['tot_inc']:,.2f} {cur}**، الالتزامات **{payload['tot_commit']:,.2f} {cur}**، نسبة الاستقطاع **{offer['نسبة الاستقطاع الحالية %']}%**",
            f"- **النتيجة التقديرية:** القسط المتاح **{offer['القسط الشهري المتاح']:,.2f} {cur}**، صافي النازل **{offer['صافي النازل للعميل']:,.2f} {cur}**، إجمالي الربح **{offer['إجمالي الربح']:,.2f} {cur}**",
            f"- **المستندات:** {docs}",
            f"- **مقتطف من المستند المقروء:** {excerpt_preview}",
        ]
        if payload.get("simah_score", 0) and payload["simah_score"] < 650:
            lines.append("- **ملاحظة ائتمانية:** درجة سمة أقل من 650؛ يُنصح بمراجعة المتأخرات قبل التقديم.")
        if payload.get("has_default"):
            lines.append("- **تنبيه تعثر:** يوجد مؤشر تعثر أو متأخرات في المستند/الإدخال.")
        if not extracted_excerpt and payload.get("has_upload"):
            lines.append("- **تنبيه قراءة الملف:** الملف المرفوع لم يُستخرج منه نص مباشر؛ يُفضّل إدخال البيانات من التعريف أو لصق نصه في حقل المراجعة.")

        fallback = "\n".join(lines)
        prompt = (
            f"حلل أهلية العميل {payload.get('client_name')} باللغة العربية بشكل مهني ومباشر: "
            f"الجهة {offer['الجهة']}، الدخل {payload['tot_inc']}، الالتزامات {payload['tot_commit']}، "
            f"القسط المتاح {offer['القسط الشهري المتاح']}، صافي النازل {offer['صافي النازل للعميل']}، "
            f"درجة سمة {payload.get('simah_score')}، تعثر={payload.get('has_default')}، "
            f"المستندات={docs}، مقتطف النص={excerpt_preview}."
        )
        return call_live_ai_or_fallback(prompt, fallback)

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
        fallback = "\n".join(
            [
                f"### قراءة المحاسبة — {tenant_data.get('name', '')}",
                f"- **اليومية:** مدين **{deb_sum:,.2f} {cur}**، دائن **{cre_sum:,.2f} {cur}**، الفرق **{diff:,.2f} {cur}**.",
                f"- **السيولة:** **{liq:,.2f} {cur}** (صندوق {cash:,.2f} + بنك {bank:,.2f} + شبكة {net:,.2f}).",
                f"- **النتيجة:** إيرادات **{rev:,.2f} {cur}**، مصروفات **{exp:,.2f} {cur}**، الصافي **{(rev - exp):,.2f} {cur}**.",
            ]
        )
        return call_live_ai_or_fallback(fallback, fallback)

    if mode == "partners":
        partners = tenant_data.get("partners", [])
        total_pct = sum(float(p.get("share_pct", 0.0)) for p in partners)
        rev = sum(float(v.get("balance", 0.0)) for k, v in chart.items() if k.startswith("4"))
        exp = sum(float(v.get("balance", 0.0)) for k, v in chart.items() if k.startswith("5"))
        net_p = rev - exp
        fallback = "\n".join(
            [
                "### تحليل الشركاء",
                f"- **عدد الشركاء:** {len(partners)} — **إجمالي النسب:** {total_pct:.2f}%",
                f"- **صافي الربح التقديري:** **{net_p:,.2f} {cur}**",
            ]
        )
        return call_live_ai_or_fallback(fallback, fallback)

    fallback = "### ملخص التقارير\n- البيانات جاهزة للتصدير والطباعة."
    return call_live_ai_or_fallback(fallback, fallback)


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
        acc["balance
