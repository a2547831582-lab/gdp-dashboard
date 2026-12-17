import streamlit as st
import pandas as pd
from datetime import datetime, timedelta, date
import hashlib
import urllib.parse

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
        padding: 26px 30px;
        border-radius: 14px;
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

if 'saas_initialized' not in st.session_state:
    st.session_state.saas_initialized = True
    st.session_state.current_tenant = None
    st.session_state.user_role = None
    st.session_state.logged_user_name = None

    st.session_state.tenants = {
        "daman_office": {
            "name": "مكتب ضمان السداد لتحصيل وسداد الديون",
            "logo": "https://cdn-icons-png.flaticon.com/512/2830/2830284.png",
            "admin_email": "daman@sadad.sa",
            "accountant_email": "acc@sadad.sa",
            "accountant_pass": "123456",
            "password_hash": hashlib.sha256("123456".encode()).hexdigest(),
            "plan": "الباقة المتقدمة",
            "expiry_date": "2027-12-31",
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
        "comp_101": {
            "name": "مؤسسة سداد الرياض لخدمات التحصيل",
            "logo": "https://cdn-icons-png.flaticon.com/512/2830/2830284.png",
            "admin_email": "admin@sadad-riyadh.com",
            "accountant_email": "acc@sadad-riyadh.com",
            "accountant_pass": "123456",
            "password_hash": hashlib.sha256("123456".encode()).hexdigest(),
            "plan": "الباقة المتقدمة",
            "expiry_date": "2027-12-31",
            "currency": "ر.س",
            "share_link": "https://gdp-dashboard-7pagcfzag6b.streamlit.app/?view=partner_101",
            "chart": {
                "1101001": {"name": "صندوق النقدية الرئيسي", "type": "أصول متداولة", "balance_type": "مدين", "opening_balance": 45000.0, "balance": 45000.0},
                "1102001": {"name": "مصرف الراجحي - البنك", "type": "أصول متداولة", "balance_type": "مدين", "opening_balance": 350000.0, "balance": 350000.0},
                "1102002": {"name": "حساب الشبكة (مدى)", "type": "أصول متداولة", "balance_type": "مدين", "opening_balance": 125000.0, "balance": 125000.0},
                "1103001": {"name": "ذمم العملاء - شركة الفهد للتجارة", "type": "أصول متداولة", "balance_type": "مدين", "opening_balance": 120000.0, "balance": 120000.0},
                "1103002": {"name": "ذمم العملاء - مؤسسة الرياض للمقاولات", "type": "أصول متداولة", "balance_type": "مدين", "opening_balance": 230000.0, "balance": 230000.0},
                "1103003": {"name": "ذمم العملاء - العميل محمد بن علي", "type": "أصول متداولة", "balance_type": "مدين", "opening_balance": 95000.0, "balance": 95000.0},
                "2101001": {"name": "ذمم الدائنين - مكاتب السداد الشريكة", "type": "التزامات متداولة", "balance_type": "دائن", "opening_balance": 15000.0, "balance": 15000.0},
                "2102001": {"name": "مستحقات عمولات الموظفين", "type": "التزامات متداولة", "balance_type": "دائن", "opening_balance": 680.0, "balance": 680.0},
                "3101001": {"name": "رأس مال الشريك (أحمد خالد)", "type": "حقوق ملكية", "balance_type": "دائن", "opening_balance": 500000.0, "balance": 500000.0},
                "3101002": {"name": "رأس مال الشريك (سلطان العتيبي)", "type": "حقوق ملكية", "balance_type": "دائن", "opening_balance": 400000.0, "balance": 400000.0},
                "3102001": {"name": "أرباح موزعة ومسحوبات الشركاء", "type": "حقوق ملكية", "balance_type": "دائن", "opening_balance": 0.0, "balance": 0.0},
                "4101001": {"name": "إيرادات عمولات سداد الديون", "type": "إيرادات", "balance_type": "دائن", "opening_balance": 140000.0, "balance": 140000.0},
                "5101001": {"name": "مصروفات عمولات تحصيل الموظفين", "type": "مصروفات", "balance_type": "مدين", "opening_balance": 680.0, "balance": 680.0},
                "5101002": {"name": "مصروفات إدارية وتشغيلية", "type": "مصروفات", "balance_type": "مدين", "opening_balance": 8500.0, "balance": 8500.0},
            },
            "clients": [
                {"id": "C001", "name": "شركة الفهد للتجارة", "acc_code": "1103001", "phone": "0501234567", "total_debt": 250000.0, "paid": 130000.0, "remaining": 120000.0, "commission_rate": 10.0, "due_date": str(date.today() + timedelta(days=2)), "status": "نشط"},
                {"id": "C002", "name": "مؤسسة الرياض للمقاولات", "acc_code": "1103002", "phone": "0559876543", "total_debt": 400000.0, "paid": 170000.0, "remaining": 230000.0, "commission_rate": 8.0, "due_date": str(date.today() + timedelta(days=10)), "status": "تحت الجدولة"},
                {"id": "C003", "name": "العميل محمد بن علي", "acc_code": "1103003", "phone": "0543210987", "total_debt": 150000.0, "paid": 55000.0, "remaining": 95000.0, "commission_rate": 12.0, "due_date": str(date.today() - timedelta(days=1)), "status": "متأخر"},
            ],
            "employees": [
                {"id": "EMP01", "name": "أحمد منصور", "email": "ahmed@sadad.com", "password": "123", "role": "مسؤول تحصيل", "comm_type": "مبلغ مقطوع", "comm_val": 1.0, "comm_pct": 0.0, "total_earned_comm": 150.0},
                {"id": "EMP02", "name": "خالد العتيبي", "email": "khaled@sadad.com", "password": "123", "role": "مسؤول تحصيل", "comm_type": "نسبة مئوية", "comm_val": 5.0, "comm_pct": 5.0, "total_earned_comm": 320.0},
                {"id": "EMP03", "name": "سارة القحطاني", "email": "sara@sadad.com", "password": "123", "role": "محاسب تحصيل", "comm_type": "مبلغ + نسبة", "comm_val": 2.0, "comm_pct": 3.0, "total_earned_comm": 210.0}
            ],
            "non_employees": [],
            "commissions": [],
            "partners": [
                {"name": "أحمد خالد", "acc_code": "3101001", "share_pct": 60.0, "capital": 500000.0, "withdrawn": 15000.0, "access_code": "SH-AHMED"},
                {"name": "سلطان العتيبي", "acc_code": "3101002", "share_pct": 40.0, "capital": 400000.0, "withdrawn": 10000.0, "access_code": "SH-SULTAN"}
            ],
            "vouchers": [
                {"id": "REC-001", "date": "2024-01-10", "type": "سند قبض", "client": "شركة الفهد للتجارة", "amount": 5000.0, "payment_method": "الصندوق", "bank_acc": "1101001", "employee": "أحمد منصور", "partner_exp": "", "emp_comm": 1.0, "net_to_partners": 4999.0, "notes": "قسط يناير المحصل نقداً", "posted": True},
                {"id": "REC-002", "date": "2024-01-12", "type": "سند قبض", "client": "مؤسسة الرياض للمقاولات", "amount": 10000.0, "payment_method": "البنك", "bank_acc": "1102001", "employee": "خالد العتيبي", "partner_exp": "", "emp_comm": 500.0, "net_to_partners": 9500.0, "notes": "حوالة مصرف الراجحي", "posted": True},
                {"id": "REC-003", "date": "2024-01-14", "type": "سند قبض", "client": "العميل محمد بن علي", "amount": 3000.0, "payment_method": "الشبكة", "bank_acc": "1102002", "employee": "سارة القحطاني", "partner_exp": "", "emp_comm": 92.0, "net_to_partners": 2908.0, "notes": "دفع عبر جهاز مدى", "posted": True},
            ],
            "journal": []
        }
    }

def rebuild_tenant_accounting(t_data):
    """إعادة احتساب أرصدة شجرة الحسابات ودفتر اليومية وأرصدة العملاء من السندات"""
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

if not st.session_state.tenants["comp_101"]["journal"] and st.session_state.tenants["comp_101"]["vouchers"]:
    rebuild_tenant_accounting(st.session_state.tenants["comp_101"])

if st.session_state.current_tenant is None:
    st.markdown("""
    <div class="saas-header">
        <h1>منصة سداد السحابية المتكاملة 💼</h1>
        <p style="font-size: 18px;">نظام سداد الديون والمحاسبة متعدد المكاتب والشركات - الإصدار الاحترافي (بأسلوب سماك المحاسبي)</p>
    </div>
    """, unsafe_allow_html=True)

    tab_login, tab_register, tab_pricing = st.tabs(["🔐 تسجيل دخول المكاتب والموظفين", "✨ تسجيل مكتب جديد (تجربة مجانية)", "💳 باقات الاشتراك"])

    with tab_login:
        col_l, _ = st.columns([1, 1])
        with col_l:
            st.subheader("تسجيل الدخول الآمن")
            version_choice = st.radio(
                "اختر النسخة المطلوبة:",
                [
                    "مكتب ضمان السداد (النسخة المطوّرة بأسلوب سماك)",
                    "النسخة الكلاسيكية / التعلمية (بيانات افتراضية)",
                    "دخول حساب مسجل / مخصص"
                ]
            )
            user_type = st.selectbox("نوع الحساب / الصلاحية:", ["إدارة", "محاسب (تحكم وإدخال كامل)", "شريك (اطلاع وتقارير)", "موظف تحصيل"])

            if version_choice == "مكتب ضمان السداد (النسخة المطوّرة بأسلوب سماك)":
                default_email = "acc@sadad.sa" if "محاسب" in user_type else "daman@sadad.sa"
            elif version_choice == "النسخة الكلاسيكية / التعلمية (بيانات افتراضية)":
                default_email = "ahmed@sadad.com" if user_type == "موظف تحصيل" else "admin@sadad-riyadh.com"
            else:
                default_email = ""

            login_email = st.text_input("اسم المستخدم أو البريد الإلكتروني", value=default_email)
            login_pass = st.text_input("كلمة المرور", type="password", value="123" if user_type == "موظف تحصيل" else "123456")

            if st.button("دخول المنصة 🔓"):
                if version_choice == "مكتب ضمان السداد (النسخة المطوّرة بأسلوب سماك)":
                    daman = st.session_state.tenants["daman_office"]
                    valid_admin = (login_email == daman["admin_email"] and daman["password_hash"] == hashlib.sha256(login_pass.encode()).hexdigest())
                    valid_acc = (login_email == daman["accountant_email"] and login_pass == daman["accountant_pass"])
                    valid_partner = ("شريك" in user_type and login_pass == "123456")
                    if valid_admin or valid_acc or valid_partner:
                        st.session_state.current_tenant = "daman_office"
                        st.session_state.user_role = user_type
                        st.session_state.logged_user_name = login_email or daman["name"]
                        st.rerun()
                    else:
                        st.error("بيانات الدخول غير صحيحة! (الإدارة: daman@sadad.sa | المحاسب: acc@sadad.sa | كلمة المرور: 123456)")
                elif version_choice == "النسخة الكلاسيكية / التعلمية (بيانات افتراضية)":
                    st.session_state.current_tenant = "comp_101"
                    st.session_state.user_role = user_type
                    st.session_state.logged_user_name = "مستخدم النسخة التعلمية"
                    st.rerun()
                else:
                    found = False
                    for t_id, t_data in st.session_state.tenants.items():
                        if login_email == t_data["admin_email"] and t_data["password_hash"] == hashlib.sha256(login_pass.encode()).hexdigest():
                            st.session_state.current_tenant = t_id
                            st.session_state.user_role = user_type
                            st.session_state.logged_user_name = t_data["name"]
                            found = True
                            break
                        elif login_email == t_data.get("accountant_email") and login_pass == t_data.get("accountant_pass"):
                            st.session_state.current_tenant = t_id
                            st.session_state.user_role = "محاسب (تحكم وإدخال كامل)"
                            st.session_state.logged_user_name = f"محاسب - {t_data['name']}"
                            found = True
                            break
                        for emp in t_data["employees"]:
                            if emp["email"] == login_email and emp["password"] == login_pass:
                                st.session_state.current_tenant = t_id
                                st.session_state.user_role = "موظف تحصيل"
                                st.session_state.logged_user_name = emp["name"]
                                found = True
                                break
                        if found:
                            break
                    if found:
                        st.rerun()
                    else:
                        st.error("بيانات الدخول غير صحيحة!")

    with tab_register:
        col_r, _ = st.columns([1, 1])
        with col_r:
            st.subheader("افتح حساباً لمكتبك الآن (تجربة 14 يوماً)")
            new_comp_name = st.text_input("اسم المؤسسة / المكتب")
            new_email = st.text_input("البريد الإلكتروني للإدارة")
            new_pass = st.text_input("كلمة المرور المطلوبة", type="password")
            selected_plan = st.selectbox("اختر باقة الاشتراك لبدء التجربة:", ["الباقة الأساسية", "الباقة المتقدمة", "باقة المؤسسات"])

            if st.button("إنشاء الحساب وبدء التشغيل 🚀"):
                if new_comp_name and new_email and new_pass:
                    t_id = f"comp_{len(st.session_state.tenants)+101}"
                    st.session_state.tenants[t_id] = {
                        "name": new_comp_name,
                        "logo": "https://cdn-icons-png.flaticon.com/512/2830/2830284.png",
                        "admin_email": new_email,
                        "accountant_email": f"acc@{new_email.split('@')[-1]}" if "@" in new_email else "acc@office.sa",
                        "accountant_pass": new_pass,
                        "password_hash": hashlib.sha256(new_pass.encode()).hexdigest(),
                        "plan": selected_plan,
                        "expiry_date": (datetime.now() + timedelta(days=14)).strftime("%Y-%m-%d"),
                        "currency": "ر.س",
                        "share_link": f"https://gdp-dashboard-7pagcfzag6b.streamlit.app/?view={t_id}",
                        "chart": base_daman_chart(),
                        "clients": [],
                        "employees": [],
                        "non_employees": [],
                        "commissions": [],
                        "partners": [],
                        "vouchers": [],
                        "journal": []
                    }
                    st.session_state.current_tenant = t_id
                    st.session_state.user_role = "إدارة"
                    st.session_state.logged_user_name = new_comp_name
                    st.rerun()
                else:
                    st.error("يرجى ملء جميع الحقول.")

    with tab_pricing:
        st.subheader("باقات الاشتراك في منصة سداد")
        p_col1, p_col2, p_col3 = st.columns(3)
        with p_col1:
            st.markdown("""<div class="plan-card"><h3>الباقة الأساسية</h3><h2 style="color:#1e3a8a;">299 ر.س <span style="font-size:14px;">/ شهرياً</span></h2><hr><p>مستخدم واحد (مدير)</p><p>حتى 50 عميل مديونية</p><p>سندات قبض وصرف</p><p>شجرة الحسابات واليومية</p></div>""", unsafe_allow_html=True)
        with p_col2:
            st.markdown("""<div class="plan-card" style="border: 2px solid #1e3a8a;"><span style="background:#1e3a8a; color:white; padding:3px 10px; border-radius:15px; font-size:12px;">الأكثر طلباً ⭐</span><h3>الباقة المتقدمة</h3><h2 style="color:#1e3a8a;">699 ر.س <span style="font-size:14px;">/ شهرياً</span></h2><hr><p>مستخدمين وموظفين غير محدودين</p><p>عملاء مديونية غير محدودين</p><p><b>عمولات الموظفين وغير الموظفين</b></p><p><b>دراسة التمويل والالتزامات</b></p><p>توزيع أرباح الشركاء والتقارير</p></div>""", unsafe_allow_html=True)
        with p_col3:
            st.markdown("""<div class="plan-card"><h3>باقة المؤسسات</h3><h2 style="color:#1e3a8a;">1,499 ر.س <span style="font-size:14px;">/ شهرياً</span></h2><hr><p>كل ميزات الباقة المتقدمة</p><p>تخصيص الشعار والهوية بالكامل</p><p>ربط نطاق خاص (Domain)</p><p>دعم فني مخصص 24/7</p><p>نسخ احتياطي سحابي تلقائي</p></div>""", unsafe_allow_html=True)
    st.stop()

tenant_id = st.session_state.current_tenant
tenant_data = st.session_state.tenants[tenant_id]
cur = tenant_data["currency"]
role = st.session_state.user_role

for k_acc, v_acc in tenant_data["chart"].items():
    if "opening_balance" not in v_acc:
        v_acc["opening_balance"] = float(v_acc.get("balance", 0.0))

with st.sidebar:
    st.image(tenant_data["logo"], width=65)
    st.markdown(f"<h3 style='color:#1e3a8a; margin:0;'>{tenant_data['name']}</h3>", unsafe_allow_html=True)
    st.markdown(f"👤 المستخدم: **{st.session_state.logged_user_name}**")
    st.markdown(f"🛡️ الصلاحية: **{role}**")
    st.markdown(f"💼 الباقة: **{tenant_data['plan']}**")

    if st.button("🚪 تسجيل الخروج"):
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
            "🧑‍💼 إدارة الموظفين والعمولات",
            "🏦 الخزينة والبنك والشبكة",
            "💰 توزيع أرباح الشركاء",
            "📈 التقارير المالية الختامية",
            "⚙️ إعدادات الشركة والشعار والروابط"
        ]
    elif "شريك" in role:
        menu_options = [
            "📊 لوحة التحكم والمؤشرات",
            "💰 توزيع أرباح الشركاء",
            "📈 التقارير المالية الختامية",
            "📖 دفتر اليومية العامة",
            "⚖️ ميزان المراجعة"
        ]
    else:
        menu_options = [
            "📊 لوحة الموظف وعمولاتي",
            "🔔 تنبيهات الاستحقاق والواتساب",
            "📝 سندات القبض والصرف",
            "👥 إدارة العملاء والديون",
            "💳 دراسة التمويل والالتزامات",
            "📖 دفتر اليومية العامة"
        ]
    menu = st.radio("الخيارات المتاحة:", menu_options)

st.markdown(f"<div class='smak-bar'>🏛️ {tenant_data['name']} &nbsp;|&nbsp; واجهة محاسبية بنمط سماك &nbsp;|&nbsp; المستخدم: {role}</div>", unsafe_allow_html=True)

if menu == "📊 لوحة التحكم والمؤشرات":
    st.title("📊 لوحة التحكم والملخص المالي للمنشأة")
    total_debts = sum(float(c.get('total_debt', 0.0)) for c in tenant_data["clients"])
    total_paid = sum(float(c.get('paid', 0.0)) for c in tenant_data["clients"])
    remaining_debts = sum(float(c.get('remaining', 0.0)) for c in tenant_data["clients"])
    cash_bal = float(tenant_data["chart"].get("1101001", {}).get("balance", 0.0))
    bank_bal = float(tenant_data["chart"].get("1102001", {}).get("balance", 0.0))
    net_bal = float(tenant_data["chart"].get("1102002", {}).get("balance", 0.0))

    c1, c2, c3, c4 = st.columns(4)
    with c1:
        st.markdown(f"""<div class='metric-card'><h4 style='color:#1e3a8a; margin:0;'>إجمالي الديون</h4><h2 style='margin:10px 0;'>{total_debts:,.2f} {cur}</h2><small>قيد المتابعة</small></div>""", unsafe_allow_html=True)
    with c2:
        pct_paid = (total_paid / total_debts * 100) if total_debts > 0 else 0.0
        st.markdown(f"""<div class='metric-card' style='border-right-color:#10b981;'><h4 style='color:#10b981; margin:0;'>المحصل والمسدد</h4><h2 style='margin:10px 0;'>{total_paid:,.2f} {cur}</h2><small>بنسبة تحصيل {pct_paid:.1f}%</small></div>""", unsafe_allow_html=True)
    with c3:
        st.markdown(f"""<div class='metric-card' style='border-right-color:#ef4444;'><h4 style='color:#ef4444; margin:0;'>المتبقي المستحق</h4><h2 style='margin:10px 0;'>{remaining_debts:,.2f} {cur}</h2><small>ديون جارية</small></div>""", unsafe_allow_html=True)
    with c4:
        st.markdown(f"""<div class='metric-card' style='border-right-color:#f59e0b;'><h4 style='color:#f59e0b; margin:0;'>إجمالي السيولة</h4><h2 style='margin:10px 0;'>{cash_bal+bank_bal+net_bal:,.2f} {cur}</h2><small>صندوق + بنك + شبكة</small></div>""", unsafe_allow_html=True)

    st.markdown("---")
    st.subheader("💳 أرصدة قنوات السداد")
    col_chan1, col_chan2, col_chan3 = st.columns(3)
    col_chan1.info(f"💵 الصندوق (كاش): {cash_bal:,.2f} {cur}")
    col_chan2.success(f"🏦 الحساب البنكي: {bank_bal:,.2f} {cur}")
    col_chan3.warning(f"📶 حساب الشبكة (مدى): {net_bal:,.2f} {cur}")

    st.markdown("---")
    st.subheader("📋 آخر سندات التحصيل والقبض")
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
            try:
                due_d = date.fromisoformat(due_str[:10])
                days_left = (due_d - today_d).days
            except Exception:
                days_left = 0

            if rem > 0:
                if days_left < 0:
                    alert_state = f"متأخر ({abs(days_left)} يوم)"
                elif days_left <= 3:
                    alert_state = f"مستحق قريباً (خلال {days_left} يوم)"
                else:
                    alert_state = f"قادم (بعد {days_left} يوم)"

                alert_rows.append({
                    "العميل": c["name"],
                    "الجوال": c.get("phone", ""),
                    "المتبقي": f"{rem:,.2f} {cur}",
                    "تاريخ الاستحقاق": due_str[:10],
                    "حالة التنبيه": alert_state
                })

        if alert_rows:
            st.dataframe(pd.DataFrame(alert_rows), use_container_width=True)
        else:
            st.success("جميع المديونيات مسددة ولا توجد مستحقات متبقية.")

        st.markdown("---")
        st.subheader("📲 تجهيز وإرسال تنبيه واتساب للعميل")
        c_pick = st.selectbox("اختر العميل:", [c["name"] for c in tenant_data["clients"]])
        c_obj = next(c for c in tenant_data["clients"] if c["name"] == c_pick)
        default_msg = (
            f"السلام عليكم {c_obj['name']}، نذكركم من {tenant_data['name']} "
            f"بأن المبلغ المتبقي المستحق هو {float(c_obj.get('remaining', 0.0)):,.2f} {cur} "
            f"بتاريخ استحقاق {c_obj.get('due_date', str(today_d))}. نأمل التواصل لتنسيق السداد."
        )
        wa_msg = st.text_area("نص رسالة التنبيه:", value=default_msg, height=110)
        wa_link = whatsapp_url(c_obj.get("phone", ""), wa_msg)
        st.link_button("💬 فتح واتساب وإرسال التنبيه الآن", wa_link)

elif menu == "📊 لوحة الموظف وعمولاتي":
    st.title(f"🧑‍💼 لوحة تحكم الموظف: {st.session_state.logged_user_name}")
    emp_obj = next((e for e in tenant_data["employees"] if e["name"] == st.session_state.logged_user_name), None)
    if emp_obj:
        col_e1, col_e2, col_e3 = st.columns(3)
        col_e1.metric("إجمالي العمولات المستحقة", f"{float(emp_obj.get('total_earned_comm', 0.0)):,.2f} {cur}")
        col_e2.metric("طريقة الاحتساب", f"{emp_obj.get('comm_type', '')}")
        col_e3.metric("قيمة العمولة الأساسية", f"{emp_obj.get('comm_val', 0.0)}")
    my_vouchers = [v for v in tenant_data["vouchers"] if st.session_state.logged_user_name in str(v.get("employee", ""))]
    if my_vouchers:
        st.dataframe(pd.DataFrame(my_vouchers), use_container_width=True)
    else:
        st.info("لا توجد سندات مسجلة باسمك حتى الآن.")

elif menu == "🌳 شجرة الحسابات":
    st.title("🌳 شجرة ودليل الحسابات المحاسبية")
    with st.expander("➕ إضافة حساب جديد"):
        with st.form("حساب_جديد"):
            code = st.text_input("رمز الحساب")
            name = st.text
