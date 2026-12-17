import streamlit as st
import pandas as pd
from datetime import date
import hashlib

# ==========================================
# إعدادات الصفحة والتصميم (هوية سداد + طابع محاسبي)
# ==========================================
st.set_page_config(
    page_title="مكتب ضمان السداد - نظام إدارة الديون والمحاسبة",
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
            background-color: #f4f6f9;
        }
        .saas-header {
            background: linear-gradient(135deg, #0f172a 0%, #1e3a8a 60%, #1d4ed8 100%);
            color: white;
            padding: 26px 30px;
            border-radius: 14px;
            margin-bottom: 22px;
            text-align: center !important;
            box-shadow: 0 6px 18px rgba(15, 23, 42, 0.18);
            border-bottom: 4px solid #38bdf8;
        }
        .saas-header h1, .saas-header h2, .saas-header p {
            text-align: center !important;
            color: white !important;
        }
        .metric-card {
            background: linear-gradient(180deg, #ffffff 0%, #f8fafc 100%);
            border-radius: 12px;
            padding: 16px 18px;
            border: 1px solid #dbe4f0;
            border-right: 4px solid #1e3a8a;
            box-shadow: 0 2px 8px rgba(15, 23, 42, 0.05);
            text-align: center !important;
            margin-bottom: 14px;
        }
        .metric-card h3 {
            color: #475569;
            font-size: 13px;
            font-weight: 600;
            margin-bottom: 6px;
            text-align: center !important;
        }
        .metric-card h2 {
            color: #0f172a;
            font-size: 22px;
            font-weight: 700;
            margin: 0;
            text-align: center !important;
        }
        .pricing-card {
            background-color: #ffffff;
            border: 1px solid #cbd5e1;
            border-radius: 14px;
            padding: 24px;
            text-align: center !important;
            box-shadow: 0 4px 12px rgba(0,0,0,0.04);
            height: 100%;
        }
        .pricing-card-featured {
            background-color: #ffffff;
            border: 2px solid #1e3a8a;
            border-radius: 14px;
            padding: 24px;
            text-align: center !important;
            box-shadow: 0 8px 22px rgba(30, 58, 138, 0.14);
            height: 100%;
        }
        .badge {
            background-color: #1e3a8a;
            color: white;
            padding: 4px 14px;
            border-radius: 20px;
            font-size: 12px;
            display: inline-block;
            margin-bottom: 10px;
        }
        .price {
            color: #1e3a8a;
            font-size: 30px;
            font-weight: 700;
            text-align: center !important;
        }
        .stDataFrame, [data-testid="stDataEditor"] {
            direction: RTL !important;
            background-color: #ffffff;
            border-radius: 10px;
        }
    </style>
""", unsafe_allow_html=True)

# ==========================================
# دوال مساعدة وتهيئة البيانات الفارغة للمكتب
# ==========================================
def hash_password(password: str) -> str:
    return hashlib.sha256(password.encode()).hexdigest()

def empty_clients_df() -> pd.DataFrame:
    return pd.DataFrame(columns=[
        "رقم العميل", "اسم العميل", "رقم الجوال", "جهة العمل",
        "البنك الحالي", "الراتب الصافي", "الالتزامات الشهرية",
        "مبلغ المديونية للسداد", "الحالة"
    ])

def empty_vouchers_df() -> pd.DataFrame:
    return pd.DataFrame(columns=[
        "رقم السند", "التاريخ", "النوع", "الحساب المدين",
        "الحساب الدائن", "المبلغ", "العميل", "الشريك", "البيان"
    ])

def empty_partners_df() -> pd.DataFrame:
    return pd.DataFrame(columns=[
        "اسم الشريك", "نسبة الشراكة %", "رأس المال المدفوع"
    ])

def empty_commissions_df() -> pd.DataFrame:
    return pd.DataFrame(columns=[
        "رقم العملية", "التاريخ", "اسم العميل", "نوع المستفيد",
        "اسم المستفيد", "إجمالي عمولة العملية", "عمولة المستفيد",
        "المتبقي للشركاء", "حالة العمولة", "ملاحظات"
    ])

def init_daman_office():
    if "offices" not in st.session_state:
        st.session_state.offices = {
            "daman@sadad.sa": {
                "office_name": "مكتب ضمان السداد لتحصيل وسداد الديون",
                "password": hash_password("123456"),
                "plan": "الباقة المتقدمة",
                "owner": "المدير العام"
            }
        }

    # شجرة الحسابات المحاسبية (قابلة للإضافة والتعديل والحذف والأرصدة الافتتاحية)
    if "coa" not in st.session_state:
        st.session_state.coa = pd.DataFrame([
            {"رقم الحساب": "1101", "اسم الحساب": "الصندوق الرئيسي", "التصنيف": "الأصول", "الرصيد الافتتاحي": 0.0},
            {"رقم الحساب": "1102", "اسم الحساب": "البنك - الحساب الجاري", "التصنيف": "الأصول", "الرصيد الافتتاحي": 0.0},
            {"رقم الحساب": "1201", "اسم الحساب": "العملاء (ذمم مدينة / سداد)", "التصنيف": "الأصول", "الرصيد الافتتاحي": 0.0},
            {"رقم الحساب": "2101", "اسم الحساب": "الموردون والجهات التمويلية", "التصنيف": "الخصوم", "الرصيد الافتتاحي": 0.0},
            {"رقم الحساب": "2102", "اسم الحساب": "مستحقات العمولات والشركاء", "التصنيف": "الخصوم", "الرصيد الافتتاحي": 0.0},
            {"رقم الحساب": "3101", "اسم الحساب": "رأس المال", "التصنيف": "حقوق الملكية", "الرصيد الافتتاحي": 0.0},
            {"رقم الحساب": "4101", "اسم الحساب": "إيرادات عمولات السداد والتمويل", "التصنيف": "الإيرادات", "الرصيد الافتتاحي": 0.0},
            {"رقم الحساب": "4102", "اسم الحساب": "إيرادات أتعاب الفحص والاستشارات", "التصنيف": "الإيرادات", "الرصيد الافتتاحي": 0.0},
            {"رقم الحساب": "5101", "اسم الحساب": "مصروفات إيجار ومرافق", "التصنيف": "المصروفات", "الرصيد الافتتاحي": 0.0},
            {"رقم الحساب": "5102", "اسم الحساب": "عمولات الموظفين وغير الموظفين", "التصنيف": "المصروفات", "الرصيد الافتتاحي": 0.0},
            {"رقم الحساب": "5103", "اسم الحساب": "مصروفات إدارية وتشغيلية", "التصنيف": "المصروفات", "الرصيد الافتتاحي": 0.0},
        ])

    # الجداول تبدأ فارغة وجاهزة للإدخال الفعلي لمكتب ضمان السداد
    if "clients" not in st.session_state:
        st.session_state.clients = empty_clients_df()
    if "vouchers" not in st.session_state:
        st.session_state.vouchers = empty_vouchers_df()
    if "partners" not in st.session_state:
        st.session_state.partners = empty_partners_df()
    if "commissions" not in st.session_state:
        st.session_state.commissions = empty_commissions_df()

    if "logged_in" not in st.session_state:
        st.session_state.logged_in = False
    if "current_office" not in st.session_state:
        st.session_state.current_office = None

init_daman_office()

# ==========================================
# دوال المحاسبة والأستاذ العام
# ==========================================
def extract_acc_code(acc_str: str) -> str:
    return str(acc_str).split(" - ")[0].strip()

def compute_journal_entries() -> pd.DataFrame:
    rows = []
    if st.session_state.vouchers.empty:
        return pd.DataFrame(columns=["رقم السند", "التاريخ", "النوع", "رقم الحساب", "اسم الحساب", "مدين", "دائن", "البيان"])
    for _, v in st.session_state.vouchers.iterrows():
        amt = float(v["المبلغ"] or 0.0)
        rows.append({
            "رقم السند": v["رقم السند"],
            "التاريخ": v["التاريخ"],
            "النوع": v["النوع"],
            "رقم الحساب": extract_acc_code(v["الحساب المدين"]),
            "اسم الحساب": v["الحساب المدين"],
            "مدين": amt,
            "دائن": 0.0,
            "البيان": v["البيان"]
        })
        rows.append({
            "رقم السند": v["رقم السند"],
            "التاريخ": v["التاريخ"],
            "النوع": v["النوع"],
            "رقم الحساب": extract_acc_code(v["الحساب الدائن"]),
            "اسم الحساب": v["الحساب الدائن"],
            "مدين": 0.0,
            "دائن": amt,
            "البيان": v["البيان"]
        })
    return pd.DataFrame(rows)

def compute_trial_balance() -> pd.DataFrame:
    je = compute_journal_entries()
    tb_rows = []
    if st.session_state.coa.empty:
        return pd.DataFrame(columns=[
            "رقم الحساب", "اسم الحساب", "التصنيف", "الرصيد الافتتاحي",
            "حركة مدين", "حركة دائن", "رصيد ختامي مدين", "رصيد ختامي دائن"
        ])
    for _, acc in st.session_state.coa.iterrows():
        code = str(acc["رقم الحساب"]).strip()
        name = acc["اسم الحساب"]
        cat = acc["التصنيف"]
        opening = float(acc["الرصيد الافتتاحي"] or 0.0)

        mov_dr = je.loc[je["رقم الحساب"] == code, "مدين"].sum() if not je.empty else 0.0
        mov_cr = je.loc[je["رقم الحساب"] == code, "دائن"].sum() if not je.empty else 0.0

        if cat in ["الأصول", "المصروفات"]:
            closing = opening + mov_dr - mov_cr
            bal_dr = closing if closing >= 0 else 0.0
            bal_cr = abs(closing) if closing < 0 else 0.0
        else:
            closing = opening + mov_cr - mov_dr
            bal_cr = closing if closing >= 0 else 0.0
            bal_dr = abs(closing) if closing < 0 else 0.0

        tb_rows.append({
            "رقم الحساب": code,
            "اسم الحساب": name,
            "التصنيف": cat,
            "الرصيد الافتتاحي": opening,
            "حركة مدين": mov_dr,
            "حركة دائن": mov_cr,
            "رصيد ختامي مدين": bal_dr,
            "رصيد ختامي دائن": bal_cr
        })
    return pd.DataFrame(tb_rows)

# ==========================================
# واجهة الدخول والباقات
# ==========================================
if not st.session_state.logged_in:
    st.markdown("""
        <div class="saas-header">
            <h1>💼 منصة سداد السحابية المتكاملة</h1>
            <p>نظام سداد الديون والمحاسبة متعدد المكاتب والشركات - الإصدار الاحترافي</p>
        </div>
    """, unsafe_allow_html=True)

    tab_login, tab_register, tab_plans = st.tabs([
        "🔑 تسجيل دخول المكاتب والموظفين",
        "✨ تسجيل مكتب جديد (تجربة مجانية)",
        "💳 باقات الاشتراك"
    ])

    with tab_login:
        col1, col2, col3 = st.columns([1, 2, 1])
        with col2:
            st.subheader("🏛️ دخول مكتب ضمان السداد")
            st.info("🚀 **حساب جاهز:**\n\nالبريد: `daman@sadad.sa` | كلمة المرور: `123456`")
            email = st.text_input("البريد الإلكتروني للمكتب", value="daman@sadad.sa")
            password = st.text_input("كلمة المرور", type="password", value="123456")
            if st.button("🔓 دخول للنظام", type="primary", use_container_width=True):
                office = st.session_state.offices.get(email)
                if office and office["password"] == hash_password(password):
                    st.session_state.logged_in = True
                    st.session_state.current_office = office
                    st.rerun()
                else:
                    st.error("بيانات الدخول غير صحيحة!")

    with tab_register:
        col1, col2, col3 = st.columns([1, 2, 1])
        with col2:
            st.subheader("✨ إنشاء حساب مكتب جديد")
            new_office_name = st.text_input("اسم المكتب / الشركة")
            new_email = st.text_input("البريد الإلكتروني")
            new_pass = st.text_input("كلمة المرور", type="password", key="reg_pass")
            new_plan = st.selectbox("اختر الباقة", ["الباقة الأساسية", "الباقة المتقدمة", "باقة المؤسسات"])
            if st.button("إنشاء المكتب وتفعيل التجربة المجانية", type="primary", use_container_width=True):
                if new_office_name and new_email and new_pass:
                    st.session_state.offices[new_email] = {
                        "office_name": new_office_name,
                        "password": hash_password(new_pass),
                        "plan": new_plan,
                        "owner": "المدير العام"
                    }
                    st.success("تم تسجيل المكتب بنجاح! يمكنك الآن الدخول من تبويب تسجيل الدخول.")
                else:
                    st.warning("يرجى إكمال جميع الحقول.")

    with tab_plans:
        st.subheader("💳 باقات الاشتراك في منصة سداد")
        p1, p2, p3 = st.columns(3)
        with p1:
            st.markdown("""
                <div class="pricing-card">
                    <h3>الباقة الأساسية</h3>
                    <div class="price">299 ر.س <span style="font-size:14px; color:#64748b;">/ شهرياً</span></div>
                    <hr>
                    <p>مستخدم واحد (مدير)</p>
                    <p>حتى 50 عميل مديونية</p>
                    <p>سندات قبض وصرف</p>
                    <p>شجرة الحسابات واليومية</p>
                </div>
            """, unsafe_allow_html=True)
        with p2:
            st.markdown("""
                <div class="pricing-card-featured">
                    <div class="badge">⭐ الأكثر طلباً</div>
                    <h3>الباقة المتقدمة</h3>
                    <div class="price">699 ر.س <span style="font-size:14px; color:#64748b;">/ شهرياً</span></div>
                    <hr>
                    <p>مستخدمين وموظفين غير محدودين</p>
                    <p>عملاء مديونية غير محدودين</p>
                    <p>عمولات الموظفين وغير الموظفين</p>
                    <p>دراسة التمويل والالتزامات</p>
                    <p>توزيع أرباح الشركاء والتقارير</p>
                </div>
            """, unsafe_allow_html=True)
        with p3:
            st.markdown("""
                <div class="pricing-card">
                    <h3>باقة المؤسسات</h3>
                    <div class="price">1,499 ر.س <span style="font-size:14px; color:#64748b;">/ شهرياً</span></div>
                    <hr>
                    <p>كل ميزات الباقة المتقدمة</p>
                    <p>تخصيص الشعار والهوية بالكامل</p>
                    <p>ربط نطاق خاص (Domain)</p>
                    <p>دعم فني مخصص 24/7</p>
                    <p>نسخ احتياطي سحابي تلقائي</p>
                </div>
            """, unsafe_allow_html=True)

# ==========================================
# النظام الداخلي (مكتب ضمان السداد - بأسلوب سماك)
# ==========================================
else:
    office_name = st.session_state.current_office["office_name"]

    st.sidebar.markdown(f"### 🏛️ {office_name}")
    st.sidebar.caption(f"الباقة: {st.session_state.current_office['plan']}")
    st.sidebar.divider()

    menu = st.sidebar.radio("📋 دليل الحسابات والعمليات", [
        "📊 لوحة التحكم",
        "🧮 الفحص الائتماني والأهلية",
        "👤 العملاء وكشف الحساب",
        "💵 العمولات (موظفين / غير موظفين)",
        "🧾 سندات القبض والصرف",
        "🗂️ شجرة الحسابات والأرصدة",
        "📒 اليومية وميزان المراجعة",
        "📈 القوائم المالية",
        "🤝 الشركاء وتوزيع الأرباح",
    ])

    st.sidebar.divider()
    if st.sidebar.button("🚪 تسجيل الخروج", use_container_width=True):
        st.session_state.logged_in = False
        st.rerun()

    tb = compute_trial_balance()
    revenues = tb.loc[tb["التصنيف"] == "الإيرادات", "رصيد ختامي دائن"].sum() - tb.loc[tb["التصنيف"] == "الإيرادات", "رصيد ختامي مدين"].sum()
    expenses = tb.loc[tb["التصنيف"] == "المصروفات", "رصيد ختامي مدين"].sum() - tb.loc[tb["التصنيف"] == "المصروفات", "رصيد ختامي دائن"].sum()
    net_profit = revenues - expenses

    # ------------------------------------------
    # 1. لوحة التحكم
    # ------------------------------------------
    if menu == "📊 لوحة التحكم":
        st.markdown(f"""
            <div class="saas-header" style="padding:20px;">
                <h2 style="margin:0;">🏛️ {office_name}</h2>
                <p style="margin:6px 0 0 0;">نظام محاسبة وإدارة مديونيات وتمويل - بيئة عمل جاهزة للإدخال الفعلي</p>
            </div>
        """, unsafe_allow_html=True)

        c1, c2, c3, c4 = st.columns(4)
        total_debts = st.session_state.clients["مبلغ المديونية للسداد"].sum() if not st.session_state.clients.empty else 0.0
        with c1:
            st.markdown(f'<div class="metric-card"><h3>📈 إجمالي الإيرادات</h3><h2>{revenues:,.2f} ر.س</h2></div>', unsafe_allow_html=True)
        with c2:
            st.markdown(f'<div class="metric-card"><h3>📉 إجمالي المصروفات</h3><h2>{expenses:,.2f} ر.س</h2></div>', unsafe_allow_html=True)
        with c3:
            st.markdown(f'<div class="metric-card"><h3>💰 صافي الربح / الخسارة</h3><h2>{net_profit:,.2f} ر.س</h2></div>', unsafe_allow_html=True)
        with c4:
            st.markdown(f'<div class="metric-card"><h3>📌 إجمالي المديونيات</h3><h2>{total_debts:,.2f} ر.س</h2></div>', unsafe_allow_html=True)

        st.subheader("🧾 آخر السندات المرحّلة")
        if st.session_state.vouchers.empty:
            st.info("لا توجد سندات مسجلة حتى الآن. يمكنك البدء من **سندات القبض والصرف** أو **العملاء**.")
        else:
            st.dataframe(st.session_state.vouchers.tail(10), use_container_width=True, hide_index=True)

    # ------------------------------------------
    # 2. الفحص الائتماني والأهلية
    # ------------------------------------------
    elif menu == "🧮 الفحص الائتماني والأهلية":
        st.header("🧮 الفحص الائتماني وحاسبة الأهلية التمويلية")
        st.caption("حساب الأهلية والالتزامات وفق ضوابط البنك المركزي (ساما) ومقارنة البنوك وشركات التمويل.")

        col1, col2 = st.columns(2)
        with col1:
            client_name_calc = st.text_input("اسم العميل")
            salary = st.number_input("الراتب الشهري الصافي (ر.س)", min_value=0.0, value=0.0, step=500.0)
            obligations = st.number_input("إجمالي الالتزامات الشهرية الحالية (ر.س)", min_value=0.0, value=0.0, step=250.0)
            has_mortgage = st.checkbox("هل يوجد تمويل عقاري قائم؟")
            simah_status = st.selectbox("حالة سمة (SIMAH)", ["منتظم", "تعثرات مسددة", "تعثرات قائمة", "بدون سجل ائتماني"])
        with col2:
            sector = st.selectbox("جهة العمل", ["القطاع الحكومي / شبه حكومي", "قطاع خاص معتمد", "قطاع خاص غير معتمد", "متقاعد"])
            months = st.slider("مدة التمويل المطلوبة (بالأشهر)", min_value=12, max_value=60, value=60, step=12)
            profit_rate = st.number_input("هامش الربح السنوي المتوقع (%)", min_value=0.0, max_value=20.0, value=3.5, step=0.25)
            debt_to_pay = st.number_input("مبلغ المديونية المراد سدادها (ر.س)", min_value=0.0, value=0.0, step=1000.0)

        if has_mortgage:
            max_ratio = 0.65 if salary >= 15000 else 0.55
            law_desc = "حد الاستقطاع الكلي مع العقاري (65% لراتب 15,000+ أو 55% لأقل)"
        else:
            max_ratio = 0.45 if obligations > 0 else 0.3333
            law_desc = "نسبة التمويل الشخصي (33.33%) والحد الأقصى للالتزامات الكلية (45%)"

        max_total_deduction = salary * max_ratio
        available_installment = max(0.0, max_total_deduction - obligations)
        current_ratio = (obligations / salary * 100) if salary > 0 else 0.0

        years = months / 12.0
        total_factor = 1 + (profit_rate / 100.0) * years
        max_finance_amount = (available_installment * months) / total_factor if total_factor > 0 else 0.0
        surplus_after_debt = max_finance_amount - debt_to_pay

        st.divider()
        m1, m2, m3, m4 = st.columns(4)
        m1.metric("نسبة الاستقطاع الحالية", f"{current_ratio:.1f}%")
        m2.metric("القسط المتاح شهرياً", f"{available_installment:,.2f} ر.س")
        m3.metric("أقصى تمويل متاح (تقريبي)", f"{max_finance_amount:,.2f} ر.س")
        m4.metric("صافي الفائض بعد السداد", f"{surplus_after_debt:,.2f} ر.س")

        st.info(f"📌 **الضابط النظامي:** {law_desc} | أقصى استقطاع مسموح: **{max_total_deduction:,.2f} ر.س**")

        if salary > 0:
            if simah_status == "تعثرات قائمة":
                st.error("⚠️ **التوصية:** توجد تعثرات قائمة في سمة؛ يُنصح بمعالجة التعثر أو دراسة حلول السداد والجدولة أولاً.")
            elif current_ratio >= (max_ratio * 100) or available_installment < 300:
                st.warning("⚠️ **التوصية:** نسبة الاستقطاع مرتفعة لدى البنوك؛ يُنصح بدراسة إعادة الجدولة أو خيارات شركات التمويل.")
            elif sector == "القطاع الحكومي / شبه حكومي":
                st.success("✅ **مؤهل للتمويل البنكي:** مناسب للبنوك التجارية الكبرى حسب سياسة تحويل الراتب.")
            else:
                st.success("✅ **مؤهل للدراسة:** مناسب للبنوك المعتمدة أو شركات التمويل المرنة حسب جهة العمل.")

    # ------------------------------------------
    # 3. العملاء وكشف الحساب
    # ------------------------------------------
    elif menu == "👤 العملاء وكشف الحساب":
        st.header("👤 إدارة العملاء وكشف الحساب")
        t1, t2 = st.tabs(["📋 سجل العملاء (إضافة / تعديل / حذف)", "📄 كشف حساب العميل"])

        with t1:
            with st.expander("➕ إضافة عميل جديد", expanded=True):
                cc1, cc2, cc3 = st.columns(3)
                c_name = cc1.text_input("اسم العميل*")
                c_phone = cc2.text_input("رقم الجوال")
                c_work = cc3.selectbox("جهة العمل", ["القطاع الحكومي", "قطاع خاص معتمد", "قطاع خاص غير معتمد", "متقاعد"])
                cc4, cc5, cc6 = st.columns(3)
                c_bank = cc4.text_input("البنك الحالي")
                c_sal = cc5.number_input("الراتب الصافي", min_value=0.0, value=0.0, step=500.0)
                c_obl = cc6.number_input("الالتزامات الشهرية", min_value=0.0, value=0.0, step=250.0)
                cc7, cc8 = st.columns(2)
                c_debt = cc7.number_input("مبلغ المديونية للسداد", min_value=0.0, value=0.0, step=500.0)
                c_status = cc8.selectbox("حالة العميل", ["جديد", "قيد المعالجة", "تم السداد", "مغلق"])

                if st.button("💾 إضافة العميل", type="primary"):
                    if c_name.strip():
                        new_id = f"C-{101 + len(st.session_state.clients)}"
                        new_row = {
                            "رقم العميل": new_id, "اسم العميل": c_name.strip(), "رقم الجوال": c_phone.strip(),
                            "جهة العمل": c_work, "البنك الحالي": c_bank.strip(), "الراتب الصافي": c_sal,
                            "الالتزامات الشهرية": c_obl, "مبلغ المديونية للسداد": c_debt, "الحالة": c_status
                        }
                        st.session_state.clients = pd.concat([st.session_state.clients, pd.DataFrame([new_row])], ignore_index=True)
                        st.success(f"تمت إضافة العميل ({c_name}) بنجاح.")
                        st.rerun()
                    else:
                        st.error("يرجى إدخال اسم العميل.")

            st.subheader("جدول العملاء (تعديل مباشر أو حذف صف)")
            edited_clients = st.data_editor(
                st.session_state.clients,
                num_rows="dynamic",
                use_container_width=True,
                key="clients_editor"
            )
            if st.button("💾 حفظ تعديلات / حذف العملاء"):
                st.session_state.clients = edited_clients
                st.success("تم حفظ تغييرات العملاء.")
                st.rerun()

        with t2:
            if st.session_state.clients.empty:
                st.info("لا يوجد عملاء مضافون بعد. أضف عميلاً أولاً من تبويب سجل العملاء.")
            else:
                client_names = st.session_state.clients["اسم العميل"].dropna().tolist()
                sel_client = st.selectbox("اختر العميل لعرض كشف الحساب", client_names)

                c_info = st.session_state.clients[st.session_state.clients["اسم العميل"] == sel_client].iloc[0]
                c_vouchers = st.session_state.v
