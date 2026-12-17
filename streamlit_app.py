import streamlit as st
import pandas as pd
from datetime import datetime, timedelta
import hashlib

st.set_page_config(
    page_title="منصة سداد السحابية - نظام إدارة الديون والمحاسبة المتكامل",
    page_icon="💼",
    layout="wide",
    initial_sidebar_state="expanded"
)

st.markdown("""
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Cairo:wght@300;400;600;700&display=swap');
    html, body, [data-testid="stSidebar"], .stMarkdown, .stSelectbox, .stButton, div, span, label, input {
        font-family: 'Cairo', sans-serif !important;
        direction: RTL !important;
        text-align: right !important;
    }
    .saas-header {
        background: linear-gradient(135deg, #1e3a8a, #0f172a);
        color: white;
        padding: 30px;
        border-radius: 15px;
        margin-bottom: 25px;
        text-align: center !important;
        box-shadow: 0 4px 15px rgba(30, 58, 138, 0.2);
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
        padding: 20px;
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

if 'saas_initialized' not in st.session_state:
    st.session_state.saas_initialized = True
    st.session_state.current_tenant = None
    st.session_state.user_role = None
    st.session_state.logged_user_name = None

    st.session_state.tenants = {
        "comp_101": {
            "name": "مؤسسة سداد الرياض لخدمات التحصيل",
            "logo": "https://cdn-icons-png.flaticon.com/512/2830/2830284.png",
            "admin_email": "admin@sadad-riyadh.com",
            "password_hash": hashlib.sha256("123456".encode()).hexdigest(),
            "plan": "الباقة المتقدمة",
            "expiry_date": "2027-12-31",
            "currency": "ر.س",
            "chart": {
                "1101001": {"name": "صندوق النقدية الرئيسي", "type": "أصول متداولة", "balance_type": "مدين", "balance": 45000.0},
                "1102001": {"name": "مصرف الراجحي - البنك", "type": "أصول متداولة", "balance_type": "مدين", "balance": 350000.0},
                "1102002": {"name": "حساب الشبكة (مدى)", "type": "أصول متداولة", "balance_type": "مدين", "balance": 125000.0},
                "1103001": {"name": "ذمم العملاء - شركة الفهد للتجارة", "type": "أصول متداولة", "balance_type": "مدين", "balance": 120000.0},
                "1103002": {"name": "ذمم العملاء - مؤسسة الرياض للمقاولات", "type": "أصول متداولة", "balance_type": "مدين", "balance": 230000.0},
                "1103003": {"name": "ذمم العملاء - العميل محمد بن علي", "type": "أصول متداولة", "balance_type": "مدين", "balance": 95000.0},
                "2101001": {"name": "ذمم الدائنين - مكاتب السداد الشريكة", "type": "التزامات متداولة", "balance_type": "دائن", "balance": 15000.0},
                "2102001": {"name": "مستحقات عمولات الموظفين", "type": "التزامات متداولة", "balance_type": "دائن", "balance": 680.0},
                "3101001": {"name": "رأس مال الشريك (أحمد خالد)", "type": "حقوق ملكية", "balance_type": "دائن", "balance": 500000.0},
                "3101002": {"name": "رأس مال الشريك (سلطان العتيبي)", "type": "حقوق ملكية", "balance_type": "دائن", "balance": 400000.0},
                "3102001": {"name": "أرباح موزعة ومسحوبات الشركاء", "type": "حقوق ملكية", "balance_type": "دائن", "balance": 0.0},
                "4101001": {"name": "إيرادات عمولات سداد الديون", "type": "إيرادات", "balance_type": "دائن", "balance": 140000.0},
                "5101001": {"name": "مصروفات عمولات تحصيل الموظفين", "type": "مصروفات", "balance_type": "مدين", "balance": 680.0},
                "5101002": {"name": "مصروفات إدارية وتشغيلية", "type": "مصروفات", "balance_type": "مدين", "balance": 8500.0},
            },
            "clients": [
                {"id": "C001", "name": "شركة الفهد للتجارة", "acc_code": "1103001", "phone": "0501234567", "total_debt": 250000.0, "paid": 130000.0, "remaining": 120000.0, "commission_rate": 10.0, "status": "نشط"},
                {"id": "C002", "name": "مؤسسة الرياض للمقاولات", "acc_code": "1103002", "phone": "0559876543", "total_debt": 400000.0, "paid": 170000.0, "remaining": 230000.0, "commission_rate": 8.0, "status": "تحت الجدولة"},
                {"id": "C003", "name": "العميل محمد بن علي", "acc_code": "1103003", "phone": "0543210987", "total_debt": 150000.0, "paid": 55000.0, "remaining": 95000.0, "commission_rate": 12.0, "status": "متعثر"},
            ],
            "employees": [
                {"id": "EMP01", "name": "أحمد منصور", "email": "ahmed@sadad.com", "password": "123", "role": "مسؤول تحصيل", "comm_type": "مبلغ مقطوع", "comm_val": 1.0, "total_earned_comm": 150.0},
                {"id": "EMP02", "name": "خالد العتيبي", "email": "khaled@sadad.com", "password": "123", "role": "مسؤول تحصيل", "comm_type": "نسبة مئوية", "comm_val": 5.0, "total_earned_comm": 320.0},
                {"id": "EMP03", "name": "سارة القحطاني", "email": "sara@sadad.com", "password": "123", "role": "محاسب تحصيل", "comm_type": "مبلغ + نسبة", "comm_val": 2.0, "comm_pct": 3.0, "total_earned_comm": 210.0}
            ],
            "partners": [
                {"name": "أحمد خالد", "acc_code": "3101001", "share_pct": 60.0, "withdrawn": 15000.0},
                {"name": "سلطان العتيبي", "acc_code": "3101002", "share_pct": 40.0, "withdrawn": 10000.0}
            ],
            "vouchers": [
                {"id": "REC-001", "date": "2024-01-10", "type": "سند قبض", "client": "شركة الفهد للتجارة", "amount": 5000.0, "payment_method": "الصندوق", "bank_acc": "1101001", "employee": "أحمد منصور", "emp_comm": 1.0, "net_to_partners": 4999.0, "notes": "قسط يناير المحصل نقداً", "posted": True},
                {"id": "REC-002", "date": "2024-01-12", "type": "سند قبض", "client": "مؤسسة الرياض للمقاولات", "amount": 10000.0, "payment_method": "البنك", "bank_acc": "1102001", "employee": "خالد العتيبي", "emp_comm": 500.0, "net_to_partners": 9500.0, "notes": "حوالة مصرف الراجحي", "posted": True},
                {"id": "REC-003", "date": "2024-01-14", "type": "سند قبض", "client": "العميل محمد بن علي", "amount": 3000.0, "payment_method": "الشبكة", "bank_acc": "1102002", "employee": "سارة القحطاني", "emp_comm": 92.0, "net_to_partners": 2908.0, "notes": "دفع عبر جهاز مدى", "posted": True},
            ],
            "journal": [
                {"entry_id": 1, "date": "2024-01-10", "voucher_id": "REC-001", "acc_code": "1101001", "acc_name": "صندوق النقدية الرئيسي", "debit": 5000.0, "credit": 0.0, "notes": "قبض دفعة - شركة الفهد (موظف: أحمد منصور)"},
                {"entry_id": 1, "date": "2024-01-10", "voucher_id": "REC-001", "acc_code": "1103001", "acc_name": "ذمم العملاء - شركة الفهد للتجارة", "debit": 0.0, "credit": 5000.0, "notes": "قبض دفعة - شركة الفهد"},
                {"entry_id": 1, "date": "2024-01-10", "voucher_id": "REC-001", "acc_code": "5101001", "acc_name": "مصروفات عمولات تحصيل الموظفين", "debit": 1.0, "credit": 0.0, "notes": "عمولة تحصيل موظف: أحمد منصور"},
                {"entry_id": 1, "date": "2024-01-10", "voucher_id": "REC-001", "acc_code": "2102001", "acc_name": "مستحقات عمولات الموظفين", "debit": 0.0, "credit": 1.0, "notes": "استحقاق عمولة الموظف أحمد منصور"},
                {"entry_id": 2, "date": "2024-01-12", "voucher_id": "REC-002", "acc_code": "1102001", "acc_name": "مصرف الراجحي - البنك", "debit": 10000.0, "credit": 0.0, "notes": "قسط - مؤسسة الرياض (موظف: خالد العتيبي)"},
                {"entry_id": 2, "date": "2024-01-12", "voucher_id": "REC-002", "acc_code": "1103002", "acc_name": "ذمم العملاء - مؤسسة الرياض للمقاولات", "debit": 0.0, "credit": 10000.0, "notes": "قسط - مؤسسة الرياض"},
                {"entry_id": 2, "date": "2024-01-12", "voucher_id": "REC-002", "acc_code": "5101001", "acc_name": "مصروفات عمولات تحصيل الموظفين", "debit": 500.0, "credit": 0.0, "notes": "عمولة تحصيل موظف: خالد العتيبي"},
                {"entry_id": 2, "date": "2024-01-12", "voucher_id": "REC-002", "acc_code": "2102001", "acc_name": "مستحقات عمولات الموظفين", "debit": 0.0, "credit": 500.0, "notes": "استحقاق عمولة الموظف خالد العتيبي"},
            ]
        }
    }

if st.session_state.current_tenant is None:
    st.markdown("""
    <div class="saas-header">
        <h1>منصة سداد السحابية المتكاملة 💼</h1>
        <p style="font-size: 18px;">نظام سداد الديون والمحاسبة متعدد المكاتب والشركات - الإصدار الاحترافي</p>
    </div>
    """, unsafe_allow_html=True)

    tab_login, tab_register, tab_pricing = st.tabs(["🔐 تسجيل دخول المكاتب والموظفين", "✨ تسجيل مكتب جديد (تجربة مجانية)", "💳 باقات الاشتراك"])

    with tab_login:
        col_l, _ = st.columns([1, 1])
        with col_l:
            st.subheader("تسجيل الدخول الآمن")
            version_choice = st.radio("النسخة المطلوبة:", ["النسخة الأصلية", "النسخة التجريبية (بيانات افتراضية)"], horizontal=True)
            user_type = st.selectbox("نوع الحساب:", ["إدارة / شريك", "موظف تحصيل"])
            login_email = st.text_input("اسم المستخدم أو البريد الإلكتروني", value="admin@sadad-riyadh.com" if user_type == "إدارة / شريك" else "ahmed@sadad.com")
            login_pass = st.text_input("كلمة المرور", type="password", value="123456" if user_type == "إدارة / شريك" else "123")

            if st.button("دخول المنصة 🔓"):
                if version_choice == "النسخة التجريبية (بيانات افتراضية)":
                    st.session_state.current_tenant = "comp_101"
                    st.session_state.user_role = user_type
                    st.session_state.logged_user_name = "مستخدم تجريبي"
                    st.success("تم الدخول للنسخة التجريبية!")
                    st.rerun()
                else:
                    found = False
                    for t_id, t_data in st.session_state.tenants.items():
                        if user_type == "إدارة / شريك":
                            if t_data["admin_email"] == login_email and t_data["password_hash"] == hashlib.sha256(login_pass.encode()).hexdigest():
                                st.session_state.current_tenant = t_id
                                st.session_state.user_role = "إدارة"
                                st.session_state.logged_user_name = t_data["name"]
                                st.success(f"تم الدخول بنجاح: {t_data['name']}")
                                st.rerun()
                                found = True
                                break
                        else:
                            for emp in t_data["employees"]:
                                if emp["email"] == login_email and emp["password"] == login_pass:
                                    st.session_state.current_tenant = t_id
                                    st.session_state.user_role = "موظف"
                                    st.session_state.logged_user_name = emp["name"]
                                    st.success(f"تم دخول الموظف: {emp['name']}")
                                    st.rerun()
                                    found = True
                                    break
                    if not found:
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
                        "password_hash": hashlib.sha256(new_pass.encode()).hexdigest(),
                        "plan": selected_plan,
                        "expiry_date": (datetime.now() + timedelta(days=14)).strftime("%Y-%m-%d"),
                        "currency": "ر.س",
                        "chart": {
                            "1101001": {"name": "صندوق النقدية الرئيسي", "type": "أصول متداولة", "balance_type": "مدين", "balance": 0.0},
                            "1102001": {"name": "مصرف الراجحي - البنك", "type": "أصول متداولة", "balance_type": "مدين", "balance": 0.0},
                            "1102002": {"name": "حساب الشبكة (مدى)", "type": "أصول متداولة", "balance_type": "مدين", "balance": 0.0},
                            "2102001": {"name": "مستحقات عمولات الموظفين", "type": "التزامات متداولة", "balance_type": "دائن", "balance": 0.0},
                            "5101001": {"name": "مصروفات عمولات تحصيل الموظفين", "type": "مصروفات", "balance_type": "مدين", "balance": 0.0},
                        },
                        "clients": [],
                        "employees": [],
                        "partners": [],
                        "vouchers": [],
                        "journal": []
                    }
                    st.session_state.current_tenant = t_id
                    st.session_state.user_role = "إدارة"
                    st.session_state.logged_user_name = new_comp_name
                    st.success(f"تم إنشاء حساب {new_comp_name} بنجاح!")
                    st.rerun()
                else:
                    st.error("يرجى ملء جميع الحقول.")

    with tab_pricing:
        st.subheader("باقات الاشتراك في منصة سداد")
        p_col1, p_col2, p_col3 = st.columns(3)
        with p_col1:
            st.markdown("""<div class="plan-card"><h3>الباقة الأساسية</h3><h2 style="color:#1e3a8a;">299 ر.س <span style="font-size:14px;">/ شهرياً</span></h2><hr><p>مستخدم واحد (مدير)</p><p>حتى 50 عميل مديونية</p><p>سندات قبض وصرف</p><p>شجرة الحسابات واليومية</p></div>""", unsafe_allow_html=True)
        with p_col2:
            st.markdown("""<div class="plan-card" style="border: 2px solid #1e3a8a;"><span style="background:#1e3a8a; color:white; padding:3px 10px; border-radius:15px; font-size:12px;">الأكثر طلباً ⭐</span><h3>الباقة المتقدمة</h3><h2 style="color:#1e3a8a;">699 ر.س <span style="font-size:14px;">/ شهرياً</span></h2><hr><p>مستخدمين وموظفين غير محدودين</p><p>عملاء مديونية غير محدودين</p><p><b>عمولات الموظفين المركبة</b></p><p><b>دراسة التمويل والالتزامات</b></p><p>توزيع أرباح الشركاء والتقارير</p></div>""", unsafe_allow_html=True)
        with p_col3:
            st.markdown("""<div class="plan-card"><h3>باقة المؤسسات</h3><h2 style="color:#1e3a8a;">1,499 ر.س <span style="font-size:14px;">/ شهرياً</span></h2><hr><p>كل ميزات الباقة المتقدمة</p><p>تخصيص الشعار والهوية بالكامل</p><p>ربط نطاق خاص (Domain)</p><p>دعم فني مخصص 24/7</p><p>نسخ احتياطي سحابي تلقائي</p></div>""", unsafe_allow_html=True)
    st.stop()

tenant_id = st.session_state.current_tenant
tenant_data = st.session_state.tenants[tenant_id]
cur = tenant_data["currency"]

def post_tenant_entry(voucher_id, date, debit_acc, credit_acc, amount, notes):
    entry_id = len(set([j['entry_id'] for j in tenant_data["journal"]])) + 1
    tenant_data["journal"].append({
        "entry_id": entry_id, "date": date, "voucher_id": voucher_id,
        "acc_code": debit_acc, "acc_name": tenant_data["chart"][debit_acc]["name"],
        "debit": float(amount), "credit": 0.0, "notes": notes
    })
    if tenant_data["chart"][debit_acc]["balance_type"] == "مدين":
        tenant_data["chart"][debit_acc]["balance"] += float(amount)
    else:
        tenant_data["chart"][debit_acc]["balance"] -= float(amount)

    tenant_data["journal"].append({
        "entry_id": entry_id, "date": date, "voucher_id": voucher_id,
        "acc_code": credit_acc, "acc_name": tenant_data["chart"][credit_acc]["name"],
        "debit": 0.0, "credit": float(amount), "notes": notes
    })
    if tenant_data["chart"][credit_acc]["balance_type"] == "دائن":
        tenant_data["chart"][credit_acc]["balance"] += float(amount)
    else:
        tenant_data["chart"][credit_acc]["balance"] -= float(amount)

with st.sidebar:
    st.image(tenant_data["logo"], width=65)
    st.markdown(f"<h3 style='color:#1e3a8a; margin:0;'>{tenant_data['name']}</h3>", unsafe_allow_html=True)
    st.markdown(f"👤 المستخدم: **{st.session_state.logged_user_name}** ({st.session_state.user_role})")
    st.markdown(f"💼 الباقة: **{tenant_data['plan']}**")

    if st.button("🚪 تسجيل الخروج"):
        st.session_state.current_tenant = None
        st.session_state.user_role = None
        st.rerun()

    st.markdown("---")
    if st.session_state.user_role == "إدارة":
        menu_options = [
            "📊 لوحة التحكم والمؤشرات",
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
            "⚙️ إعدادات حساب المنشأة"
        ]
    else:
        menu_options = [
            "📊 لوحة الموظف وعمولاتي",
            "📝 إصدار سند قبض",
            "👥 عملائي الموكلين",
            "💳 دراسة التمويل والالتزامات",
            "📂 كشف سنداتي"
        ]
    menu = st.radio("الخيارات المتاحة:", menu_options)

if menu == "📊 لوحة التحكم والمؤشرات":
    st.title("📊 لوحة التحكم والملخص المالي للمنشأة")
    total_debts = sum(c['total_debt'] for c in tenant_data["clients"])
    total_paid = sum(c['paid'] for c in tenant_data["clients"])
    remaining_debts = sum(c['remaining'] for c in tenant_data["clients"])
    cash_bal = tenant_data["chart"].get("1101001", {}).get("balance", 0.0)
    bank_bal = tenant_data["chart"].get("1102001", {}).get("balance", 0.0)
    net_bal = tenant_data["chart"].get("1102002", {}).get("balance", 0.0)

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
    col_chan2.success(f"🏦 مصرف الراجحي (البنك): {bank_bal:,.2f} {cur}")
    col_chan3.warning(f"📶 حساب الشبكة (مدى): {net_bal:,.2f} {cur}")

    st.markdown("---")
    st.subheader("📋 آخر سندات التحصيل والقبض")
    if tenant_data["vouchers"]:
        st.dataframe(pd.DataFrame(tenant_data["vouchers"]).rename(columns={
            "id": "رقم السند", "date": "التاريخ", "client": "العميل", "amount": "المبلغ",
            "payment_method": "طريقة السداد", "employee": "الموظف", "emp_comm": "عمولة الموظف", "net_to_partners": "صافي الشركاء"
        }), use_container_width=True)

elif menu == "📊 لوحة الموظف وعمولاتي":
    st.title(f"🧑‍💼 لوحة تحكم الموظف: {st.session_state.logged_user_name}")
    emp_obj = next((e for e in tenant_data["employees"] if e["name"] == st.session_state.logged_user_name), None)
    if emp_obj:
        col_e1, col_e2, col_e3 = st.columns(3)
        col_e1.metric("إجمالي العمولات المستحقة", f"{emp_obj['total_earned_comm']:,.2f} {cur}")
        col_e2.metric("طريقة الاحتساب", f"{emp_obj['comm_type']}")
        col_e3.metric("قيمة العمولة الأساسية", f"{emp_obj['comm_val']}")
        st.markdown("---")
        st.subheader("📋 سنداتي المحصلة")
        my_vouchers = [v for v in tenant_data["vouchers"] if v["employee"] == emp_obj["name"]]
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
                tenant_data["chart"][code] = {"name": name, "type": acc_type, "balance_type": nature, "balance": bal}
                st.success("تم الحفظ بنجاح.")
                st.rerun()

    acc_list = [{"الرمز": k, "اسم الحساب": v["name"], "التصنيف": v["type"], "الطبيعة": v["balance_type"], "الرصيد الحالي": f"{v['balance']:,.2f} {cur}"} for k, v in tenant_data["chart"].items()]
    st.dataframe(pd.DataFrame(acc_list), use_container_width=True)

elif menu in ["📝 سندات القبض والصرف", "📝 إصدار سند قبض"]:
    st.title("📝 سندات القبض والصرف والفوترة الإلكترونية")
    tab1, tab2, tab3 = st.tabs(["💵 سند قبض جديد", "💸 سند صرف جديد", "📋 طباعة السندات والتحقق"])

    with tab1:
        st.subheader("إصدار سند قبض وإثبات العمولة")
        with st.form("سند_قبض"):
            c_sel = st.selectbox("العميل", [c["name"] for c in tenant_data["clients"]])
            amount_val = st.number_input("المبلغ المقبوض", min_value=1.0, value=1000.0)
            pay_m = st.selectbox("طريقة السداد", ["الصندوق", "البنك", "الشبكة"])
            if st.session_state.user_role == "إدارة":
                emp_sel = st.selectbox("الموظف المسؤول", [e["name"] for e in tenant_data["employees"]])
            else:
                emp_sel = st.session_state.logged_user_name
                st.info(f"الموظف الحالي: {emp_sel}")
            notes_val = st.text_input("البيان", "قسط سداد مديونية")
            date_val = st.date_input("التاريخ", datetime.now())

            if st.form_submit_button("حفظ وترحيل سند القبض"):
                c_obj = next(c for c in tenant_data["clients"] if c["name"] == c_sel)
                emp_obj = next((e for e in tenant_data["employees"] if e["name"] == emp_sel), None)
                comm_amt = 0.0
                if emp_obj:
                    if emp_obj["comm_type"] == "مبلغ مقطوع":
                        comm_amt = emp_obj["comm_val"]
                    elif emp_obj["comm_type"] == "نسبة مئوية":
                        comm_amt = amount_val * (emp_obj["comm_val"] / 100.0)
                    elif emp_obj["comm_type"] == "مبلغ + نسبة":
                        comm_amt = emp_obj["comm_val"] + (amount_val * (emp_obj["comm_pct"] / 100.0))
                    emp_obj["total_earned_comm"] += comm_amt

                bank_code = "1101001" if pay_m == "الصندوق" else ("1102001" if pay_m == "البنك" else "1102002")
                v_id = f"REC-{len(tenant_data['vouchers'])+1:03d}"

                tenant_data["vouchers"].append({
                    "id": v_id, "date": str(date_val), "type": "سند قبض",
                    "client": c_sel, "amount": amount_val, "payment_method": pay_m,
                    "bank_acc": bank_code, "employee": emp_sel, "emp_comm": comm_amt,
                    "net_to_partners": amount_val - comm_amt, "notes": notes_val, "posted": True
                })
                c_obj["paid"] += amount_val
                c_obj["remaining"] = max(0.0, c_obj["total_debt"] - c_obj["paid"])

                post_tenant_entry(v_id, str(date_val), bank_code, c_obj["acc_code"], amount_val, f"سند قبض {v_id}: {notes_val}")
                if comm_amt > 0:
                    post_tenant_entry(v_id, str(date_val), "5101001", "2102001", comm_amt, f"إثبات عمولة الموظف {emp_sel}")

                st.success(f"تم حفظ السند {v_id} بنجاح وترحيل القيود وتخصيص عمولة {comm_amt:,.2f} {cur} للموظف!")
                st.rerun()

    with tab2:
        st.subheader("إصدار سند صرف")
        with st.form("سند_صرف"):
            payee = st.text_input("المستفيد")
            amt_s = st.number_input("المبلغ", min_value=1.0, value=500.0)
            from_acc = st.selectbox("الصرف من:", ["1101001 - صندوق النقدية الرئيسي", "1102001 - مصرف الراجحي - البنك", "1102002 - حساب الشبكة (مدى)"])
            to_acc = st.selectbox("الحساب المدين (نوع المصروف):", [f"{k} - {v['name']}" for k, v in tenant_data["chart"].items() if k.startswith(('5', '2', '3'))])
            notes_s = st.text_input("البيان ")
            date_s = st.date_input("التاريخ ", datetime.now())

            if st.form_submit_button("حفظ وترحيل سند الصرف"):
                from_code = from_acc.split(" - ")[0]
                to_code = to_acc.split(" - ")[0]
                v_id = f"PAY-{len(tenant_data['vouchers'])+1:03d}"

                tenant_data["vouchers"].append({
                    "id": v_id, "date": str(date_s), "type": "سند صرف",
                    "client": payee, "amount": amt_s, "payment_method": from_acc.split(" - ")[1],
                    "bank_acc": from_code, "employee": "الإدارة", "emp_comm": 0.0,
                    "net_to_partners": 0.0, "notes": notes_s, "posted": True
                })
                post_tenant_entry(v_id, str(date_s), to_code, from_code, amt_s, f"سند صرف {v_id}: {notes_s}")
                st.success(f"تم حفظ السند {v_id} وترحيله بنجاح!")
                st.rerun()

    with tab3:
        st.subheader("🖨️ استعراض وطباعة السندات وإرسال الإشعارات")
        if tenant_data["vouchers"]:
            v_sel_id = st.selectbox("اختر السند للاستعراض والطباعة / الإشعار:", [v["id"] for v in tenant_data["vouchers"]])
            v_data = next(v for v in tenant_data["vouchers"] if v["id"] == v_sel_id)
            st.markdown(f"""
            <div class="receipt-box">
                <table style="width:100%; border-collapse: collapse;">
                    <tr>
                        <td style="text-align:right; font-weight:bold; font-size:18px;">{tenant_data['name']}</td>
                        <td style="text-align:left;"><img src="{tenant_data['logo']}" width="50"></td>
                    </tr>
                </table>
                <hr style="border: 1px dashed #1e3a8a;">
                <h3 style="text-align:center; color:#1e3a8a;">{v_data['type'].upper()} (رقم: {v_data['id']})</h3>
                <p><b>التاريخ:</b> {v_data['date']}</p>
                <p><b>العميل / المستلم:</b> {v_data['client']}</p>
                <p><b>المبلغ:</b> {v_data['amount']:,.2f} {cur}</p>
                <p><b>طريقة الدفع:</b> {v_data['payment_method']}</p>
                <p><b>الموظف المسؤول:</b> {v_data['employee']}</p>
                <p><b>البيان:</b> {v_data['notes']}</p>
                <hr style="border: 1px dashed #1e3a8a;">
                <p style="text-align:center; font-size:12px; color:gray;">فاتورة ضريبية مبسطة - تم الترحيل سحابياً لنظام سداد</p>
            </div>
            """, unsafe_allow_html=True)

            col_b1, col_b2 = st.columns(2)
            with col_b1:
                st.button("🖨️ طباعة السند (PDF)")
            with col_b2:
                client_phone = next((c["phone"] for c in tenant_data["clients"] if c["name"] == v_data["client"]), "0500000000")
                if st.button("💬 إرسال إشعار سداد عبر WhatsApp"):
                    st.success(f"تم إرسال إشعار السداد بنجاح إلى الرقم {client_phone}!")

elif menu in ["📖 دفتر اليومية العامة", "📂 كشف سنداتي"]:
    st.title("📖 دفتر اليومية العامة")
    if tenant_data["journal"]:
        df_j = pd.DataFrame(tenant_data["journal"])
        st.dataframe(df_j.rename(columns={
            "entry_id": "رقم القيد", "date": "التاريخ", "voucher_id": "المستند",
            "acc_code": "الحساب", "acc_name": "اسم الحساب", "debit": "مدين", "credit": "دائن", "notes": "البيان"
        }), use_container_width=True)
    else:
        st.info("لا توجد قيود حالياً.")

elif menu == "⚖️ ميزان المراجعة":
    st.title("⚖️ ميزان المراجعة بالأرصدة")
    tb = []
    for k, v in tenant_data["chart"].items():
        deb = sum(j["debit"] for j in tenant_data["journal"] if j["acc_code"] == k)
        cre = sum(j["credit"] for j in tenant_data["journal"] if j["acc_code"] == k)
        tb.append({"كود الحساب": k, "اسم الحساب": v["name"], "مجموع مدين": deb, "مجموع دائن": cre, "الرصيد": f"{v['balance']:,.2f}"})
    st.dataframe(pd.DataFrame(tb), use_container_width=True)

elif menu in ["👥 إدارة العملاء والديون", "👥 عملائي الموكلين"]:
    st.title("👥 إدارة العملاء ومتابعة تحصيل الديون")
    with st.expander("➕ تسجيل عميل مديونية جديد"):
        with st.form("عميل"):
            c_name = st.text_input("اسم العميل")
            c_phone = st.text_input("رقم الجوال", value="0500000000")
            c_debt = st.number_input("إجمالي الدين", min_value=0.0)
            c_comm = st.number_input("نسبة عمولة التحصيل للشركة (%)", min_value=0.0, value=10.0)
            if st.form_submit_button("حفظ"):
                code = f"110300{len(tenant_data['clients'])+1:02d}"
                tenant_data["chart"][code] = {"name": f"ذمم - {c_name}", "type": "أصول متداولة", "balance_type": "مدين", "balance": c_debt}
                tenant_data["clients"].append({
                    "id": f"C{len(tenant_data['clients'])+1:03d}", "name": c_name, "acc_code": code,
                    "phone": c_phone, "total_debt": c_debt, "paid": 0.0, "remaining": c_debt, "commission_rate": c_comm, "status": "نشط"
                })
                st.success("تم الحفظ بنجاح.")
                st.rerun()

    st.dataframe(pd.DataFrame(tenant_data["clients"]), use_container_width=True)

elif menu == "💳 دراسة التمويل والالتزامات":
    st.title("💳 دراسة التمويل وإعادة الجدولة من واقع الراتب والالتزامات")
    col_f1, col_f2 = st.columns(2)
    with col_f1:
        st.subheader("بيانات العميل المالية")
        basic = st.number_input("الراتب الأساسي (ر.س)", min_value=1000.0, value=10000.0)
        allowance = st.number_input("البدلات (ر.س)", min_value=0.0, value=2500.0)
        tot_inc = basic + allowance
        st.info(f"إجمالي الراتب: {tot_inc:,.2f} ر.س")
        bank_loan = st.number_input("قسط التمويل البنكي الحالي", min_value=0.0, value=2500.0)
        car_loan = st.number_input("قسط السيارة", min_value=0.0, value=1200.0)
        tot_commit = bank_loan + car_loan
        st.markdown(f"**إجمالي الالتزامات الحالية:** `{tot_commit:,.2f} ر.س`")

    with col_f2:
        st.subheader("تحليل الأهلية والاستقطاع DSR")
        dsr = (tot_commit / tot_inc * 100) if tot_inc > 0 else 0
        max_allowed = 45.0
        if dsr > max_allowed:
            st.markdown(f"""<div class="eligibility-box" style="background-color:#fecaca; color:#991b1b;">❌ تجاوز نسبة الاستقطاع النظامية! نسبة عبء الدين الحالي: {dsr:.1f}% (الحد الأقصى: {max_allowed}%)</div>""", unsafe_allow_html=True)
        else:
            avail = max(0.0, (tot_inc * (max_allowed / 100)) - tot_commit)
            st.markdown(f"""<div class="eligibility-box" style="background-color:#d1fae5; color:#065f46;">✅ العميل مؤهل! نسبة عبء الدين: {dsr:.1f}%. القسط الإضافي المتاح: {avail:,.2f} ر.س</div>""", unsafe_allow_html=True)

elif menu == "🧑‍💼 إدارة الموظفين والعمولات":
    st.title("🧑‍💼 إدارة الموظفين والعمولات")
    with st.expander("➕ إضافة موظف جديد"):
        with st.form("موظف"):
            e_name = st.text_input("اسم الموظف")
            e_email = st.text_input("البريد الإلكتروني للدخول")
            e_pass = st.text_input("كلمة المرور")
            e_role = st.selectbox("الوظيفة", ["مسؤول تحصيل", "محصل ميداني"])
            c_type = st.selectbox("نوع العمولة", ["مبلغ مقطوع", "نسبة مئوية", "مبلغ + نسبة"])
            c_val = st.number_input("القيمة / النسبة", min_value=0.0, value=5.0)
            if st.form_submit_button("حفظ الموظف"):
                tenant_data["employees"].append({
                    "id": f"EMP{len(tenant_data['employees'])+1:02d}", "name": e_name, "email": e_email, "password": e_pass,
                    "role": e_role, "comm_type": c_type, "comm_val": c_val, "total_earned_comm": 0.0
                })
                st.success("تمت إضافة الموظف بنجاح.")
                st.rerun()

    st.dataframe(pd.DataFrame(tenant_data["employees"]), use_container_width=True)

elif menu == "🏦 الخزينة والبنك والشبكة":
    st.title("🏦 تتبع الصندوق والبنك والشبكة")
    c_col1, c_col2, c_col3 = st.columns(3)
    c_col1.metric("💵 الصندوق (كاش)", f"{tenant_data['chart'].get('1101001', {}).get('balance', 0.0):,.2f} {cur}")
    c_col2.metric("🏦 مصرف الراجحي - البنك", f"{tenant_data['chart'].get('1102001', {}).get('balance', 0.0):,.2f} {cur}")
    c_col3.metric("📶 حساب الشبكة (مدى)", f"{tenant_data['chart'].get('1102002', {}).get('balance', 0.0):,.2f} {cur}")

elif menu == "💰 توزيع أرباح الشركاء":
    st.title("💰 توزيع أرباح الشركاء")
    total_col = sum(v["amount"] for v in tenant_data["vouchers"])
    total_com = sum(v["emp_comm"] for v in tenant_data["vouchers"])
    net_profit = total_col - total_com
    st.info(f"صافي الأرباح للتوزيع: {net_profit:,.2f} {cur}")

    partner_rows = []
    for p in tenant_data["partners"]:
        share = net_profit * (p["share_pct"] / 100.0)
        partner_rows.append({
            "الشريك": p["name"],
            "نسبة الشراكة": f"{p['share_pct']}%",
            "الحصة من الأرباح": f"{share:,.2f} {cur}",
            "المسحوبات السابقة": f"{p['withdrawn']:,.2f} {cur}",
            "المتبقي المستحق": f"{max(0.0, share - p['withdrawn']):,.2f} {cur}"
        })
    st.table(pd.DataFrame(partner_rows))

elif menu == "📈 التقارير المالية الختامية":
    st.title("📈 التقارير المالية الختامية للمنشأة")
    rep_tab1, rep_tab2, rep_tab3 = st.tabs(["📊 قائمة الدخل (الأرباح والخسائر)", "⚖️ الميزانية العمومية", "💸 كشف التدفقات النقدية"])

    with rep_tab1:
        st.subheader("قائمة الدخل للفترة")
        revenues = sum(v["amount"] for v in tenant_data["vouchers"] if v["type"] == "سند قبض")
        emp_expenses = sum(v["emp_comm"] for v in tenant_data["vouchers"] if v["type"] == "سند قبض")
        other_exp = tenant_data["chart"].get("5101002", {}).get("balance", 0.0)
        total_exp = emp_expenses + other_exp
        net_inc = revenues - total_exp

        st.markdown(f"""
        <div style="background-color:#f1f5f9; padding:20px; border-radius:10px;">
            <h4>إجمالي إيرادات تحصيل الديون: <b>{revenues:,.2f} {cur}</b></h4>
            <p>(-) مصروفات عمولات الموظفين: {emp_expenses:,.2f} {cur}</p>
            <p>(-) مصروفات إدارية وتشغيلية: {other_exp:,.2f} {cur}</p>
            <hr>
            <h3 style="color:#10b981;">صافي الربح التشغيلي: {net_inc:,.2f} {cur}</h3>
        </div>
        """, unsafe_allow_html=True)

    with rep_tab2:
        st.subheader("الميزانية العمومية (المركز المالي)")
        assets_total = sum(v["balance"] for k, v in tenant_data["chart"].items() if v["type"] == "أصول متداولة")
        liabilities_total = sum(v["balance"] for k, v in tenant_data["chart"].items() if v["type"] == "التزامات متداولة")
        equity_total = sum(v["balance"] for k, v in tenant_data["chart"].items() if v["type"] == "حقوق ملكية")

        col_b1, col_b2 = st.columns(2)
        with col_b1:
            st.info(f"إجمالي الأصول المتداولة: {assets_total:,.2f} {cur}")
        with col_b2:
            st.success(f"إجمالي الالتزامات وحقوق الملكية: {liabilities_total + equity_total:,.2f} {cur}")

    with rep_tab3:
        st.subheader("كشف التدفقات النقدية")
        st.write("حركة التدفقات النقدية الداخلة والخارجة من الصندوق والبنك والشبكة:")
        st.dataframe(pd.DataFrame(tenant_data["vouchers"])[["date", "type", "client", "amount", "payment_method"]], use_container_width=True)

elif menu == "⚙️ إعدادات حساب المنشأة":
    st.title("⚙️ إعدادات حساب المنشأة")
    with st.form("إعدادات"):
        tenant_data["name"] = st.text_input("اسم المؤسسة", value=tenant_data["name"])
        tenant_data["logo"] = st.text_input("رابط الشعار", value=tenant_data["logo"])
        tenant_data["currency"] = st.text_input("العملة", value=tenant_data["currency"])
        if st.form_submit_button("حفظ الإعدادات"):
            st.success("تم الحفظ بنجاح.")
            st.rerun()
