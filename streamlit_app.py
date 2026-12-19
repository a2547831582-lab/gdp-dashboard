import base64
import hashlib
import io
import json
import os
import re
import urllib.parse
from datetime import date, datetime, timedelta

import pandas as pd
import streamlit as st

st.set_page_config(
    page_title="منصة سداد السحابية المتكاملة",
    page_icon="💼",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown(
    """
    <style>
        .main, .stApp { direction: rtl; text-align: right; }
        .saas-header {
            background: linear-gradient(135deg, #0f172a 0%, #1e3a8a 55%, #0f766e 100%);
            color: #ffffff;
            padding: 22px 26px;
            border-radius: 14px;
            margin-bottom: 16px;
        }
        .smak-bar {
            background: #f8fafc;
            border: 1px solid #e2e8f0;
            border-right: 5px solid #1e3a8a;
            padding: 10px 16px;
            border-radius: 10px;
            margin-bottom: 14px;
            font-weight: 600;
            color: #0f172a;
        }
        .report-tile {
            background: #ffffff;
            border: 1px solid #cbd5e1;
            border-top: 4px solid #1e3a8a;
            border-radius: 12px;
            padding: 16px;
            margin-bottom: 12px;
            box-shadow: 0 2px 6px rgba(15, 23, 42, 0.04);
        }
        .ai-panel {
            background: #f0fdfa;
            border: 1px solid #99f6e4;
            border-right: 5px solid #0f766e;
            border-radius: 12px;
            padding: 16px;
            line-height: 1.85;
            color: #0f172a;
        }
        .barcode-box {
            background: #ffffff;
            border: 1px solid #cbd5e1;
            border-radius: 10px;
            padding: 12px 16px;
            margin: 12px 0;
            text-align: center;
        }
        @media print {
            .stSidebar, header, footer, .stButton, .stDownloadButton, .stLinkButton {
                display: none !important;
            }
        }
    </style>
    """,
    unsafe_allow_html=True,
)

FINANCE_ENTITIES = {
    "مصرف الراجحي": {"category": "بنك", "base_apr": 4.9, "max_tenure_months": 60, "max_dbr_consumer": 0.45, "max_dbr_mortgage": 0.65},
    "البنك الأهلي السعودي (SNB)": {"category": "بنك", "base_apr": 5.1, "max_tenure_months": 60, "max_dbr_consumer": 0.45, "max_dbr_mortgage": 0.65},
    "بنك الرياض": {"category": "بنك", "base_apr": 5.2, "max_tenure_months": 60, "max_dbr_consumer": 0.45, "max_dbr_mortgage": 0.65},
    "مصرف الإنماء": {"category": "بنك", "base_apr": 5.0, "max_tenure_months": 60, "max_dbr_consumer": 0.45, "max_dbr_mortgage": 0.65},
    "شركة التمويل الميسر": {"category": "شركة تمويل", "base_apr": 7.5, "max_tenure_months": 60, "max_dbr_consumer": 0.45, "max_dbr_mortgage": 0.65},
}


def hash_pass(raw: str) -> str:
    return hashlib.sha256(str(raw or "").encode("utf-8")).hexdigest()


def normalize_arabic_digits(text: str) -> str:
    return str(text or "").translate(str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789"))


def get_gemini_api_key() -> str:
    try:
        if "GEMINI_API_KEY" in st.secrets and str(st.secrets["GEMINI_API_KEY"]).strip():
            return str(st.secrets["GEMINI_API_KEY"]).strip()
    except Exception:
        pass
    return os.environ.get("GEMINI_API_KEY", "").strip()


def base_daman_chart() -> dict:
    return {
        "1101001": {"name": "صندوق النقدية الرئيسي", "type": "أصول متداولة", "balance_type": "مدين", "opening_balance": 0.0, "balance": 0.0},
        "1102001": {"name": "الحساب البنكي الرئيسي", "type": "أصول متداولة", "balance_type": "مدين", "opening_balance": 0.0, "balance": 0.0},
        "1102002": {"name": "حساب الشبكة (مدى)", "type": "أصول متداولة", "balance_type": "مدين", "opening_balance": 0.0, "balance": 0.0},
        "1103001": {"name": "ذمم العملاء الرئيسية", "type": "أصول متداولة", "balance_type": "مدين", "opening_balance": 0.0, "balance": 0.0},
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
        return False, f"انتهت فترة النسخة التجريبية بتاريخ {exp_d}"
    return True, f"نسخة تجريبية نشطة — متبقي {days_left} يوم"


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
        acc.setdefault("opening_balance", float(acc.get("balance", 0.0)))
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
        client_code = client_obj.get("acc_code") if client_obj and client_obj.get("acc_code") in t_data["chart"] else ("1103001" if "1103001" in t_data["chart"] else None)

        if v_type == "سند قبض":
            debit_acc = bank_code if bank_code in t_data["chart"] else None
            credit_acc = client_code if client_code else ("4101001" if "4101001" in t_data["chart"] else None)
        else:
            debit_acc = str(v.get("debit_acc", "5101002"))
            if debit_acc not in t_data["chart"]:
                debit_acc = "5101002" if "5101002" in t_data["chart"] else None
            credit_acc = bank_code if bank_code in t_data["chart"] else None

        if debit_acc and credit_acc and amt > 0:
            t_data["journal"].append({"entry_id": entry_counter, "date": v_date, "voucher_id": v_id, "acc_code": debit_acc, "acc_name": t_data["chart"][debit_acc]["name"], "debit": amt, "credit": 0.0, "notes": f"{v_type} {v_id}: {notes}"})
            t_data["chart"][debit_acc]["balance"] += amt if t_data["chart"][debit_acc]["balance_type"] == "مدين" else -amt
            t_data["journal"].append({"entry_id": entry_counter, "date": v_date, "voucher_id": v_id, "acc_code": credit_acc, "acc_name": t_data["chart"][credit_acc]["name"], "debit": 0.0, "credit": amt, "notes": f"{v_type} {v_id}: {notes}"})
            t_data["chart"][credit_acc]["balance"] += amt if t_data["chart"][credit_acc]["balance_type"] == "دائن" else -amt

            if emp_comm > 0 and "5101001" in t_data["chart"] and "2102001" in t_data["chart"]:
                t_data["journal"].append({"entry_id": entry_counter, "date": v_date, "voucher_id": v_id, "acc_code": "5101001", "acc_name": t_data["chart"]["5101001"]["name"], "debit": emp_comm, "credit": 0.0, "notes": f"عمولة ({emp_name}) - {v_id}"})
                t_data["chart"]["5101001"]["balance"] += emp_comm
                t_data["journal"].append({"entry_id": entry_counter, "date": v_date, "voucher_id": v_id, "acc_code": "2102001", "acc_name": t_data["chart"]["2102001"]["name"], "debit": 0.0, "credit": emp_comm, "notes": f"مستحق عمولة ({emp_name}) - {v_id}"})
                t_data["chart"]["2102001"]["balance"] += emp_comm

            entry_counter += 1

    for c in t_data["clients"]:
        paid_sum = sum(float(v.get("amount", 0.0)) for v in t_data["vouchers"] if v.get("type") == "سند قبض" and v.get("client") == c["name"])
        c["paid"] = paid_sum
        c["remaining"] = max(0.0, float(c.get("total_debt", 0.0)) - paid_sum)


# ==========================================
# باركود موحّد شامل لجميع التغييرات
# ==========================================
def compute_changes_fingerprint(tenant_id: str, t_data: dict) -> str:
    payload = {
        "tenant_id": tenant_id,
        "name": t_data.get("name"),
        "chart_count": len(t_data.get("chart", {})),
        "clients_count": len(t_data.get("clients", [])),
        "partners_count": len(t_data.get("partners", [])),
        "vouchers_count": len(t_data.get("vouchers", [])),
        "journal_count": len(t_data.get("journal", [])),
        "total_debt": sum(float(c.get("total_debt", 0.0)) for c in t_data.get("clients", [])),
        "total_vouchers": sum(float(v.get("amount", 0.0)) for v in t_data.get("vouchers", [])),
    }
    raw = json.dumps(payload, sort_keys=True, ensure_ascii=False).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()[:12].upper()


def build_barcode_svg(code_val: str) -> str:
    digest = hashlib.sha256(code_val.encode("utf-8")).hexdigest()
    bits = "".join(f"{int(ch, 16):04b}" for ch in digest[:20])
    x = 8
    rects = []
    for bit in bits:
        w = 3.0 if bit == "1" else 1.4
        if bit == "1":
            rects.append(f"<rect x='{x:.1f}' y='6' width='{w:.1f}' height='40' fill='#0f172a'/>")
        x += w + 1.4
    total_w = max(220, int(x + 8))
    return f"<svg width='{total_w}' height='52' viewBox='0 0 {total_w} 52' xmlns='http://www.w3.org/2000/svg'>{''.join(rects)}</svg>"


def render_unified_change_barcode(tenant_id: str, t_data: dict, doc_type: str = "ALL_CHANGES", ref_id: str = "SYNC") -> str:
    fp = compute_changes_fingerprint(tenant_id, t_data)
    code_val = f"SADAD|{tenant_id}|{doc_type}|{ref_id}|CHG-{fp}".upper()
    svg = build_barcode_svg(code_val)
    st.markdown(
        f"<div class='barcode-box'><div style='font-size:12px;color:#334155;font-weight:700;margin-bottom:4px;'>الباركود الموحّد الشامل لجميع التغييرات</div>{svg}<div style='font-family:monospace;font-size:12px;color:#0f172a;'>{code_val}</div></div>",
        unsafe_allow_html=True,
    )
    return code_val


def render_signature_block(left_label: str, right_label: str) -> None:
    c1, c2 = st.columns(2)
    c1.markdown(f"<div style='border-top:1px dashed #94a3b8;padding-top:6px;text-align:center;'>{left_label}</div>", unsafe_allow_html=True)
    c2.markdown(f"<div style='border-top:1px dashed #94a3b8;padding-top:6px;text-align:center;'>{right_label}</div>", unsafe_allow_html=True)


def render_print_actions(key_prefix: str, title: str, company_name: str, barcode_val: str, body_html: str, plain_text: str) -> None:
    svg = build_barcode_svg(barcode_val)
    html_doc = (
        f"<html dir='rtl' lang='ar'><head><meta charset='utf-8'><title>{title}</title>"
        f"<style>body{{font-family:Tahoma,Arial,sans-serif;padding:24px;color:#0f172a;}}h2{{color:#1e3a8a;}}"
        f"table{{width:100%;border-collapse:collapse;}}th,td{{border:1px solid #cbd5e1;padding:6px;text-align:right;}}</style></head>"
        f"<body><h2>{company_name} — {title}</h2><div>{svg}<br><small>{barcode_val}</small></div><hr>{body_html}</body></html>"
    )
    d1, d2 = st.columns(2)
    d1.download_button("🖨️ تحميل للطباعة (HTML)", data=html_doc.encode("utf-8-sig"), file_name=f"{key_prefix}.html", mime="text/html", key=f"dl_html_{key_prefix}")
    d2.download_button("📄 تحميل نصي (TXT)", data=plain_text.encode("utf-8-sig"), file_name=f"{key_prefix}.txt", mime="text/plain", key=f"dl_txt_{key_prefix}")


# ==========================================
# قراءة المرفقات واستخراج البيانات
# ==========================================
def extract_text_from_upload(uploaded_file) -> tuple[str, str]:
    name = (uploaded_file.name or "").lower()
    raw = uploaded_file.getvalue()
    if name.endswith((".txt", ".csv")):
        for enc in ("utf-8-sig", "utf-8", "cp1256", "latin-1"):
            try:
                return normalize_arabic_digits(raw.decode(enc)), f"نص ({enc})"
            except Exception:
                continue
        return "", "تعذر فك الترميز"
    if name.endswith(".pdf"):
        try:
            from pypdf import PdfReader

            reader = PdfReader(io.BytesIO(raw))
            txt = normalize_arabic_digits("\n".join(p.extract_text() or "" for p in reader.pages).strip())
            if txt:
                return txt, "pypdf"
        except Exception:
            pass
        try:
            import pdfplumber

            with pdfplumber.open(io.BytesIO(raw)) as pdf:
                txt = normalize_arabic_digits("\n".join(p.extract_text() or "" for p in pdf.pages).strip())
                if txt:
                    return txt, "pdfplumber"
        except Exception:
            pass
        return "", "PDF مصور بدون طبقة نصية — الصق النص أو الأرقام يدوياً"
    return "", "صورة — الصق النص أو الأرقام يدوياً"


def _to_float_num(s: str) -> float:
    return float(normalize_arabic_digits(s).replace(",", "").strip())


def parse_doc_metrics(text: str) -> dict:
    norm = normalize_arabic_digits(text or "")
    out = {}
    if not norm.strip():
        return out
    m = re.search(r"(?:الاسم|اسم الموظف|اسم العميل|المستفيد)\s*[:：\-]?\s*([^\n\r]{3,45})", norm)
    if m:
        out["client_name"] = m.group(1).strip()
    m_phone = re.search(r"(?:05\d{8}|9665\d{8})", norm)
    if m_phone:
        out["phone"] = m_phone.group(0)
    m_basic = re.search(r"(?:الراتب الأساسي|الاساسي|الراتب)\s*[:：\-]?\s*([0-9]+(?:\.[0-9]+)?)", norm)
    if m_basic:
        out["basic_salary"] = _to_float_num(m_basic.group(1))
    m_allow = re.search(r"(?:البدلات|بدل سكن|بدل نقل)\s*[:：\-]?\s*([0-9]+(?:\.[0-9]+)?)", norm)
    if m_allow:
        out["allowance"] = _to_float_num(m_allow.group(1))
    m_comm = re.search(r"(?:إجمالي الالتزامات|الالتزامات|الأقساط|المديونية)\s*[:：\-]?\s*([0-9]+(?:\.[0-9]+)?)", norm)
    if m_comm:
        out["commitments"] = _to_float_num(m_comm.group(1))
    if re.search(r"(?:متعثر|تعثر|متأخر|default)", norm, re.IGNORECASE):
        out["default_flag"] = True
    return out


# ==========================================
# الذكاء الاصطناعي (Gemini الحي + تحليل فعلي للراتب والأسئلة)
# ==========================================
def _analyze_salary_question(question: str, cur: str) -> str | None:
    norm = normalize_arabic_digits(question or "")
    nums = [float(x.replace(",", "")) for x in re.findall(r"[0-9]+(?:\.[0-9]+)?", norm)]
    if not nums:
        return None
    salary = nums[0]
    commitments = nums[1] if len(nums) > 1 else 0.0
    is_retiree = "متقاعد" in norm
    is_mortgage = "عقار" in norm or "عقاري" in norm
    dbr_cap = 0.25 if is_retiree else (0.65 if is_mortgage else 0.45)

    max_inst = salary * dbr_cap
    avail_inst = max(0.0, max_inst - commitments)
    r = (5.0 / 100.0) / 12.0
    tenure = 300 if is_mortgage else 60
    principal = avail_inst * ((1 - (1 + r) ** (-tenure)) / r) if avail_inst > 0 else 0.0

    lines = [
        f"نتيجة دراسة الراتب والتمويل ({salary:,.2f} {cur}):",
        f"- سقف الاستقطاع المعتمد: {dbr_cap * 100:.0f}% (الحد الأقصى للقسط: {max_inst:,.2f} {cur})",
        f"- الالتزامات المذكورة: {commitments:,.2f} {cur} | القسط المتاح: {avail_inst:,.2f} {cur}",
        f"- التمويل التقديري (مدة {tenure} شهر، نسبة ~5%): {principal:,.2f} {cur}",
    ]
    if salary > 1_000_000:
        lines.append("- تنبيه: الراتب المدخل مرتفع جداً بشكل غير معتاد؛ تأكد من عدم وجود أصفار زائدة قبل رفع الطلب للبنك.")
    if avail_inst <= 0:
        lines.append("- الحالة: غير مؤهل حالياً لتمويل إضافي بسبب تجاوز سقف الاستقطاع.")
    else:
        lines.append("- الحالة: مؤهل مبدئياً بشرط مطابقة جهة العمل ونطاق التمويل وتقرير ملم.")
    return "\n".join(lines)


def ai_synthesize_analysis(mode: str, tenant_data: dict, payload: dict) -> tuple[str, str]:
    cur = tenant_data.get("currency", "ر.س")
    api_key = get_gemini_api_key()
    rev = sum(float(v.get("balance", 0.0)) for k, v in tenant_data["chart"].items() if k.startswith("4"))
    exp = sum(float(v.get("balance", 0.0)) for k, v in tenant_data["chart"].items() if k.startswith("5"))
    summary_ctx = (
        f"المنشأة: {tenant_data['name']}, العملاء: {len(tenant_data['clients'])}, "
        f"السندات: {len(tenant_data['vouchers'])}, الإيرادات: {rev:,.2f}, المصروفات: {exp:,.2f}"
    )

    fallback_note = ""
    if api_key:
        try:
            from google import genai  # type: ignore

            client = genai.Client(api_key=api_key)
            prompt = (
                f"أنت مستشار مالي ومحاسبي سعودي. السياق: {summary_ctx}. "
                f"أجب بالعربية بوضوح ودقة عن ({mode}): {json.dumps(payload, ensure_ascii=False)}"
            )
            resp = client.models.generate_content(model="gemini-2.5-flash", contents=prompt)
            if getattr(resp, "text", None):
                return resp.text.strip(), "Gemini API (مباشر)"
        except Exception as e:
            fallback_note = f" (تنبيه Gemini: {e})"

    if mode == "admin_query":
        q = str(payload.get("question", "")).strip()
        if not q:
            return "اكتب سؤالك أو أدخل الراتب والالتزامات ليتم تحليله.", f"محرك التحليل الذكي{fallback_note}"
        salary_ans = _analyze_salary_question(q, cur)
        if salary_ans:
            return f"السؤال: {q}\n\n{salary_ans}", f"محرك التحليل الذكي (تحليل راتب وأهلية){fallback_note}"
        return (
            f"السؤال: {q}\n\n"
            f"ملخص المنشأة ({tenant_data['name']}): الإيرادات {rev:,.2f} {cur}، المصروفات {exp:,.2f} {cur}، "
            f"الصافي {rev - exp:,.2f} {cur}، عدد العملاء {len(tenant_data['clients'])}، عدد السندات {len(tenant_data['vouchers'])}.",
            f"محرك التحليل الذكي{fallback_note}",
        )

    if mode == "eligibility":
        offer = payload.get("offer", {})
        client_name = payload.get("client_name", "العميل")
        tot_inc = float(payload.get("tot_inc", 0.0))
        tot_commit = float(payload.get("tot_commit", 0.0))
        dbr = (tot_commit / tot_inc * 100.0) if tot_inc > 0 else 0.0
        txt = (
            f"تحليل الأهلية للعميل ({client_name}) لدى {offer.get('الجهة', '')}:\n"
            f"- الأهلية: {offer.get('الأهلية', '')} | نسبة الاستقطاع: {dbr:.1f}%\n"
            f"- القسط المتاح: {float(offer.get('القسط الشهري المتاح', 0.0)):,.2f} {cur} | صافي النازل: {float(offer.get('صافي النازل للعميل', 0.0)):,.2f} {cur}\n"
            f"- المرفقات: {payload.get('docs_summary', '')}\n"
            + ("- تنبيه: يوجد مؤشر تعثر في تقرير ملم." if payload.get("has_default") else "- لا يوجد تعثر مسجل.")
        )
        return txt, f"محرك التحليل الذكي{fallback_note}"

    return (
        f"تقرير {mode} — {tenant_data['name']}:\n"
        f"- الإيرادات: {rev:,.2f} {cur} | المصروفات: {exp:,.2f} {cur} | الصافي: {rev - exp:,.2f} {cur}\n"
        f"- عدد السندات: {len(tenant_data.get('vouchers', []))}",
        f"محرك التحليل الذكي{fallback_note}",
    )


def calculate_entity_offer(entity_name: str, tot_inc: float, tot_commit: float, has_real_estate: bool, tenure_months: int, is_retiree: bool = False) -> dict:
    cfg = FINANCE_ENTITIES[entity_name]
    dbr_cap = 0.25 if is_retiree else (cfg["max_dbr_mortgage"] if has_real_estate else cfg["max_dbr_consumer"])
    avail = max(0.0, tot_inc * dbr_cap - tot_commit)
    apr = float(cfg["base_apr"])
    r = (apr / 100.0) / 12.0
    principal = avail * tenure_months if (r == 0 or avail <= 0) else avail * ((1 - (1 + r) ** (-tenure_months)) / r)
    total_repayment = avail * tenure_months
    return {
        "الجهة": entity_name,
        "الفئة": cfg["category"],
        "الأهلية": "مؤهل مبدئياً" if avail > 0 and tot_inc > 0 else "غير مؤهل حالياً",
        "النسبة السنوية %": round(apr, 2),
        "القسط الشهري المتاح": round(avail, 2),
        "صافي النازل للعميل": round(principal, 2),
        "إجمالي الربح": round(max(0.0, total_repayment - principal), 2),
        "إجمالي السداد": round(total_repayment, 2),
    }


def build_admin_reports(t_data: dict, cur: str) -> dict[str, pd.DataFrame]:
    clients = t_data.get("clients", [])
    vouchers = t_data.get("vouchers", [])
    partners = t_data.get("partners", [])
    journal = t_data.get("journal", [])

    debts_df = pd.DataFrame(
        [{"العميل": c.get("name", ""), "إجمالي الدين": float(c.get("total_debt", 0.0)), "المسدد": float(c.get("paid", 0.0)), "المتبقي": float(c.get("remaining", 0.0)), "العملة": cur} for c in clients]
    ) if clients else pd.DataFrame(columns=["العميل", "إجمالي الدين", "المسدد", "المتبقي", "العملة"])

    rev = sum(float(v.get("balance", 0.0)) for k, v in t_data["chart"].items() if k.startswith("4"))
    exp = sum(float(v.get("balance", 0.0)) for k, v in t_data["chart"].items() if k.startswith("5"))
    net_profit = rev - exp
    shares_df = pd.DataFrame(
        [{"الشريك": p.get("name", ""), "النسبة %": float(p.get("share_pct", 0.0)), "رأس المال": float(p.get("capital", 0.0)), "حصة الربح المقدرة": round(net_profit * float(p.get("share_pct", 0.0)) / 100.0, 2), "المسحوبات": float(p.get("withdrawn", 0.0))} for p in partners]
    ) if partners else pd.DataFrame(columns=["الشريك", "النسبة %", "رأس المال", "حصة الربح المقدرة", "المسحوبات"])

    expenses_df = pd.DataFrame([v for v in vouchers if v.get("type") == "سند صرف"]) if any(v.get("type") == "سند صرف" for v in vouchers) else pd.DataFrame(columns=["id", "date", "client", "amount", "notes"])
    customers_df = pd.DataFrame(clients) if clients else pd.DataFrame(columns=["id", "name", "phone", "total_debt", "remaining"])
    all_tx_df = pd.DataFrame(journal if journal else vouchers) if (journal or vouchers) else pd.DataFrame(columns=["date", "type", "amount", "notes"])

    return {"debts": debts_df, "shares": shares_df, "expenses": expenses_df, "customers": customers_df, "all_tx": all_tx_df}


# ==========================================
# تهيئة الحالة العامة
# ==========================================
if "saas_initialized" not in st.session_state:
    st.session_state.saas_initialized = True
    st.session_state.current_tenant = None
    st.session_state.user_role = None
    st.session_state.logged_user_name = None
    st.session_state.pending_client_draft = None
    st.session_state.tenants = {
        "daman_office": ensure_tenant_defaults({
            "name": "مكتب ضمان السداد لتحصيل وسداد الديون",
            "buyer_name": "مكتب ضمان السداد",
            "phone": "0500000000",
            "admin_email": "daman@sadad.sa",
            "accountant_email": "acc@sadad.sa",
            "accountant_pass": "123456",
            "password_hash": hash_pass("123456"),
            "edition_type": "أصلية",
        }),
        "preview_demo": ensure_tenant_defaults({
            "name": "نسخة المعاينة الجاهزة (مكتب ضمان السداد)",
            "buyer_name": "معاينة العمليات والتمويل",
            "phone": "0550000000",
            "admin_email": "preview@sadad.sa",
            "accountant_email": "acc.preview@sadad.sa",
            "accountant_pass": "123456",
            "password_hash": hash_pass("123456"),
            "edition_type": "تجريبية",
            "trial_days": 14,
            "expiry_date": str(date.today() + timedelta(days=14)),
            "clients": [{"id": "C001", "name": "عميل معاينة 1", "acc_code": "1103001", "phone": "0501112233", "total_debt": 60000.0, "paid": 10000.0, "remaining": 50000.0, "commission_rate": 10.0, "due_date": str(date.today() + timedelta(days=2)), "status": "نشط"}],
            "employees": [{"id": "EMP01", "name": "موظف معاينة", "email": "emp@sadad.sa", "password": "123", "role": "مسؤول تحصيل", "comm_type": "مبلغ مقطوع", "comm_val": 1.0, "comm_pct": 0.0, "total_earned_comm": 0.0}],
            "partners": [
                {"name": "شريك أول", "phone": "0503334455", "acc_code": "3101001", "share_pct": 50.0, "capital": 105000.0, "withdrawn": 0.0},
                {"name": "شريك ثاني", "phone": "0504445566", "acc_code": "3101001", "share_pct": 50.0, "capital": 105000.0, "withdrawn": 0.0},
            ],
            "vouchers": [{"id": "REC-001", "date": str(date.today()), "type": "سند قبض", "client": "عميل معاينة 1", "amount": 10000.0, "payment_method": "البنك", "bank_acc": "1102001", "employee": "موظف معاينة", "notes": "دفعة معاينة", "posted": True}],
        }),
    }
    rebuild_tenant_accounting(st.session_state.tenants["preview_demo"])

st.session_state.setdefault("pending_client_draft", None)
st.session_state.setdefault("active_menu", "🛡️ شاشة الإدارة والتقارير")

# ==========================================
# شاشة الدخول
# ==========================================
if st.session_state.current_tenant is None:
    st.markdown('<div class="saas-header"><h1>منصة سداد السحابية المتكاملة 💼</h1><p>الإصدار الشامل الموحّد — إدارة التقارير، شجرة الحسابات، السندات، العملاء، الشركاء، والتمويل</p></div>', unsafe_allow_html=True)
    t_keys = list(st.session_state.tenants.keys())
    sel_t = st.selectbox("اختر الحساب:", t_keys, format_func=lambda k: st.session_state.tenants[k]["name"])
    t_obj = ensure_tenant_defaults(st.session_state.tenants[sel_t])
    _, lic_txt = get_license_status(t_obj)
    st.info(lic_txt)
    role_sel = st.selectbox("الصلاحية:", ["إدارة", "محاسب (تحكم وإدخال كامل)", "شريك (اطلاع وتقارير)", "موظف تحصيل"])
    em = st.text_input("البريد الإلكتروني", value=t_obj["accountant_email"] if "محاسب" in role_sel else t_obj["admin_email"])
    pw = st.text_input("كلمة المرور", type="password", value="123" if role_sel == "موظف تحصيل" else "123456")
    if st.button("دخول المنصة 🔓"):
        ok_admin = em.strip() == t_obj["admin_email"] and t_obj["password_hash"] == hash_pass(pw)
        ok_acc = em.strip() == t_obj["accountant_email"] and pw == t_obj["accountant_pass"]
        ok_partner = "شريك" in role_sel and pw == "123456"
        ok_emp = any(e.get("email") == em.strip() and e.get("password") == pw for e in t_obj.get("employees", []))
        if ok_admin or ok_acc or ok_partner or ok_emp:
            st.session_state.current_tenant = sel_t
            st.session_state.user_role = role_sel
            st.session_state.logged_user_name = em.strip() or t_obj["name"]
            st.rerun()
        else:
            st.error("بيانات الدخول غير صحيحة.")
    st.stop()

# ==========================================
# النظام الداخلي
# ==========================================
tenant_id = st.session_state.current_tenant
tenant_data = ensure_tenant_defaults(st.session_state.tenants[tenant_id])
cur = tenant_data["currency"]
role = st.session_state.user_role or "إدارة"
_, lic_note = get_license_status(tenant_data)

menu_items = [
    "🛡️ شاشة الإدارة والتقارير",
    "📊 لوحة التحكم",
    "🌳 شجرة الحسابات",
    "📝 سندات القبض والصرف",
    "👥 إدارة العملاء والديون",
    "💳 دراسة التمويل والالتزامات",
    "💰 توزيع أرباح الشركاء",
    "🤖 مساعد الذكاء الاصطناعي",
]

with st.sidebar:
    st.image(tenant_data["logo"], width=60)
    st.markdown(f"**{tenant_data['name']}**")
    st.caption(f"{st.session_state.logged_user_name} | {role}")
    if st.button("🚪 تسجيل الخروج"):
        st.session_state.current_tenant = None
        st.rerun()
    menu = st.radio("القائمة:", menu_items, key="active_menu")

    st.markdown("---")
    backup_json = json.dumps(tenant_data, ensure_ascii=False, indent=2).encode("utf-8")
    st.download_button("💾 نسخة احتياطية (JSON)", data=backup_json, file_name=f"backup_{tenant_id}.json", mime="application/json")
    up_backup = st.file_uploader("استعادة نسخة (JSON)", type=["json"], key="restore_json")
    if up_backup is not None and st.button("استعادة الآن"):
        try:
            restored = ensure_tenant_defaults(json.loads(up_backup.getvalue().decode("utf-8")))
            st.session_state.tenants[tenant_id] = restored
            rebuild_tenant_accounting(st.session_state.tenants[tenant_id])
            st.success("تمت الاستعادة.")
            st.rerun()
        except Exception as e:
            st.error(f"خطأ في الاستعادة: {e}")

st.markdown(f"<div class='smak-bar'>{tenant_data['name']} | {lic_note} | AI: {'مفعّل' if get_gemini_api_key() else 'احتياطي ذكي'}</div>", unsafe_allow_html=True)

if menu == "🛡️ شاشة الإدارة والتقارير":
    st.title("🛡️ شاشة الإدارة — مربعات تحميل واعتماد التقارير")
    reports = build_admin_reports(tenant_data, cur)
    tiles = [
        ("debts", "📉 تقرير الديون", "debt_report"),
        ("shares", "🥧 تقرير الحصص", "shares_report"),
        ("expenses", "💸 تقرير المصروفات", "expenses_report"),
        ("customers", "👥 تقرير العملاء", "customers_report"),
        ("all_tx", "📚 تقرير شامل جميع الحركات", "all_transactions_report"),
    ]
    for i in range(0, len(tiles), 2):
        cols = st.columns(2)
        for j, col in enumerate(cols):
            if i + j >= len(tiles):
                break
            key_r, title_r, fname = tiles[i + j]
            df_r = reports[key_r]
            with col:
                st.markdown(f"<div class='report-tile'><h4>{title_r}</h4><small>عدد السجلات: {len(df_r)}</small></div>", unsafe_allow_html=True)
                st.dataframe(df_r, use_container_width=True, height=180)
                c_dl1, c_dl2 = st.columns(2)
                c_dl1.download_button(f"⬇️ تحميل {title_r} (CSV)", data=df_r.to_csv(index=False).encode("utf-8-sig"), file_name=f"{fname}.csv", mime="text/csv", key=f"adm_csv_{key_r}")
                c_dl2.download_button(f"🖨️ طباعة {title_r} (HTML)", data=df_r.to_html(index=False).encode("utf-8-sig"), file_name=f"{fname}.html", mime="text/html", key=f"adm_html_{key_r}")
    render_unified_change_barcode(tenant_id, tenant_data, "ADMIN_CENTER", str(date.today()))
    render_signature_block("المحاسب المالي", "اعتماد الإدارة العامة")

elif menu == "📊 لوحة التحكم":
    st.title("📊 لوحة التحكم")
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("العملاء", len(tenant_data["clients"]))
    c2.metric("السندات", len(tenant_data["vouchers"]))
    c3.metric("الحسابات", len(tenant_data["chart"]))
    c4.metric("الشركاء", len(tenant_data["partners"]))
    render_unified_change_barcode(tenant_id, tenant_data, "DASHBOARD", str(date.today()))
    if tenant_data["vouchers"]:
        st.dataframe(pd.DataFrame(tenant_data["vouchers"]), use_container_width=True)

elif menu == "🌳 شجرة الحسابات":
    st.title("🌳 شجرة الحسابات")
    with st.form("add_acc_form"):
        a1, a2, a3, a4 = st.columns(4)
        code = a1.text_input("رمز الحساب")
        name = a2.text_input("اسم الحساب")
        acc_type = a3.selectbox("التصنيف", ["أصول متداولة", "التزامات متداولة", "حقوق ملكية", "إيرادات", "مصروفات"])
        nature = a4.selectbox("الطبيعة", ["مدين", "دائن"])
        op_bal = st.number_input("الرصيد الافتتاحي", min_value=0.0, value=0.0)
        if st.form_submit_button("➕ إضافة حساب"):
            if code.strip() and name.strip():
                tenant_data["chart"][code.strip()] = {"name": name.strip(), "type": acc_type, "balance_type": nature, "opening_balance": float(op_bal), "balance": float(op_bal)}
                rebuild_tenant_accounting(tenant_data)
                st.success("تمت إضافة الحساب.")
                st.rerun()
    rows = [{"الرمز": k, "اسم الحساب": v["name"], "التصنيف": v["type"], "الطبيعة": v["balance_type"], "الرصيد الافتتاحي": v.get("opening_balance", 0.0), "الرصيد الحالي": v.get("balance", 0.0)} for k, v in tenant_data["chart"].items()]
    st.dataframe(pd.DataFrame(rows), use_container_width=True)
    render_unified_change_barcode(tenant_id, tenant_data, "CHART", str(date.today()))

elif menu == "📝 سندات القبض والصرف":
    st.title("📝 سندات القبض والصرف")
    t1, t2, t3 = st.tabs(["💵 سند قبض", "💸 سند صرف", "📋 السجل والطباعة"])
    with t1:
        if not tenant_data["clients"]:
            st.warning("لا يوجد عملاء مسجلون بعد. أضف عميلاً أولاً من (إدارة العملاء والديون).")
        else:
            with st.form("rec_form"):
                c_sel = st.selectbox("العميل", [c["name"] for c in tenant_data["clients"]])
                amt = st.number_input("المبلغ", min_value=1.0, value=1000.0)
                pay_m = st.selectbox("طريقة السداد", ["الصندوق", "البنك", "الشبكة"])
                note = st.text_input("البيان", "سداد دفعة")
                if st.form_submit_button("ترحيل سند القبض"):
                    bank_code = "1101001" if pay_m == "الصندوق" else ("1102001" if pay_m == "البنك" else "1102002")
                    v_id = f"REC-{len(tenant_data['vouchers']) + 1:03d}"
                    tenant_data["vouchers"].append({"id": v_id, "date": str(date.today()), "type": "سند قبض", "client": c_sel, "amount": float(amt), "payment_method": pay_m, "bank_acc": bank_code, "notes": note})
                    rebuild_tenant_accounting(tenant_data)
                    st.success(f"تم ترحيل {v_id}")
                    st.rerun()
    with t2:
        with st.form("pay_form"):
            payee = st.text_input("المستفيد")
            amt = st.number_input("المبلغ", min_value=1.0, value=500.0)
            note = st.text_input("البيان", "مصروف تشغيلي")
            if st.form_submit_button("ترحيل سند الصرف"):
                if payee.strip():
                    v_id = f"PAY-{len(tenant_data['vouchers']) + 1:03d}"
                    tenant_data["vouchers"].append({"id": v_id, "date": str(date.today()), "type": "سند صرف", "client": payee.strip(), "amount": float(amt), "payment_method": "الصندوق", "bank_acc": "1101001", "debit_acc": "5101002", "notes": note})
                    rebuild_tenant_accounting(tenant_data)
                    st.success(f"تم ترحيل {v_id}")
                    st.rerun()
    with t3:
        if tenant_data["vouchers"]:
            df_v = pd.DataFrame(tenant_data["vouchers"])
            st.dataframe(df_v, use_container_width=True)
            barcode_val = render_unified_change_barcode(tenant_id, tenant_data, "VOUCHERS", str(date.today()))
            render_signature_block("توقيع المحاسب", "اعتماد المدير")
            render_print_actions("vouch", "سندات القبض والصرف", tenant_data["name"], barcode_val, df_v.to_html(index=False), df_v.to_string(index=False))
        else:
            st.info("لا توجد سندات مسجلة حتى الآن.")

elif menu == "👥 إدارة العملاء والديون":
    st.title("👥 إدارة العملاء والديون")
    draft = st.session_state.get("pending_client_draft") or {}
    if draft:
        st.success(f"تم استلام بيانات منتقاة من تعريف الراتب: {draft.get('name', '')}")
    with st.form("c_form"):
        cn = st.text_input("اسم العميل", value=draft.get("name", ""))
        cp = st.text_input("رقم الجوال", value=draft.get("phone", "0500000000"))
        cd = st.number_input("إجمالي الدين / الالتزام", min_value=0.0, value=float(draft.get("total_debt", 10000.0)))
        if st.form_submit_button("💾 حفظ العميل"):
            if cn.strip():
                code = f"1103{len(tenant_data['clients']) + 1:03d}"
                tenant_data["chart"][code] = {"name": f"ذمم - {cn.strip()}", "type": "أصول متداولة", "balance_type": "مدين", "opening_balance": float(cd), "balance": float(cd)}
                tenant_data["clients"].append({"id": f"C{len(tenant_data['clients'])+1:03d}", "name": cn.strip(), "phone": cp.strip(), "acc_code": code, "total_debt": float(cd), "paid": 0.0, "remaining": float(cd)})
                st.session_state.pending_client_draft = None
                rebuild_tenant_accounting(tenant_data)
                st.success("تم حفظ العميل.")
                st.rerun()
    if tenant_data["clients"]:
        st.dataframe(pd.DataFrame(tenant_data["clients"]), use_container_width=True)
    render_unified_change_barcode(tenant_id, tenant_data, "CLIENTS", str(date.today()))

elif menu == "💳 دراسة التمويل والالتزامات":
    st.title("💳 دراسة التمويل والالتزامات")
    u1, u2 = st.columns(2)
    f_sal = u1.file_uploader("تعريف راتب", type=["pdf", "png", "jpg", "jpeg", "txt", "csv"], key="u_sal")
    f_elm = u2.file_uploader("تقرير ملم (ELM)", type=["pdf", "png", "jpg", "jpeg", "txt", "csv"], key="u_elm")

    parts, names, logs = [], [], []
    for tag, f_obj in [("تعريف الراتب", f_sal), ("تقرير ملم", f_elm)]:
        if f_obj is not None:
            names.append(f"{tag}: {f_obj.name}")
            txt, method = extract_text_from_upload(f_obj)
            logs.append(f"{tag}: {method}")
            if txt.strip():
                parts.append(txt)

    if logs:
        st.caption("حالة القراءة: " + " | ".join(logs))

    st.session_state.setdefault("elig_paste", "")
    paste_txt = st.text_area("نص تعريف الراتب أو تقرير ملم (يُستخدم تلقائياً إذا كان PDF مصوراً):", key="elig_paste", height=85)
    if paste_txt.strip():
        parts.append(normalize_arabic_digits(paste_txt.strip()))

    parsed = parse_doc_metrics("\n\n".join(parts))
    st.session_state.setdefault("elig_name", "عميل جديد")
    st.session_state.setdefault("elig_phone", "0500000000")
    st.session_state.setdefault("elig_basic", 10000.0)
    st.session_state.setdefault("elig_allow", 2500.0)
    st.session_state.setdefault("elig_bank", 2405.0)
    st.session_state.setdefault("elig_car", 1295.0)
    st.session_state.setdefault("elig_default", False)

    b1, b2 = st.columns(2)
    if b1.button("🔄 انتقاء وتحديث بيانات العميل من المرفقات"):
        if parsed.get("client_name"):
            st.session_state["elig_name"] = parsed["client_name"]
        if parsed.get("phone"):
            st.session_state["elig_phone"] = parsed["phone"]
        if "basic_salary" in parsed:
            st.session_state["elig_basic"] = float(parsed["basic_salary"])
        if "allowance" in parsed:
            st.session_state["elig_allow"] = float(parsed["allowance"])
        if "commitments" in parsed:
            tot_c = float(parsed["commitments"])
            st.session_state["elig_bank"] = round(tot_c * 0.65, 2)
            st.session_state["elig_car"] = round(tot_c * 0.35, 2)
        if "default_flag" in parsed:
            st.session_state["elig_default"] = True
        st.rerun()

    col1, col2 = st.columns(2)
    with col1:
        client_name = st.text_input("اسم العميل", key="elig_name")
        client_phone = st.text_input("رقم الجوال", key="elig_phone")
        basic = st.number_input("الراتب الأساسي", min_value=0.0, step=500.0, key="elig_basic")
        allow = st.number_input("البدلات", min_value=0.0, step=250.0, key="elig_allow")
        bank_loan = st.number_input("قسط التمويل البنكي", min_value=0.0, step=250.0, key="elig_bank")
        car_loan = st.number_input("قسط السيارة / التزامات", min_value=0.0, step=250.0, key="elig_car")
        has_default = st.checkbox("تعثر في ملم", key="elig_default")
    with col2:
        entity = st.selectbox("الجهة التمويلية", list(FINANCE_ENTITIES.keys()))
        tenure = st.slider("المدة (أشهر)", 12, 60, 60, 6)
        real_estate = st.checkbox("تمويل عقاري")
        retiree = st.checkbox("متقاعد")

    if b2.button("➡️ تحويل البيانات إلى شاشة تسجيل العملاء"):
        st.session_state.pending_client_draft = {
            "name": client_name,
            "phone": client_phone,
            "total_debt": float((bank_loan + car_loan) * tenure if (bank_loan + car_loan) > 0 else (basic + allow)),
        }
        st.session_state.active_menu = "👥 إدارة العملاء والديون"
        st.rerun()

    offer = calculate_entity_offer(entity, basic + allow, bank_loan + car_loan, real_estate, tenure, is_retiree=retiree)
    m1, m2, m3 = st.columns(3)
    m1.metric("القسط المتاح", f"{offer['القسط الشهري المتاح']:,.2f} {cur}")
    m2.metric("صافي النازل", f"{offer['صافي النازل للعميل']:,.2f} {cur}")
    m3.metric("الأهلية", offer["الأهلية"])

    ai_txt, lbl = ai_synthesize_analysis("eligibility", tenant_data, {"client_name": client_name, "offer": offer, "tot_inc": basic + allow, "tot_commit": bank_loan + car_loan, "docs_summary": ", ".join(names) or "بدون مرفقات", "has_default": has_default})
    st.caption(lbl)
    st.markdown(f"<div class='ai-panel'>{ai_txt.replace(chr(10), '<br>')}</div>", unsafe_allow_html=True)
    barcode_val = render_unified_change_barcode(tenant_id, tenant_data, "ELIGIBILITY", client_name)
    render_print_actions("elig", f"أهلية {client_name}", tenant_data["name"], barcode_val, ai_txt.replace(chr(10), "<br>"), ai_txt)

elif menu == "💰 توزيع أرباح الشركاء":
    st.title("💰 توزيع أرباح الشركاء")
    if tenant_data["partners"]:
        st.dataframe(pd.DataFrame(tenant_data["partners"]), use_container_width=True)
    else:
        st.info("لا يوجد شركاء مضافون.")
    render_unified_change_barcode(tenant_id, tenant_data, "PARTNERS", str(date.today()))

elif menu == "🤖 مساعد الذكاء الاصطناعي":
    st.title("🤖 مساعد الذكاء الاصطناعي المالي والمحاسبي")
    q = st.text_area("اكتب سؤالك أو أدخل الراتب والالتزامات:")
    if st.button("تحليل الآن"):
        txt, lbl = ai_synthesize_analysis("admin_query", tenant_data, {"question": q})
        st.caption(lbl)
        st.markdown(f"<div class='ai-panel'>{txt.replace(chr(10), '<br>')}</div>", unsafe_allow_html=True)
    render_unified_change_barcode(tenant_id, tenant_data, "AI", str(date.today()))
