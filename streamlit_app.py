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
        try:
            st.subheader("تسجيل الدخول الآمن")
            tenant_keys = list(st.session_state.tenants.keys())
            tenant_labels = {
                k: f"{ensure_tenant_defaults(st.session_state.tenants[k])['name']} [{st.session_state.tenants[k].get('edition_type', 'أصلية')}]"
                for k in tenant_keys
            }
            chosen_t_id = st.selectbox("اختر الحساب / النسخة:", tenant_keys, format_func=lambda x: tenant_labels[x])
            chosen_t = ensure_tenant_defaults(st.session_state.tenants[chosen_t_id])

            is_valid_lic, lic_msg = get_license_status(chosen_t)
            if is_valid_lic:
                st.info(f"📌 حالة النسخة: **{lic_msg}**")
            else:
                st.error(f"⛔ {lic_msg}")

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
                    ok_admin = login_email.strip() == chosen_t["admin_email"] and chosen_t["password_hash"] == hash_pass(login_pass)
                    ok_acc = login_email.strip() == chosen_t.get("accountant_email") and login_pass == chosen_t.get("accountant_pass")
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
        st.subheader("🎛️ التحكم في المشترين والنسخة التجريبية")
        b_keys = list(st.session_state.tenants.keys())
        sel_b_id = st.selectbox("اختر المشتري:", b_keys, key="ctrl_buyer_sel")
        b_data = ensure_tenant_defaults(st.session_state.tenants[sel_b_id])
        _, b_status_txt = get_license_status(b_data)
        st.success(f"الحالة الحالية: {b_status_txt}")
        with st.form("buyer_control_form"):
            b_edition = st.selectbox("نوع النسخة", ["تجريبية", "أصلية"], index=0 if b_data["edition_type"] == "تجريبية" else 1)
            extend_days = st.number_input("إضافة أيام", min_value=0, max_value=3650, value=0)
            if st.form_submit_button("حفظ"):
                b_data["edition_type"] = b_edition
                new_exp = parse_date_safe(b_data["expiry_date"]) + timedelta(days=int(extend_days))
                b_data["expiry_date"] = str(new_exp)
                st.rerun()

    with tab_register:
        st.subheader("تسجيل مشتري جديد")
        new_comp_name = st.text_input("اسم المكتب", key="reg_comp")
        new_email = st.text_input("البريد", key="reg_email")
        new_pass = st.text_input("كلمة المرور", type="password", key="reg_pass")
        if st.button("إنشاء الحساب", key="reg_btn") and new_comp_name and new_email and new_pass:
            t_id = f"buyer_{len(st.session_state.tenants) + 101}"
            st.session_state.tenants[t_id] = ensure_tenant_defaults(
                {
                    "name": new_comp_name.strip(),
                    "admin_email": new_email.strip(),
                    "password_hash": hash_pass(new_pass),
                    "edition_type": "تجريبية",
                    "expiry_date": str(date.today() + timedelta(days=14)),
                }
            )
            st.session_state.current_tenant = t_id
            st.session_state.user_role = "إدارة"
            st.session_state.logged_user_name = new_comp_name.strip()
            st.rerun()

    with tab_pricing:
        st.subheader("باقات الاشتراك")
        p1, p2, p3 = st.columns(3)
        p1.markdown('<div class="plan-card"><h3>الباقة الأساسية</h3><h2>299 ر.س</h2></div>', unsafe_allow_html=True)
        p2.markdown('<div class="plan-card"><h3>الباقة المتقدمة</h3><h2>699 ر.س</h2></div>', unsafe_allow_html=True)
        p3.markdown('<div class="plan-card"><h3>باقة المؤسسات</h3><h2>1,499 ر.س</h2></div>', unsafe_allow_html=True)
    st.stop()

# ==========================================
# النظام الداخلي للمنشأة
# ==========================================
tenant_id = st.session_state.current_tenant
tenant_data = ensure_tenant_defaults(st.session_state.tenants[tenant_id])
cur = tenant_data["currency"]
role = st.session_state.user_role or "إدارة"
_, active_lic_note = get_license_status(tenant_data)

with st.sidebar:
    st.image(tenant_data["logo"], width=65)
    st.markdown(f"<h3 style='color:#1e3a8a; margin:0;'>{tenant_data['name']}</h3>", unsafe_allow_html=True)
    st.markdown(f"👤 {st.session_state.logged_user_name} | 🛡️ {role}")
    if st.button("🚪 تسجيل الخروج", key="logout_btn"):
        st.session_state.current_tenant = None
        st.rerun()
    menu = st.radio(
        "القائمة:",
        [
            "💳 دراسة التمويل والالتزامات",
            "📊 لوحة التحكم والمؤشرات",
            "📝 سندات القبض والصرف",
            "👥 إدارة العملاء والديون",
            "📈 التقارير المالية الختامية",
        ],
        key="main_menu_radio",
    )

st.markdown(
    f"<div class='smak-bar'>🏛️ {tenant_data['name']} &nbsp;|&nbsp; {active_lic_note}</div>",
    unsafe_allow_html=True,
)

if menu == "💳 دراسة التمويل والالتزامات":
    st.title("💳 التحقق من الأهلية ودراسة التمويل (يدوي + مستندات + ذكاء اصطناعي)")

    st.subheader("1️⃣ رفع مستندات التحقق")
    u1, u2, u3 = st.columns(3)
    f_salary_cert = u1.file_uploader("تعريف راتب", type=["pdf", "png", "jpg", "jpeg", "txt", "csv"], key="doc_sal")
    f_simah = u2.file_uploader("برنت سمة (SIMAH)", type=["pdf", "png", "jpg", "jpeg", "txt", "csv"], key="doc_simah")
    f_elm = u3.file_uploader("تقرير ملم (ELM)", type=["pdf", "png", "jpg", "jpeg", "txt", "csv"], key="doc_elm")

    combined_text_parts = []
    extract_logs = []
    uploaded_names = []
    for tag, f_obj in [("تعريف الراتب", f_salary_cert), ("برنت سمة", f_simah), ("تقرير ملم", f_elm)]:
        if f_obj is not None:
            uploaded_names.append(f"{tag}: {f_obj.name}")
            txt, method = extract_text_from_upload(f_obj)
            extract_logs.append(f"{tag}: {method}")
            if txt.strip():
                combined_text_parts.append(f"[{tag}]\n{txt}")

    st.session_state.setdefault("elig_manual_paste", "")
    manual_paste = st.text_area(
        "نص إضافي من التعريف أو البرنت (اختياري — يُستخدم إذا كان ملف PDF مصوراً أو فارغاً):",
        key="elig_manual_paste",
        height=90,
    )
    if manual_paste.strip():
        combined_text_parts.append(f"[إدخال نصي]\n{manual_paste.strip()}")

    combined_doc_text = "\n\n".join(combined_text_parts)
    parsed_all = parse_doc_metrics(combined_doc_text)

    st.session_state.setdefault("elig_client_name", "عميل جديد")
    st.session_state.setdefault("elig_basic", 10000.0)
    st.session_state.setdefault("elig_allowance", 2500.0)
    st.session_state.setdefault("elig_bank_loan", 2405.0)
    st.session_state.setdefault("elig_car_loan", 1295.0)
    st.session_state.setdefault("elig_simah_score", 720)
    st.session_state.setdefault("elig_has_default", False)

    if extract_logs:
        st.caption("حالة القراءة: " + " | ".join(extract_logs))

    if parsed_all:
        st.info(f"تم استخراج مؤشرات من المستند: {parsed_all}")
        if st.button("⚡ تطبيق البيانات المستخرجة على حقول العميل الآن", key="apply_extracted_btn"):
            if parsed_all.get("client_name"):
                st.session_state["elig_client_name"] = parsed_all["client_name"]
            if "basic_salary" in parsed_all:
                st.session_state["elig_basic"] = float(parsed_all["basic_salary"])
            if "allowance" in parsed_all:
                st.session_state["elig_allowance"] = float(parsed_all["allowance"])
            if "commitments" in parsed_all:
                tot_c = float(parsed_all["commitments"])
                st.session_state["elig_bank_loan"] = round(tot_c * 0.65, 2)
                st.session_state["elig_car_loan"] = round(tot_c * 0.35, 2)
            if "simah_score" in parsed_all:
                st.session_state["elig_simah_score"] = int(parsed_all["simah_score"])
            if "default_flag" in parsed_all:
                st.session_state["elig_has_default"] = True
            st.rerun()

    col_f1, col_f2 = st.columns(2)
    with col_f1:
        st.subheader("2️⃣ بيانات العميل")
        client_name = st.text_input("اسم العميل", key="elig_client_name")
        basic = st.number_input("الراتب الأساسي (ر.س)", min_value=0.0, step=500.0, key="elig_basic")
        allowance = st.number_input("البدلات (ر.س)", min_value=0.0, step=250.0, key="elig_allowance")
        tot_inc = basic + allowance
        st.info(f"إجمالي الراتب: {tot_inc:,.2f} {cur}")
        bank_loan = st.number_input("قسط التمويل البنكي الحالي", min_value=0.0, step=250.0, key="elig_bank_loan")
        car_loan = st.number_input("قسط السيارة / التزامات أخرى", min_value=0.0, step=250.0, key="elig_car_loan")
        tot_commit = bank_loan + car_loan
        simah_score = st.number_input("درجة الائتمان في سمة (300 - 850)", min_value=0, max_value=850, key="elig_simah_score")
        has_default = st.checkbox("يوجد تعثر أو متأخرات", key="elig_has_default")
        is_retiree = st.checkbox("متقاعد (سقف استقطاع استهلاكي 25%)", key="elig_retiree")

    with col_f2:
        st.subheader("3️⃣ الجهة التمويلية")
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
            "مدة التمويل (بالأشهر)",
            min_value=12,
            max_value=int(ent_cfg["max_tenure_months"]),
            value=min(60, int(ent_cfg["max_tenure_months"])),
            step=6,
        )
        use_custom_apr = st.checkbox("تعديل معدل النسبة السنوية (APR) يدوياً")
        custom_apr = (
            st.number_input("APR مخصص (%)", min_value=0.0, max_value=60.0, value=float(ent_cfg["base_apr"]), step=0.25)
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
    r1, r2, r3, r4 = st.columns(4)
    r1.metric("القسط الشهري المتاح", f"{offer['القسط الشهري المتاح']:,.2f} {cur}")
    r2.metric("صافي النازل للعميل", f"{offer['صافي النازل للعميل']:,.2f} {cur}")
    r3.metric("إجمالي الربح", f"{offer['إجمالي الربح']:,.2f} {cur}")
    r4.metric("إجمالي السداد", f"{offer['إجمالي السداد']:,.2f} {cur}")

    docs_summary = ", ".join(uploaded_names) if uploaded_names else "لم تُرفع مستندات"
    ai_text, ai_mode_label = ai_synthesize_analysis(
        "eligibility",
        tenant_data,
        {
            "client_name": client_name,
            "offer": offer,
            "tot_inc": tot_inc,
            "tot_commit": tot_commit,
            "docs_summary": docs_summary,
            "extracted_text": combined_doc_text,
            "has_upload": bool(uploaded_names),
            "simah_score": simah_score,
            "has_default": has_default,
        },
    )
    st.caption(f"مصدر التحليل: {ai_mode_label}")
    st.markdown(f"<div class='ai-panel'>{ai_text.replace(chr(10), '<br>')}</div>", unsafe_allow_html=True)
    render_barcode_block(tenant_id, "ELIGIBILITY", f"{client_name}-{selected_entity}", "الباركود الموحّد لدراسة الأهلية")
    render_signature_block("معد الدراسة / المحاسب", "اعتماد المدير")

    report_body_html = (
        f"<p><b>العميل:</b> {client_name} | <b>الجهة:</b> {selected_entity} ({offer['الأهلية']})</p>"
        f"<p><b>الدخل:</b> {tot_inc:,.2f} {cur} | <b>الالتزامات:</b> {tot_commit:,.2f} {cur}</p>"
        f"<p><b>القسط المتاح:</b> {offer['القسط الشهري المتاح']:,.2f} {cur} | <b>صافي النازل:</b> {offer['صافي النازل للعميل']:,.2f} {cur}</p>"
        f"<p><b>المستندات:</b> {docs_summary}</p>"
        f"<div>{ai_text.replace(chr(10), '<br>')}</div>"
    )
    render_print_actions(
        key_prefix="elig",
        title=f"تقرير الأهلية والتمويل — {client_name}",
        company_name=tenant_data["name"],
        tenant_id=tenant_id,
        doc_type="ELIGIBILITY",
        ref_id=f"{client_name}-{selected_entity}",
        body_html=report_body_html,
        plain_text=ai_text,
    )

    comp_df = pd.DataFrame(
        [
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
    )
    st.dataframe(comp_df, use_container_width=True)
    st.download_button(
        "📥 تحميل مقارنة الجهات (CSV)",
        data=comp_df.to_csv(index=False).encode("utf-8-sig"),
        file_name="finance_comparison_sadad.csv",
        mime="text/csv",
    )

elif menu == "📊 لوحة التحكم والمؤشرات":
    st.title("📊 لوحة التحكم")
    cash_bal = float(tenant_data["chart"].get("1101001", {}).get("balance", 0.0))
    bank_bal = float(tenant_data["chart"].get("1102001", {}).get("balance", 0.0))
    net_bal = float(tenant_data["chart"].get("1102002", {}).get("balance", 0.0))
    st.metric("إجمالي السيولة", f"{cash_bal + bank_bal + net_bal:,.2f} {cur}")

elif menu == "📝 سندات القبض والصرف":
    st.title("📝 سندات القبض والصرف")
    st.dataframe(pd.DataFrame(tenant_data["vouchers"]) if tenant_data["vouchers"] else pd.DataFrame(), use_container_width=True)

elif menu == "👥 إدارة العملاء والديون":
    st.title("👥 إدارة العملاء والديون")
    st.dataframe(pd.DataFrame(tenant_data["clients"]) if tenant_data["clients"] else pd.DataFrame(), use_container_width=True)

elif menu == "📈 التقارير المالية الختامية":
    st.title("📈 التقارير المالية الختامية")
    txt, mode_lbl = ai_synthesize_analysis("accounting", tenant_data, {})
    st.caption(mode_lbl)
    st.markdown(f"<div class='ai-panel'>{txt.replace(chr(10), '<br>')}</div>", unsafe_allow_html=True)
    render_print_actions(
        key_prefix="final",
        title="التقارير المالية الختامية",
        company_name=tenant_data["name"],
        tenant_id=tenant_id,
        doc_type="FINAL_REPORT",
        ref_id=str(date.today()),
        body_html=txt.replace(chr(10), "<br>"),
        plain_text=txt,
    )
