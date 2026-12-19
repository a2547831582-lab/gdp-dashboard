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

# ==========================================
# إعدادات الصفحة والهوية البصرية
# ==========================================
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
            background: linear-gradient(135deg, #0f172a 0%, #1e3a8a 60%, #1d4ed8 100%);
            color: #ffffff;
            padding: 24px 28px;
            border-radius: 14px;
            margin-bottom: 18px;
        }
        .smak-bar {
            background: #f1f5f9;
            border-right: 4px solid #1e3a8a;
            padding: 10px 16px;
            border-radius: 8px;
            margin-bottom: 14px;
            font-weight: 600;
            color: #0f172a;
        }
        .metric-card, .plan-card {
            background: #ffffff;
            border: 1px solid #e2e8f0;
            border-right: 4px solid #1e3a8a;
            border-radius: 12px;
            padding: 16px;
            margin-bottom: 10px;
        }
        .receipt-box, .printable-report {
            background: #ffffff;
            color: #0f172a;
            border: 1px solid #cbd5e1;
            border-radius: 12px;
            padding: 20px;
            margin: 12px 0;
        }
        .ai-panel {
            background: #f8fafc;
            border: 1px solid #cbd5e1;
            border-right: 4px solid #0f766e;
            border-radius: 10px;
            padding: 16px;
            line-height: 1.8;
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

# ==========================================
# ثوابت التمويل والجهات المعتمدة
# ==========================================
FINANCE_ENTITIES = {
    "مصرف الراجحي": {"category": "بنك", "base_apr": 4.9, "max_tenure_months": 60, "max_dbr_consumer": 0.45, "max_dbr_mortgage": 0.65},
    "البنك الأهلي السعودي (SNB)": {"category": "بنك", "base_apr": 5.1, "max_tenure_months": 60, "max_dbr_consumer": 0.45, "max_dbr_mortgage": 0.65},
    "بنك الرياض": {"category": "بنك", "base_apr": 5.2, "max_tenure_months": 60, "max_dbr_consumer": 0.45, "max_dbr_mortgage": 0.65},
    "مصرف الإنماء": {"category": "بنك", "base_apr": 5.0, "max_tenure_months": 60, "max_tenure_months_real": 300, "max_dbr_consumer": 0.45, "max_dbr_mortgage": 0.65},
    "شركة التمويل الميسر": {"category": "شركة تمويل", "base_apr": 7.5, "max_tenure_months": 60, "max_dbr_consumer": 0.45, "max_dbr_mortgage": 0.65},
}


def hash_pass(raw: str) -> str:
    return hashlib.sha256(str(raw or "").encode("utf-8")).hexdigest()


def normalize_arabic_digits(text: str) -> str:
    trans = str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")
    return str(text or "").translate(trans)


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
                {"entry_id": entry_counter, "date": v_date, "voucher_id": v_id, "acc_code": debit_acc, "acc_name": t_data["chart"][debit_acc]["name"], "debit": amt, "credit": 0.0, "notes": f"{v_type} {v_id}: {notes}"}
            )
            t_data["chart"][debit_acc]["balance"] += amt if t_data["chart"][debit_acc]["balance_type"] == "مدين" else -amt

            t_data["journal"].append(
                {"entry_id": entry_counter, "date": v_date, "voucher_id": v_id, "acc_code": credit_acc, "acc_name": t_data["chart"][credit_acc]["name"], "debit": 0.0, "credit": amt, "notes": f"{v_type} {v_id}: {notes}"}
            )
            t_data["chart"][credit_acc]["balance"] += amt if t_data["chart"][credit_acc]["balance_type"] == "دائن" else -amt

            if emp_comm > 0 and "5101001" in t_data["chart"] and "2102001" in t_data["chart"]:
                t_data["journal"].append(
                    {"entry_id": entry_counter, "date": v_date, "voucher_id": v_id, "acc_code": "5101001", "acc_name": t_data["chart"]["5101001"]["name"], "debit": emp_comm, "credit": 0.0, "notes": f"عمولة ({emp_name}) - {v_id}"}
                )
                t_data["chart"]["5101001"]["balance"] += emp_comm
                t_data["journal"].append(
                    {"entry_id": entry_counter, "date": v_date, "voucher_id": v_id, "acc_code": "2102001", "acc_name": t_data["chart"]["2102001"]["name"], "debit": 0.0, "credit": emp_comm, "notes": f"مستحق عمولة ({emp_name}) - {v_id}"}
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


# ==========================================
# قراءة المرفقات واستخراج المؤشرات
# ==========================================
def extract_text_from_upload(uploaded_file) -> tuple[str, str]:
    name = (uploaded_file.name or "").lower()
    raw = uploaded_file.getvalue()
    if name.endswith((".txt", ".csv")):
        for enc in ("utf-8-sig", "utf-8", "cp1256", "latin-1"):
            try:
                return normalize_arabic_digits(raw.decode(enc)), f"قراءة نصية ({enc})"
            except Exception:
                continue
        return "", "تعذر فك ترميز الملف النصي"

    if name.endswith(".pdf"):
        try:
            from pypdf import PdfReader

            reader = PdfReader(io.BytesIO(raw))
            chunks = [page.extract_text() or "" for page in reader.pages]
            joined = normalize_arabic_digits("\n".join(chunks).strip())
            if joined:
                return joined, "pypdf (نص مباشر)"
        except Exception:
            pass
        return "", "PDF بدون طبقة نصية (مصور) — الصق النص في الحقل المخصص"

    return "", "صورة مرفقة — الصق النص أو الأرقام يدوياً في الحقل المخصص"


def _to_float_num(s: str) -> float:
    cleaned = normalize_arabic_digits(s).replace(",", "").strip()
    return float(cleaned)


def parse_doc_metrics(text: str) -> dict:
    norm = normalize_arabic_digits(text or "")
    out = {}
    if not norm.strip():
        return out

    name_match = re.search(r"(?:الاسم|الموظف|العميل)\s*[:：\-]?\s*([^\n\r]{3,45})", norm)
    if name_match:
        out["client_name"] = name_match.group(1).strip()

    basic_match = re.search(r"(?:الراتب الأساسي|الاساسي)\s*[:：\-]?\s*([0-9]+(?:\.[0-9]+)?)", norm)
    if basic_match:
        out["basic_salary"] = _to_float_num(basic_match.group(1))

    allow_match = re.search(r"(?:البدلات|بدل سكن|بدل نقل)\s*[:：\-]?\s*([0-9]+(?:\.[0-9]+)?)", norm)
    if allow_match:
        out["allowance"] = _to_float_num(allow_match.group(1))

    comm_match = re.search(r"(?:إجمالي الالتزامات|الالتزامات|الأقساط)\s*[:：\-]?\s*([0-9]+(?:\.[0-9]+)?)", norm)
    if comm_match:
        out["commitments"] = _to_float_num(comm_match.group(1))

    if re.search(r"(?:متعثر|تعثر|متأخر|default)", norm, re.IGNORECASE):
        out["default_flag"] = True

    return out


# ==========================================
# حاسبة الأهلية والتمويل
# ==========================================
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
    dbr_cap = 0.25 if is_retiree else (cfg["max_dbr_mortgage"] if has_real_estate else cfg["max_dbr_consumer"])
    max_installment = max(0.0, tot_inc * dbr_cap)
    avail_installment = max(0.0, max_installment - tot_commit)
    apr = float(cfg["base_apr"] if custom_apr is None else custom_apr)
    r = (apr / 100.0) / 12.0

    if avail_installment <= 0 or tenure_months <= 0:
        principal = 0.0
    elif r == 0:
        principal = avail_installment * tenure_months
    else:
        principal = avail_installment * ((1 - (1 + r) ** (-tenure_months)) / r)

    total_repayment = avail_installment * tenure_months
    total_profit = max(0.0, total_repayment - principal)
    eligibility = "مؤهل مبدئياً" if avail_installment > 0 and tot_inc > 0 else "غير مؤهل حالياً"

    return {
        "الجهة": entity_name,
        "الفئة": cfg["category"],
        "الأهلية": eligibility,
        "النسبة السنوية %": round(apr, 2),
        "القسط الشهري المتاح": round(avail_installment, 2),
        "صافي النازل للعميل": round(principal, 2),
        "إجمالي الربح": round(total_profit, 2),
        "إجمالي السداد": round(total_repayment, 2),
    }


# ==========================================
# التحليل والطباعة والباركود
# ==========================================
def ai_synthesize_analysis(mode: str, tenant_data: dict, payload: dict) -> tuple[str, str]:
    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if mode == "eligibility":
        offer = payload.get("offer", {})
        client_name = payload.get("client_name", "العميل")
        tot_inc = float(payload.get("tot_inc", 0.0))
        tot_commit = float(payload.get("tot_commit", 0.0))
        docs_summary = payload.get("docs_summary", "")
        has_default = payload.get("has_default", False)
        dbr_pct = (tot_commit / tot_inc * 100.0) if tot_inc > 0 else 0.0
        lines = [
            f"ملخص دراسة الأهلية للعميل ({client_name}) لدى {offer.get('الجهة', '')}:",
            f"- الحالة: {offer.get('الأهلية', '')} | نسبة الاستقطاع الحالية: {dbr_pct:.1f}%",
            f"- القسط المتاح: {float(offer.get('القسط الشهري المتاح', 0.0)):,.2f} | صافي النازل التقديري: {float(offer.get('صافي النازل للعميل', 0.0)):,.2f}",
            f"- المرفقات المعتمدة: {docs_summary}",
            "- تنبيه: وجود تعثر أو متأخرات في تقرير ملم يتطلب معالجة أو سداداً قبل الرفع النهائي." if has_default else "- لا يوجد مؤشر تعثر مسجل في المدخلات الحالية.",
        ]
        label = "تحليل مدمج (وضع احتياطي — أضف GEMINI_API_KEY للتحليل الحي)" if not api_key else "تحليل مدمج جاهز"
        return "\n".join(lines), label

    rev = sum(float(v.get("balance", 0.0)) for k, v in tenant_data["chart"].items() if k.startswith("4"))
    exp = sum(float(v.get("balance", 0.0)) for k, v in tenant_data["chart"].items() if k.startswith("5"))
    return (
        f"تقرير {mode} لمنشأة {tenant_data['name']}:\n"
        f"- إجمالي الإيرادات: {rev:,.2f}\n"
        f"- إجمالي المصروفات: {exp:,.2f}\n"
        f"- صافي الربح/الخسارة: {rev - exp:,.2f}\n"
        f"- عدد السندات المرحلة: {len(tenant_data.get('vouchers', []))}",
        "تحليل محاسبي تلقائي",
    )


def render_barcode_block(tenant_id: str, doc_type: str, ref_id: str, label: str) -> None:
    code_val = f"{tenant_id}|{doc_type}|{ref_id}".upper()
    st.markdown(f"<div style='font-size:12px; color:#475569;'>{label}: <code>{code_val}</code></div>", unsafe_allow_html=True)


def render_signature_block(left_label: str, right_label: str) -> None:
    c1, c2 = st.columns(2)
    c1.markdown(f"<div style='border-top:1px dashed #94a3b8; padding-top:6px; text-align:center;'>{left_label}</div>", unsafe_allow_html=True)
    c2.markdown(f"<div style='border-top:1px dashed #94a3b8; padding-top:6px; text-align:center;'>{right_label}</div>", unsafe_allow_html=True)


def render_print_actions(key_prefix: str, title: str, company_name: str, tenant_id: str, doc_type: str, ref_id: str, body_html: str, plain_text: str) -> None:
    html_doc = (
        f"<html dir='rtl' lang='ar'><head><meta charset='utf-8'><title>{title}</title>"
        f"<style>body{{font-family:Tahoma,Arial,sans-serif;padding:24px;color:#0f172a;}}h2{{color:#1e3a8a;}}"
        f"table{{width:100%;border-collapse:collapse;}}th,td{{border:1px solid #cbd5e1;padding:6px;text-align:right;}}</style></head>"
        f"<body><h2>{company_name} — {title}</h2><small>{tenant_id} | {doc_type} | {ref_id}</small><hr>{body_html}</body></html>"
    )
    d1, d2 = st.columns(2)
    d1.download_button(
        "🖨️ تحميل للطباعة (HTML)",
        data=html_doc.encode("utf-8-sig"),
        file_name=f"{key_prefix}_{ref_id}.html",
        mime="text/html",
        key=f"dl_html_{key_prefix}",
    )
    d2.download_button(
        "📄 تحميل نصي (TXT)",
        data=plain_text.encode("utf-8-sig"),
        file_name=f"{key_prefix}_{ref_id}.txt",
        mime="text/plain",
        key=f"dl_txt_{key_prefix}",
    )


# ==========================================
# تهيئة الحالة العامة (Session State)
# ==========================================
if "saas_initialized" not in st.session_state:
    st.session_state.saas_initialized = True
    st.session_state.current_tenant = None
    st.session_state.user_role = None
    st.session_state.logged_user_name = None
    st.session_state.eligibility_records = []
    st.session_state.tenants = {
        "daman_office": ensure_tenant_defaults(
            {
                "name": "مكتب ضمان السداد لتحصيل وسداد الديون",
                "buyer_name": "مكتب ضمان السداد",
                "phone": "0500000000",
                "admin_email": "daman@sadad.sa",
                "accountant_email": "acc@sadad.sa",
                "accountant_pass": "123456",
                "password_hash": hash_pass("123456"),
                "edition_type": "أصلية",
            }
        ),
        "preview_demo": ensure_tenant_defaults(
            {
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
                "clients": [
                    {"id": "C001", "name": "عميل معاينة 1", "acc_code": "1103001", "phone": "0501112233", "total_debt": 60000.0, "paid": 10000.0, "remaining": 50000.0, "commission_rate": 10.0, "due_date": str(date.today() + timedelta(days=2)), "status": "نشط"}
                ],
                "employees": [
                    {"id": "EMP01", "name": "موظف معاينة", "email": "emp@sadad.sa", "password": "123", "role": "مسؤول تحصيل", "comm_type": "مبلغ مقطوع", "comm_val": 1.0, "comm_pct": 0.0, "total_earned_comm": 0.0}
                ],
                "non_employees": [{"name": "وسيط خارجي (غير موظف)", "phone": "0552223344", "fixed_comm": 1.0}],
                "partners": [
                    {"name": "شريك أول", "phone": "0503334455", "acc_code": "3101001", "share_pct": 50.0, "capital": 105000.0, "withdrawn": 0.0},
                    {"name": "شريك ثاني", "phone": "0504445566", "acc_code": "3101001", "share_pct": 50.0, "capital": 105000.0, "withdrawn": 0.0},
                ],
                "vouchers": [
                    {"id": "REC-001", "date": str(date.today()), "type": "سند قبض", "client": "عميل معاينة 1", "amount": 10000.0, "payment_method": "البنك", "bank_acc": "1102001", "employee": "موظف معاينة", "partner_exp": "", "emp_comm": 1.0, "total_deal_comm": 5.0, "rem_for_partners": 4.0, "net_to_partners": 9999.0, "notes": "دفعة معاينة", "posted": True}
                ],
            }
        ),
    }
    rebuild_tenant_accounting(st.session_state.tenants["preview_demo"])

# ==========================================
# شاشة الدخول وإدارة المشترين
# ==========================================
if st.session_state.current_tenant is None:
    st.markdown(
        '<div class="saas-header"><h1>منصة سداد السحابية المتكاملة 💼</h1>'
        '<p>نظام سداد الديون والمحاسبة متعدد المكاتب والشركات - النسخة الموحّدة</p></div>',
        unsafe_allow_html=True,
    )
    tab_login, tab_buyers_ctrl, tab_register, tab_pricing = st.tabs(
        ["🔐 تسجيل الدخول", "🎛️ إعدادات المشترين", "✨ تسجيل مشتري جديد", "💳 الباقات"]
    )

    with tab_login:
        t_keys = list(st.session_state.tenants.keys())
        sel_t = st.selectbox("اختر الحساب:", t_keys, format_func=lambda k: st.session_state.tenants[k]["name"])
        t_obj = ensure_tenant_defaults(st.session_state.tenants[sel_t])
        ok_lic, lic_txt = get_license_status(t_obj)
        st.info(lic_txt)
        role_sel = st.selectbox("الصلاحية:", ["إدارة", "محاسب (تحكم وإدخال كامل)", "شريك (اطلاع وتقارير)", "موظف تحصيل"])
        em = st.text_input("البريد الإلكتروني", value=t_obj["accountant_email"] if "محاسب" in role_sel else t_obj["admin_email"])
        pw = st.text_input("كلمة المرور", type="password", value="123" if role_sel == "موظف تحصيل" else "123456")
        if st.button("دخول المنصة 🔓"):
            if not ok_lic and "إدارة" not in role_sel:
                st.error("انتهت صلاحية النسخة التجريبية.")
            else:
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

    with tab_buyers_ctrl:
        b_keys = list(st.session_state.tenants.keys())
        sel_b = st.selectbox("اختر المشتري:", b_keys, key="b_ctrl_sel")
        b_obj = ensure_tenant_defaults(st.session_state.tenants[sel_b])
        with st.form("ctrl_form"):
            b_name = st.text_input("اسم المكتب", value=b_obj["name"])
            b_ed = st.selectbox("نوع النسخة", ["تجريبية", "أصلية"], index=1 if b_obj["edition_type"] == "أصلية" else 0)
            b_exp = st.date_input("تاريخ الانتهاء", value=parse_date_safe(b_obj["expiry_date"]))
            if st.form_submit_button("حفظ"):
                b_obj["name"] = b_name.strip() or b_obj["name"]
                b_obj["edition_type"] = b_ed
                b_obj["expiry_date"] = str(b_exp)
                st.success("تم التحديث.")
                st.rerun()

    with tab_register:
        with st.form("reg_form"):
            r_name = st.text_input("اسم المكتب الجديد")
            r_email = st.text_input("البريد الإلكتروني")
            r_pass = st.text_input("كلمة المرور", type="password")
            if st.form_submit_button("إنشاء الحساب"):
                if r_name and r_email and r_pass:
                    new_id = f"buyer_{len(st.session_state.tenants) + 1}"
                    st.session_state.tenants[new_id] = ensure_tenant_defaults(
                        {"name": r_name.strip(), "admin_email": r_email.strip(), "password_hash": hash_pass(r_pass)}
                    )
                    st.session_state.current_tenant = new_id
                    st.session_state.user_role = "إدارة"
                    st.session_state.logged_user_name = r_name.strip()
                    st.rerun()

    with tab_pricing:
        st.markdown('<div class="plan-card"><h3>الباقة المتقدمة</h3><p>مستخدمون غير محدودين، سندات، شركاء، ودراسة تمويل.</p></div>', unsafe_allow_html=True)
    st.stop()

# ==========================================
# النظام الداخلي للمنشأة
# ==========================================
tenant_id = st.session_state.current_tenant
tenant_data = ensure_tenant_defaults(st.session_state.tenants[tenant_id])
cur = tenant_data["currency"]
role = st.session_state.user_role or "إدارة"
_, lic_note = get_license_status(tenant_data)

with st.sidebar:
    st.image(tenant_data["logo"], width=60)
    st.markdown(f"**{tenant_data['name']}**")
    st.caption(f"{st.session_state.logged_user_name} | {role}")
    if st.button("🚪 تسجيل الخروج"):
        st.session_state.current_tenant = None
        st.rerun()
    menu = st.radio(
        "القائمة:",
        [
            "📊 لوحة التحكم",
            "💳 دراسة التمويل والالتزامات",
            "📝 سندات القبض والصرف",
            "👥 إدارة العملاء والديون",
            "💰 توزيع أرباح الشركاء",
            "📈 التقارير المالية الختامية",
        ],
    )

st.markdown(f"<div class='smak-bar'>{tenant_data['name']} | {lic_note}</div>", unsafe_allow_html=True)

if menu == "📊 لوحة التحكم":
    st.title("📊 لوحة التحكم")
    c1, c2, c3 = st.columns(3)
    c1.metric("العملاء", len(tenant_data["clients"]))
    c2.metric("السندات", len(tenant_data["vouchers"]))
    c3.metric("الشركاء", len(tenant_data["partners"]))
    if tenant_data["vouchers"]:
        st.dataframe(pd.DataFrame(tenant_data["vouchers"]), use_container_width=True)

elif menu == "💳 دراسة التمويل والالتزامات":
    st.title("💳 دراسة التمويل والالتزامات")
    u1, u2 = st.columns(2)
    f_sal = u1.file_uploader("تعريف راتب", type=["pdf", "png", "jpg", "jpeg", "txt", "csv"], key="u_sal")
    f_elm = u2.file_uploader("تقرير ملم (ELM)", type=["pdf", "png", "jpg", "jpeg", "txt", "csv"], key="u_elm")

    parts, names = [], []
    for tag, f_obj in [("تعريف الراتب", f_sal), ("تقرير ملم", f_elm)]:
        if f_obj is not None:
            names.append(f"{tag}: {f_obj.name}")
            txt, _ = extract_text_from_upload(f_obj)
            if txt.strip():
                parts.append(txt)

    st.session_state.setdefault("elig_paste", "")
    paste_txt = st.text_area("نص إضافي من التعريف أو برنت ملم:", key="elig_paste", height=80)
    if paste_txt.strip():
        parts.append(normalize_arabic_digits(paste_txt.strip()))

    parsed = parse_doc_metrics("\n\n".join(parts))
    st.session_state.setdefault("elig_name", "عميل جديد")
    st.session_state.setdefault("elig_basic", 10000.0)
    st.session_state.setdefault("elig_allow", 2500.0)
    st.session_state.setdefault("elig_bank", 2405.0)
    st.session_state.setdefault("elig_car", 1295.0)
    st.session_state.setdefault("elig_default", False)

    if (names or paste_txt.strip()) and st.button("🔄 تحديث بيانات العميل من المرفقات الآن"):
        if parsed.get("client_name"):
            st.session_state["elig_name"] = parsed["client_name"]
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

    offer = calculate_entity_offer(entity, basic + allow, bank_loan + car_loan, real_estate, tenure, is_retiree=retiree)
    ai_txt, lbl = ai_synthesize_analysis(
        "eligibility",
        tenant_data,
        {"client_name": client_name, "offer": offer, "tot_inc": basic + allow, "tot_commit": bank_loan + car_loan, "docs_summary": ", ".join(names) or "بدون مرفقات", "has_default": has_default},
    )
    st.caption(lbl)
    st.markdown(f"<div class='ai-panel'>{ai_txt.replace(chr(10), '<br>')}</div>", unsafe_allow_html=True)
    render_print_actions("elig", f"أهلية {client_name}", tenant_data["name"], tenant_id, "ELIGIBILITY", client_name, ai_txt.replace(chr(10), "<br>"), ai_txt)

elif menu == "📝 سندات القبض والصرف":
    st.title("📝 سندات القبض والصرف")
    if tenant_data["clients"]:
        with st.form("v_form"):
            c_sel = st.selectbox("العميل", [c["name"] for c in tenant_data["clients"]])
            amt = st.number_input("المبلغ", min_value=1.0, value=1000.0)
            note = st.text_input("البيان", "دفعة سداد")
            if st.form_submit_button("ترحيل سند قبض"):
                v_id = f"REC-{len(tenant_data['vouchers']) + 1:03d}"
                tenant_data["vouchers"].append({"id": v_id, "date": str(date.today()), "type": "سند قبض", "client": c_sel, "amount": float(amt), "bank_acc": "1102001", "notes": note})
                rebuild_tenant_accounting(tenant_data)
                st.success(f"تم ترحيل {v_id}")
                st.rerun()
    if tenant_data["vouchers"]:
        st.dataframe(pd.DataFrame(tenant_data["vouchers"]), use_container_width=True)

elif menu == "👥 إدارة العملاء والديون":
    st.title("👥 إدارة العملاء والديون")
    with st.form("c_form"):
        cn = st.text_input("اسم العميل")
        cd = st.number_input("إجمالي الدين", min_value=0.0, value=10000.0)
        if st.form_submit_button("إضافة عميل"):
            if cn.strip():
                tenant_data["clients"].append({"id": f"C{len(tenant_data['clients'])+1:03d}", "name": cn.strip(), "acc_code": "1103001", "total_debt": float(cd), "paid": 0.0, "remaining": float(cd)})
                rebuild_tenant_accounting(tenant_data)
                st.rerun()
    if tenant_data["clients"]:
        st.dataframe(pd.DataFrame(tenant_data["clients"]), use_container_width=True)

elif menu == "💰 توزيع أرباح الشركاء":
    st.title("💰 توزيع أرباح الشركاء")
    if tenant_data["partners"]:
        st.dataframe(pd.DataFrame(tenant_data["partners"]), use_container_width=True)
    else:
        st.info("لا يوجد شركاء مضافون.")

elif menu == "📈 التقارير المالية الختامية":
    st.title("📈 التقارير المالية الختامية")
    txt, _ = ai_synthesize_analysis("reports", tenant_data, {})
    st.markdown(f"<div class='printable-report'>{txt.replace(chr(10), '<br>')}</div>", unsafe_allow_html=True)
    render_signature_block("المحاسب", "المدير العام")
    render_print_actions("fin", "التقارير الختامية", tenant_data["name"], tenant_id, "FINAL", str(date.today()), txt.replace(chr(10), "<br>"), txt)
