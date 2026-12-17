import streamlit as st
import pandas as pd
from datetime import datetime, timedelta, date
import hashlib
import urllib.parse
import base64

st.set_page_config(
    page_title="منصة سداد السحابية - نظام إدارة الديون والمحاسبة المتكامل",
    page_icon="💼",
    layout="wide",
    initial_sidebar_state="expanded"
)

st.markdown("""
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Cairo:wght@300;400;600;700&display=swap');
    html, body, [data-testid="stSidebar"], .stMarkdown, .stSelectbox, .stButton, div, span, label, input, textarea {
        font-family: 'Cairo', sans-serif !important;
        direction: RTL !important;
        text-align: right !important;
    }
    .stApp {
        background-color: #f1f5f9;
    }
    .saas-header {
        background: linear-gradient(135deg, #0f172a 0%, #1e3a8a 65%, #1d4ed8 100%);
        color: white;
        padding: 28px 30px;
        border-radius: 15px;
        margin-bottom: 22px;
        text-align: center !important;
        box-shadow: 0 6px 18px rgba(15, 23, 42, 0.16);
        border-bottom: 4px solid #38bdf8;
    }
    .saas-header h1, .saas-header h2, .saas-header p {
        text-align: center !important;
        color: white !important;
    }
    .smak-bar {
        background-color: #e2e8f0;
        border: 1px solid #94a3b8;
        border-right: 6px solid #0f172a;
        padding: 10px 16px;
        border-radius: 8px;
        margin-bottom: 14px;
        font-weight: 700;
        color: #0f172a;
    }
    .metric-card {
        background-color: #ffffff;
        border-radius: 12px;
        padding: 18px;
        box-shadow: 0 4px 6px rgba(0,0,0,0.04);
        border-right: 6px solid #1e3a8a;
        margin-bottom: 12px;
    }
    .plan-card {
        background-color: #f8fafc;
        border: 1px solid #e2e8f0;
        border-radius: 12px;
        padding: 20px;
        text-align: center;
        box-shadow: 0 4px 6px rgba(0,0,0,0.02);
    }
    .eligibility-box {
        padding: 18px;
        border-radius: 10px;
        margin-bottom: 15px;
        font-weight: bold;
    }
    .receipt-box {
        background-color: #fff;
        border: 2px dashed #1e3a8a;
        border-radius: 12px;
        padding: 25px;
        margin-top: 15px;
        box-shadow: 0 4px 10px rgba(0,0,0,0.05);
    }
    .stButton>button {
        width: 100%;
        font-family: 'Cairo', sans-serif;
        font-weight: bold;
        border-radius: 8px;
    }
    </style>
    """, unsafe_allow_html=True)

def hash_pass(p: str) -> str:
    return hashlib.sha256(str(p).encode()).hexdigest()

def base_daman_chart():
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

def get_license_status(t_data: dict):
    edition = t_data.get("edition_type", "أصلية")
    if edition == "أصلية":
        return True, "نسخة أصلية مفعّلة بالكامل"
    exp_d = parse_date_safe(t_data.get("expiry_date", str(date.today())))
    days_left = (exp_d - date.today()).days
    if days_left < 0:
        return False, f"انتهت فترة النسخة التجريبية بتاريخ {exp_d} (منذ {abs(days_left)} يوم)"
    return True, f"نسخة تجريبية نشطة — متبقي {days_left} يوم (تنتهي في {exp_d})"

def rebuild_tenant_accounting(t_data):
    for code, acc in t_data["chart"].items():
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
        client_code = client_obj["acc_code"] if client_obj and client_obj.get("acc_code") in t_data["chart"] else ("1103001" if "1103001" in t_data["chart"] else None)

        if v_type == "سند قبض":
            debit_acc = bank_code if bank_code in t_data["chart"] else None
            credit_acc = client_code if client_code else ("4101001" if "4101001" in t_data["chart"] else None)
        else:
            debit_acc = str(v.get("debit_acc", "5101002"))
            if debit_acc not in t_data["chart"]:
                debit_acc = "5101002" if "5101002" in t_data["chart"] else None
            credit_acc = bank_code if bank_code in t_data["chart"] else None

        if debit_acc and credit_acc and amt > 0:
            t_data["journal"].append({
                "entry_id": entry_counter, "date": v_date, "voucher_id": v_id,
                "acc_code": debit_acc, "acc_name": t_data["chart"][debit_acc]["name"],
                "debit": amt, "credit": 0.0, "notes": f"{v_type} {v_id}: {notes}"
            })
            if t_data["chart"][debit_acc]["balance_type"] == "مدين":
                t_data["chart"][debit_acc]["balance"] += amt
            else:
                t_data["chart"][debit_acc]["balance"] -= amt

            t_data["journal"].append({
                "entry_id": entry_counter, "date": v_date, "voucher_id": v_id,
                "acc_code": credit_acc, "acc_name": t_data["chart"][credit_acc]["name"],
                "debit": 0.0, "credit": amt, "notes": f"{v_type} {v_id}: {notes}"
            })
            if t_data["chart"][credit_acc]["balance_type"] == "دائن":
                t_data["chart"][credit_acc]["balance"] += amt
            else:
                t_data["chart"][credit_acc]["balance"] -= amt

            if emp_comm > 0 and "5101001" in t_data["chart"] and "2102001" in t_data["chart"]:
                t_data["journal"].append({
                    "entry_id": entry_counter, "date": v_date, "voucher_id": v_id,
                    "acc_code": "5101001", "acc_name": t_data["chart"]["5101001"]["name"],
                    "debit": emp_comm, "credit": 0.0, "notes": f"عمولة ({emp_name}) - {v_id}"
                })
                t_data["chart"]["5101001"]["balance"] += emp_comm

                t_data["journal"].append({
                    "entry_id": entry_counter, "date": v_date, "voucher_id": v_id,
                    "acc_code": "2102001", "acc_name": t_data["chart"]["2102001"]["name"],
                    "debit": 0.0, "credit": emp_comm, "notes": f"مستحق عمولة ({emp_name}) - {v_id}"
                })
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

if 'saas_initialized' not in st.session_state:
    st.session_state.saas_initialized = True
    st.session_state.current_tenant = None
    st.session_state.user_role = None
    st.session_state.logged_user_name = None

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
            "journal": []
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
            "non_employees": [
                {"name": "وسيط خارجي (غير موظف)", "phone": "0552223344", "fixed_comm": 1.0}
            ],
            "commissions": [],
            "partners": [
                {"name": "شريك أول", "phone": "0503334455", "acc_code": "3101001", "share_pct": 50.0, "capital": 105000.0, "withdrawn": 0.0},
                {"name": "شريك ثاني", "phone": "0504445566", "acc_code": "3101001", "share_pct": 50.0, "capital": 105000.0, "withdrawn": 0.0}
            ],
            "vouchers": [
                {"id": "REC-001", "date": str(date.today()), "type": "سند قبض", "client": "عميل معاينة 1", "amount": 10000.0, "payment_method": "البنك", "bank_acc": "1102001", "employee": "موظف معاينة", "partner_exp": "", "emp_comm": 1.0, "total_deal_comm": 5.0, "rem_for_partners": 4.0, "net_to_partners": 9999.0, "notes": "دفعة معاينة مع عمولة 1 ر.س من 5 ر.س", "posted": True}
            ],
            "journal": []
        }
    }
    rebuild_tenant_accounting(st.session_state.tenants["preview_demo"])

if st.session_state.current_tenant is None:
    st.markdown("""
    <div class="saas-header">
        <h1>منصة سداد السحابية المتكاملة 💼</h1>
        <p style="font-size: 18px;">نظام سداد الديون والمحاسبة متعدد المكاتب والشركات - الإصدار الاحترافي (بأسلوب سماك المحاسبي)</p>
    </div>
    """, unsafe_allow_html=True)

    tab_login, tab_buyers_ctrl, tab_register, tab_pricing = st.tabs([
        "🔐 تسجيل دخول المكاتب والموظفين",
        "🎛️ إعدادات المشترين والنسخة التجريبية",
        "✨ تسجيل مشتري / مكتب جديد",
        "💳 باقات الاشتراك"
    ])

    with tab_login:
        col_l, _ = st.columns([1, 1])
        with col_
