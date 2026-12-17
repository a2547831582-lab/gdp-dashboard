import streamlit as st
import pandas as pd
from datetime import datetime, date
import hashlib

# ==========================================
# إعدادات الصفحة والتصميم (نفس الهوية البصرية)
# ==========================================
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
        .saas-header {
            background: linear-gradient(135deg, #1e3a8a, #0f172a);
            color: white;
            padding: 30px;
            border-radius: 15px;
            margin-bottom: 25px;
            text-align: center !important;
            box-shadow: 0 4px 15px rgba(30, 58, 138, 0.2);
        }
        .saas-header h1, .saas-header p {
            text-align: center !important;
            color: white !important;
        }
        .metric-card {
            background-color: #ffffff;
            border-radius: 12px;
            padding: 18px;
            border: 1px solid #e2e8f0;
            box-shadow: 0 2px 6px rgba(0,0,0,0.04);
            text-align: center !important;
            margin-bottom: 15px;
        }
        .metric-card h3 {
            color: #64748b;
            font-size: 14px;
            margin-bottom: 8px;
            text-align: center !important;
        }
        .metric-card h2 {
            color: #1e3a8a;
            font-size: 24px;
            font-weight: 700;
            margin: 0;
            text-align: center !important;
        }
        .pricing-card {
            background-color: #ffffff;
            border: 1px solid #e2e8f0;
            border-radius: 15px;
            padding: 25px;
            text-align: center !important;
            box-shadow: 0 4px 10px rgba(0,0,0,0.03);
            height: 100%;
        }
        .pricing-card-featured {
            background-color: #ffffff;
            border: 2px solid #1e3a8a;
            border-radius: 15px;
            padding: 25px;
            text-align: center !important;
            box-shadow: 0 8px 20px rgba(30, 58, 138, 0.12);
            height: 100%;
        }
        .badge {
            background-color: #1e3a8a;
            color: white;
            padding: 4px 12px;
            border-radius: 20px;
            font-size: 12px;
            display: inline-block;
            margin-bottom: 10px;
        }
        .price {
            color: #1e3a8a;
            font-size: 32px;
            font-weight: 700;
            text-align: center !important;
        }
        .stDataFrame, [data-testid="stDataEditor"] {
            direction: RTL !important;
        }
    </style>
""", unsafe_allow_html=True)

# ==========================================
# دوال مساعدة
# ==========================================
def hash_password(password: str) -> str:
    return hashlib.sha256(password.encode()).hexdigest()

def init_office_data():
    """تهيئة قاعدة البيانات الافتراضية لمكتب ضمان السداد"""
    if "offices" not in st.session_state:
        st.session_state.offices = {
            "daman@sadad.sa": {
                "office_name": "مكتب ضمان السداد لتحصيل وسداد الديون",
                "password": hash_password("123456"),
                "plan": "الباقة المتقدمة",
                "owner": "المدير العام"
            }
        }

    # شجرة الحسابات (بأسلوب سماك المحاسبي)
    if "coa" not in st.session_state:
        st.session_state.coa = pd.DataFrame([
            {"رقم الحساب": "1101", "اسم الحساب": "الصندوق الرئيسي", "التصنيف": "الأصول", "الرصيد الافتتاحي": 50000.0},
            {"رقم الحساب": "1102", "اسم الحساب": "البنك الأهلي - جاري", "التصنيف": "الأصول", "الرصيد الافتتاحي": 150000.0},
            {"رقم الحساب": "1201", "اسم الحساب": "العملاء (ذمم مدينة / سداد)", "التصنيف": "الأصول", "الرصيد الافتتاحي": 80000.0},
            {"رقم الحساب": "2101", "اسم الحساب": "الموردون والجهات الممولة", "التصنيف": "الخصوم", "الرصيد الافتتاحي": 20000.0},
            {"رقم الحساب": "2102", "اسم الحساب": "ذمم الشركاء الدائنة", "التصنيف": "الخصوم", "الرصيد الافتتاحي": 0.0},
            {"رقم الحساب": "3101", "اسم الحساب": "رأس المال", "التصنيف": "حقوق الملكية", "الرصيد الافتتاحي": 260000.0},
            {"رقم الحساب": "4101", "اسم الحساب": "إيرادات عمولات السداد والتمويل", "التصنيف": "الإيرادات", "الرصيد الافتتاحي": 0.0},
            {"رقم الحساب": "4102", "اسم الحساب": "إيرادات أتعاب استشارات وفحص ائتماني", "التصنيف": "الإيرادات", "الرصيد الافتتاحي": 0.0},
            {"رقم الحساب": "5101", "اسم الحساب": "مصروفات إيجار ومرافق", "التصنيف": "المصروفات", "الرصيد الافتتاحي": 0.0},
            {"رقم الحساب": "5102", "اسم الحساب": "رواتب وعمولات الموظفين", "التصنيف": "المصروفات", "الرصيد الافتتاحي": 0.0},
            {"رقم الحساب": "5103", "اسم الحساب": "مصروفات تسويق وإعلانات", "التصنيف": "المصروفات", "الرصيد الافتتاحي": 0.0},
        ])

    # العملاء
    if "clients" not in st.session_state:
        st.session_state.clients = pd.DataFrame([
            {
                "رقم العميل": "C-101", "اسم العميل": "محمد العتيبي", "رقم الجوال": "0501234567",
                "جهة العمل": "القطاع الحكومي", "البنك الحالي": "الراجحي", "الراتب الصافي": 14000.0,
                "الالتزامات الشهرية": 3500.0, "مبلغ المديونية للسداد": 65000.0, "الحالة": "قيد التنفيذ"
            },
            {
                "رقم العميل": "C-102", "اسم العميل": "خالد الشمري", "رقم الجوال": "0559876543",
                "جهة العمل": "قطاع خاص معتمد", "البنك الحالي": "الأهلي", "الراتب الصافي": 11000.0,
                "الالتزامات الشهرية": 4200.0, "مبلغ المديونية للسداد": 45000.0, "الحالة": "تم السداد"
            }
        ])

    # السندات (قبض وصرف)
    if "vouchers" not in st.session_state:
        st.session_state.vouchers = pd.DataFrame([
            {
                "رقم السند": 1001, "التاريخ": "2026-12-01", "النوع": "سند قبض",
                "الحساب المدين": "1102 - البنك الأهلي - جاري", "الحساب الدائن": "4101 - إيرادات عمولات السداد والتمويل",
                "المبلغ": 18000.0, "العميل": "خالد الشمري", "الشريك": "لا يوجد", "البيان": "عمولة استخراج تمويل وسداد مديونية"
            },
            {
                "رقم السند": 1002, "التاريخ": "2026-12-05", "النوع": "سند صرف",
                "الحساب المدين": "5101 - مصروفات إيجار ومرافق", "الحساب الدائن": "1101 - الصندوق الرئيسي",
                "المبلغ": 5000.0, "العميل": "لا يوجد", "الشريك": "أحمد (شريك)", "البيان": "دفعة إيجار المكتب الشهرية"
            }
        ])

    # الشركاء
    if "partners" not in st.session_state:
        st.session_state.partners = pd.DataFrame([
            {"اسم الشريك": "أحمد (شريك)", "نسبة الشراكة %": 50.0, "رأس المال المدفوع": 130000.0},
            {"اسم الشريك": "فهد (شريك)", "نسبة الشراكة %": 50.0, "رأس المال المدفوع": 130000.0},
        ])

    if "logged_in" not in st.session_state:
        st.session_state.logged_in = False
    if "current_office" not in st.session_state:
        st.session_state.current_office = None

init_office_data()

# ==========================================
# دوال المحاسبة والأستاذ العام
# ==========================================
def extract_acc_code(acc_str: str) -> str:
    return str(acc_str).split(" - ")[0].strip()

def compute_journal_entries() -> pd.DataFrame:
    """توليد دفتر اليومية تلقائياً من السندات"""
    rows = []
    for _, v in st.session_state.vouchers.iterrows():
        rows.append({
            "رقم السند": v["رقم السند"],
            "التاريخ": v["التاريخ"],
            "النوع": v["النوع"],
            "رقم الحساب": extract_acc_code(v["الحساب المدين"]),
            "اسم الحساب": v["الحساب المدين"],
            "مدين": float(v["المبلغ"]),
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
            "دائن": float(v["المبلغ"]),
            "البيان": v["البيان"]
        })
    return pd.DataFrame(rows) if rows else pd.DataFrame(
        columns=["رقم السند", "التاريخ", "النوع", "رقم الحساب", "اسم الحساب", "مدين", "دائن", "البيان"]
    )

def compute_trial_balance() -> pd.DataFrame:
    """حساب ميزان المراجعة من الأرصدة الافتتاحية + حركة اليومية"""
    je = compute_journal_entries()
    tb_rows = []
    for _, acc in st.session_state.coa.iterrows():
        code = str(acc["رقم الحساب"])
        name = acc["اسم الحساب"]
        cat = acc["التصنيف"]
        opening = float(acc["الرصيد الافتتاحي"])
        
        mov_dr = je.loc[je["رقم الحساب"] == code, "مدين"].sum() if not je.empty else 0.0
        mov_cr = je.loc[je["رقم الحساب"] == code, "دائن"].sum() if not je.empty else 0.0
        
        # الطبيعة المحاسبية: الأصول والمصروفات مدينة، الباقي دائن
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
# واجهة الدخول والباقات (عند عدم تسجيل الدخول)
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
            st.subheader("دخول النظام المحاسبي")
            st.info("🚀 **النسخة الجاهزة (مكتب ضمان السداد):**\n\nالبريد: `daman@sadad.sa` | كلمة المرور: `123456`")
            email = st.text_input("البريد الإلكتروني للمكتب", value="daman@sadad.sa")
            password = st.text_input("كلمة المرور", type="password", value="123456")
            if st.button("دخول للنظام", type="primary", use_container_width=True):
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
            st.subheader("إنشاء حساب مكتب جديد")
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
        st.subheader("باقات الاشتراك في منصة سداد")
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
                    <p>عمولات الموظفين المركبة</p>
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
# النظام الداخلي (مكتب ضمان السداد)
# ==========================================
else:
    office_name = st.session_state.current_office["office_name"]
    
    st.sidebar.markdown(f"### 🏢 {office_name}")
    st.sidebar.caption(f"الباقة: {st.session_state.current_office['plan']}")
    st.sidebar.divider()
    
    menu = st.sidebar.radio("القائمة الرئيسية", [
        "📊 لوحة المؤشرات",
        "🧮 الفحص الائتماني والأهلية",
        "👥 العملاء وكشف الحساب",
        "🧾 سندات القبض والصرف",
        "🌳 شجرة الحسابات والأرصدة",
        "📘 اليومية وميزان المراجعة",
        "📑 القوائم المالية",
        "🤝 الشركاء والمصروفات والأرباح",
    ])
    
    st.sidebar.divider()
    if st.sidebar.button("🚪 تسجيل الخروج", use_container_width=True):
        st.session_state.logged_in = False
        st.rerun()

    # حسابات سريعة للقوائم
    tb = compute_trial_balance()
    revenues = tb.loc[tb["التصنيف"] == "الإيرادات", "رصيد ختامي دائن"].sum() - tb.loc[tb["التصنيف"] == "الإيرادات", "رصيد ختامي مدين"].sum()
    expenses = tb.loc[tb["التصنيف"] == "المصروفات", "رصيد ختامي مدين"].sum() - tb.loc[tb["التصنيف"] == "المصروفات", "رصيد ختامي دائن"].sum()
    net_profit = revenues - expenses

    # ------------------------------------------
    # 1. لوحة المؤشرات
    # ------------------------------------------
    if menu == "📊 لوحة المؤشرات":
        st.markdown(f"""
            <div class="saas-header" style="padding:18px;">
                <h2 style="margin:0;">{office_name}</h2>
                <p style="margin:5px 0 0 0;">لوحة التحكم المالية ومتابعة طلبات السداد والتمويل</p>
            </div>
        """, unsafe_allow_html=True)

        c1, c2, c3, c4 = st.columns(4)
        total_debts = st.session_state.clients["مبلغ المديونية للسداد"].sum() if not st.session_state.clients.empty else 0
        with c1:
            st.markdown(f'<div class="metric-card"><h3>إجمالي الإيرادات</h3><h2>{revenues:,.0f} ر.س</h2></div>', unsafe_allow_html=True)
        with c2:
            st.markdown(f'<div class="metric-card"><h3>إجمالي المصروفات</h3><h2>{expenses:,.0f} ر.س</h2></div>', unsafe_allow_html=True)
        with c3:
            st.markdown(f'<div class="metric-card"><h3>صافي الأرباح</h3><h2>{net_profit:,.0f} ر.س</h2></div>', unsafe_allow_html=True)
        with c4:
            st.markdown(f'<div class="metric-card"><h3>إجمالي المديونيات النشطة</h3><h2>{total_debts:,.0f} ر.س</h2></div>', unsafe_allow_html=True)

        st.subheader("آخر السندات المسجلة")
        st.dataframe(st.session_state.vouchers.tail(5), use_container_width=True, hide_index=True)

    # ------------------------------------------
    # 2. الفحص الائتماني والأهلية (قانون البنوك وساما)
    # ------------------------------------------
    elif menu == "🧮 الفحص الائتماني والأهلية":
        st.header("🧮 الفحص الائتماني وحاسبة الأهلية التمويلية")
        st.caption("مبنية على ضوابط البنك المركزي السعودي (ساما) لحساب الاستقطاع الشهري والتمويل المتاح.")

        col1, col2 = st.columns(2)
        with col1:
            client_name_calc = st.text_input("اسم العميل (للمعاينة أو الحفظ)")
            salary = st.number_input("الراتب الشهري الصافي (ر.س)", min_value=0.0, value=12000.0, step=500.0)
            obligations = st.number_input("إجمالي الالتزامات الشهرية الحالية (ر.س)", min_value=0.0, value=2000.0, step=250.0)
            has_mortgage = st.checkbox("هل يوجد تمويل عقاري قائم؟")
            simah_status = st.selectbox("حالة سمة (SIMAH)", ["منتظم", "تعثرات مسددة", "تعثرات قائمة", "بدون سجل ائتماني"])
        with col2:
            sector = st.selectbox("جهة العمل", ["القطاع الحكومي / شبه حكومي", "قطاع خاص معتمد", "قطاع خاص غير معتمد", "متقاعد"])
            months = st.slider("مدة التمويل المطلوبة (بالأشهر)", min_value=12, max_value=60, value=60, step=12)
            profit_rate = st.number_input("هامش الربح السنوي المتوقع (%)", min_value=0.0, max_value=15.0, value=3.5, step=0.25)
            debt_to_pay = st.number_input("مبلغ المديونية المراد سدادها (ر.س)", min_value=0.0, value=50000.0, step=1000.0)

        # تطبيق قانون الاستقطاع (ساما)
        if has_mortgage:
            max_ratio = 0.65 if salary >= 15000 else 0.55
            law_desc = "نسبة استقطاع قصوى مع عقاري (65% لراتب 15,000+ أو 55% لأقل)"
        else:
            max_ratio = 0.45 if obligations > 0 else 0.3333
            # التمويل الشخصي لوحده 33.33% والحد الأقصى الكلي بدون عقاري 45%
            personal_cap = 0.3333
            law_desc = "نسبة التمويل الشخصي النظامية (33.33%) والحد الأقصى للالتزامات الكلية (45%)"

        max_total_deduction = salary * max_ratio
        available_installment = max(0.0, max_total_deduction - obligations)
        current_ratio = (obligations / salary * 100) if salary > 0 else 0

        # حساب مبلغ التمويل التقريبي (معادلة القسط الثابت)
        years = months / 12.0
        total_factor = 1 + (profit_rate / 100.0) * years
        max_finance_amount = (available_installment * months) / total_factor if total_factor > 0 else 0.0
        surplus_after_debt = max_finance_amount - debt_to_pay

        st.divider()
        m1, m2, m3, m4 = st.columns(4)
        m1.metric("نسبة الاستقطاع الحالية", f"{current_ratio:.1f}%")
        m2.metric("القسط المتاح شهرياً", f"{available_installment:,.0f} ر.س")
        m3.metric("أقصى تمويل متاح (تقريبي)", f"{max_finance_amount:,.0f} ر.س")
        m4.metric("صافي الفائض بعد السداد", f"{surplus_after_debt:,.0f} ر.س")

        st.info(f"📌 **القانون المطبق:** {law_desc} | الحد الأقصى للاستقطاع: **{max_total_deduction:,.0f} ر.س**")

        # توصية البنك / شركة التمويل
        if simah_status == "تعثرات قائمة":
            st.error("⚠️ **التوصية:** العميل لديه تعثرات قائمة في سمة. يجب سداد التعثر وتحديث التقرير قبل التقديم للبنوك، أو التوجه لحلول سداد المديونيات.")
        elif current_ratio >= (max_ratio * 100) or available_installment < 500:
            st.warning("⚠️ **التوصية:** نسبة الاستقطاع مرتفعة جداً لدى البنوك. يُنصح بـ **إعادة جدولة / دمج التزامات** أو التوجه لشركات تمويل مرنة بعد تخفيض الالتزام.")
        else:
            if sector == "القطاع الحكومي / شبه حكومي":
                st.success("✅ **مؤهل للتمويل البنكي:** مناسب لتحويل الراتب للبنوك الكبرى (الراجحي، الأهلي، الإنماء، البلاد) بأقل هامش ربح.")
            else:
                st.success("✅ **مؤهل:** يمكن التقديم عبر البنوك المعتمدة لجهة العمل أو شركات التمويل (مثل النايفات، التيسير، متاجر، إمكان).")

    # ------------------------------------------
    # 3. العملاء وكشف الحساب
    # ------------------------------------------
    elif menu == "👥 العملاء وكشف الحساب":
        st.header("👥 إدارة العملاء وكشف الحساب")
        t1, t2 = st.tabs(["قائمة العملاء وإضافة جديد", "كشف حساب عميل تفصيلي"])

        with t1:
            with st.expander("➕ إضافة عميل جديد"):
                cc1, cc2, cc3 = st.columns(3)
                c_name = cc1.text_input("اسم العميل")
                c_phone = cc2.text_input("رقم الجوال")
                c_work = cc3.selectbox("جهة العمل", ["القطاع الحكومي", "قطاع خاص معتمد", "قطاع خاص", "متقاعد"])
                cc4, cc5, cc6 = st.columns(3)
                c_bank = cc4.text_input("البنك الحالي", "الراجحي")
                c_sal = cc5.number_input("الراتب الصافي", min_value=0.0, value=10000.0)
                c_obl = cc6.number_input("الالتزامات الشهرية", min_value=0.0, value=0.0)
                c_debt = st.number_input("مبلغ المديونية للسداد", min_value=0.0, value=30000.0)
                c_status = st.selectbox("حالة الملف", ["قيد الدراسة", "قيد التنفيذ", "تم السداد", "مغلق"])
                if st.button("حفظ العميل"):
                    new_id = f"C-{101 + len(st.session_state.clients)}"
                    new_row = {
                        "رقم العميل": new_id, "اسم العميل": c_name, "رقم الجوال": c_phone,
                        "جهة العمل": c_work, "البنك الحالي": c_bank, "الراتب الصافي": c_sal,
                        "الالتزامات الشهرية": c_obl, "مبلغ المديونية للسداد": c_debt, "الحالة": c_status
                    }
                    st.session_state.clients = pd.concat([st.session_state.clients, pd.DataFrame([new_row])], ignore_index=True)
                    st.success(f"تمت إضافة العميل {c_name} بنجاح.")
                    st.rerun()

            st.caption("يمكنك التعديل المباشر داخل الجدول:")
            edited_clients = st.data_editor(st.session_state.clients, num_rows="dynamic", use_container_width=True, key="clients_editor")
            if st.button("💾 حفظ التعديلات على العملاء"):
                st.session_state.clients = edited_clients
                st.success("تم حفظ التعديلات.")

        with t2:
            if not st.session_state.clients.empty:
                sel_client = st.selectbox("اختر العميل لعرض كشف حسابه", st.session_state.clients["اسم العميل"].tolist())
                c_vouchers = st.session_state.vouchers[st.session_state.vouchers["العميل"] == sel_client].copy()
                
                received = c_vouchers.loc[c_vouchers["النوع"] == "سند قبض", "المبلغ"].sum()
                paid = c_vouchers.loc[c_vouchers["النوع"] == "سند صرف", "المبلغ"].sum()
                c_debt_val = st.session_state.clients.loc[st.session_state.clients["اسم العميل"] == sel_client, "مبلغ المديونية للسداد"].sum()
                
                k1, k2, k3 = st.columns(3)
                k1.metric("إجمالي المديونية المسجلة", f"{c_debt_val:,.2f} ر.س")
                k2.metric("إجمالي المقبوضات من العميل", f"{received:,.2f} ر.س")
                k3.metric("إجمالي المدفوعات للعميل / عنه", f"{paid:,.2f} ر.س")
                
                st.dataframe(c_vouchers, use_container_width=True, hide_index=True)
            else:
                st.info("لا يوجد عملاء مسجلون حالياً.")

    # ------------------------------------------
    # 4. سندات القبض والصرف (مع التعديل والحذف)
    # ------------------------------------------
    elif menu == "🧾 سندات القبض والصرف":
        st.header("🧾 سندات القبض والصرف")
        st.caption("يتم ترحيل كل سند تلقائياً إلى دفتر اليومية، الأستاذ العام، والقوائم المالية.")

        acc_options = [f"{r['رقم الحساب']} - {r['اسم الحساب']}" for _, r in st.session_state.coa.iterrows()]
        client_options = ["لا يوجد"] + st.session_state.clients["اسم العميل"].tolist()
        partner_options = ["لا يوجد"] + st.session_state.partners["اسم الشريك"].tolist()

        with st.expander("➕ إنشاء سند قبض أو صرف جديد", expanded=True):
            vc1, vc2, vc3 = st.columns(3)
            v_type = vc1.selectbox("نوع السند", ["سند قبض", "سند صرف"])
            v_date = vc2.date_input("التاريخ", value=date.today())
            v_amount = vc3.number_input("المبلغ (ر.س)", min_value=0.0, value=1000.0, step=100.0)
            
            vc4, vc5 = st.columns(2)
            v_debit = vc4.selectbox("الحساب المدين (من حـ/)", acc_options, index=0)
            v_credit = vc5.selectbox("الحساب الدائن (إلى حـ/)", acc_options, index=min(6, len(acc_options)-1))
            
            vc6, vc7 = st.columns(2)
            v_client = vc6.selectbox("مرتبط بعميل (اختياري)", client_options)
            v_partner = vc7.selectbox("مصروف مدفوع من شريك (اختياري)", partner_options)
            v_desc = st.text_input("البيان / الوصف")

            if st.button("💾 ترحيل وحفظ السند", type="primary"):
                if v_amount <= 0:
                    st.error("يجب أن يكون المبلغ أكبر من صفر.")
                elif v_debit == v_credit:
                    st.error("لا يمكن أن يكون الحساب المدين والدائن نفس الحساب.")
                else:
                    next_id = int(st.session_state.vouchers["رقم السند"].max() + 1) if not st.session_state.vouchers.empty else 1001
                    new_v = {
                        "رقم السند": next_id, "التاريخ": str(v_date), "النوع": v_type,
                        "الحساب المدين": v_debit, "الحساب الدائن": v_credit,
                        "المبلغ": v_amount, "العميل": v_client, "الشريك": v_partner, "البيان": v_desc
                    }
                    st.session_state.vouchers = pd.concat([st.session_state.vouchers, pd.DataFrame([new_v])], ignore_index=True)
                    st.success(f"تم ترحيل السند رقم {next_id} بنجاح!")
                    st.rerun()

        st.subheader("سجل السندات (تعديل / حذف)")
        st.caption("يمكنك تعديل القيم مباشرة في الجدول أو تحديد صف وحذفه، ثم الضغط على حفظ التعديلات.")
        edited_vouchers = st.data_editor(
            st.session_state.vouchers,
            num_rows="dynamic",
            use_container_width=True,
            key="vouchers_editor"
        )
        if st.button("💾 حفظ تعديلات السندات"):
            st.session_state.vouchers = edited_vouchers
            st.success("تم تحديث السندات وإعادة احتساب اليومية والقوائم المالية.")
            st.rerun()

    # ------------------------------------------
    # 5. شجرة الحسابات والأرصدة الافتتاحية
    # ------------------------------------------
    elif menu == "🌳 شجرة الحسابات والأرصدة":
        st.header("🌳 شجرة الحسابات والأرصدة الافتتاحية")
        
        with st.expander("➕ إضافة حساب جديد للشجرة"):
            ac1, ac2, ac3, ac4 = st.columns(4)
            a_code = ac1.text_input("رقم الحساب (مثال: 5104)")
            a_name = ac2.text_input("اسم الحساب")
            a_cat = ac3.selectbox("التصنيف الرئيسي", ["الأصول", "الخصوم", "حقوق الملكية", "الإيرادات", "المصروفات"])
            a_open = ac4.number_input("الرصيد الافتتاحي", value=0.0, step=500.0)
            if st.button("إضافة الحساب"):
                if a_code and a_name:
                    new_acc = {"رقم الحساب": a_code, "اسم الحساب": a_name, "التصنيف": a_cat, "الرصيد الافتتاحي": a_open}
                    st.session_state.coa = pd.concat([st.session_state.coa, pd.DataFrame([new_acc])], ignore_index=True)
                    st.success(f"تمت إضافة الحساب {a_code} - {a_name}.")
                    st.rerun()
                else:
                    st.warning("أدخل رقم الحساب واسمه.")

        st.caption("يمكنك تعديل **الأرصدة الافتتاحية** أو حذف/تعديل أي حساب مباشرة:")
        edited_coa = st.data_editor(st.session_state.coa, num_rows="dynamic", use_container_width=True, key="coa_editor")
        if st.button("💾 حفظ تغييرات شجرة الحسابات"):
            st.session_state.coa = edited_coa
            st.success("تم حفظ شجرة الحسابات والأرصدة الافتتاحية.")
            st.rerun()

    # ------------------------------------------
    # 6. اليومية وميزان المراجعة
    # ------------------------------------------
    elif menu == "📘 اليومية وميزان المراجعة":
        st.header("📘 دفتر اليومية وميزان المراجعة")
        t_j, t_tb = st.tabs(["دفتر اليومية (القيد المزدوج)", "ميزان المراجعة"])
        
        with t_j:
            je = compute_journal_entries()
            st.dataframe(je, use_container_width=True, hide_index=True)
            if not je.empty:
                st.success(f"إجمالي المدين: **{je['مدين'].sum():,.2f}** | إجمالي الدائن: **{je['دائن'].sum():,.2f}**")
        
        with t_tb:
            st.dataframe(tb, use_container_width=True, hide_index=True)
            sum_dr = tb["رصيد ختامي مدين"].sum()
            sum_cr = tb["رصيد ختامي دائن"].sum()
            if abs(sum_dr - sum_cr) < 0.01:
                st.success(f"✅ ميزان المراجعة متوازن! إجمالي المدين = {sum_dr:,.2f} | إجمالي الدائن = {sum_cr:,.2f}")
            else:
                st.warning(f"⚠️ فرق في الأرصدة الافتتاحية أو القيود: المدين = {sum_dr:,.2f} | الدائن = {sum_cr:,.2f}")

    # ------------------------------------------
    # 7. القوائم المالية
    # ------------------------------------------
    elif menu == "📑 القوائم المالية":
        st.header("📑 القوائم المالية الختامية")
        col1, col2 = st.columns(2)
        
        with col1:
            st.subheader("قائمة الدخل (الأرباح والخسائر)")
            rev_df = tb[tb["التصنيف"] == "الإيرادات"][["رقم الحساب", "اسم الحساب", "رصيد ختامي دائن"]]
            exp_df = tb[tb["التصنيف"] == "المصروفات"][["رقم الحساب", "اسم الحساب", "رصيد ختامي مدين"]]
            st.write("**الإيرادات:**")
            st.dataframe(rev_df, use_container_width=True, hide_index=True)
            st.write("**المصروفات:**")
            st.dataframe(exp_df, use_container_width=True, hide_index=True)
            st.metric("صافي الربح / الخسارة", f"{net_profit:,.2f} ر.س")
            
        with col2:
            st.subheader("الميزانية العمومية")
            assets = tb[tb["التصنيف"] == "الأصول"]["رصيد ختامي مدين"].sum() - tb[tb["التصنيف"] == "الأصول"]["رصيد ختامي دائن"].sum()
            liab = tb[tb["التصنيف"] == "الخصوم"]["رصيد ختامي دائن"].sum() - tb[tb["التصنيف"] == "الخصوم"]["رصيد ختامي مدين"].sum()
            equity = tb[tb["التصنيف"] == "حقوق الملكية"]["رصيد ختامي دائن"].sum() - tb[tb["التصنيف"] == "حقوق الملكية"]["رصيد ختامي مدين"].sum() + net_profit
            
            bs_summary = pd.DataFrame([
                {"البند": "إجمالي الأصول", "المبلغ (ر.س)": assets},
                {"البند": "إجمالي الخصوم (الالتزامات)", "المبلغ (ر.س)": liab},
                {"البند": "حقوق الملكية (شامل صافي الربح)", "المبلغ (ر.س)": equity},
                {"البند": "إجمالي الخصوم + حقوق الملكية", "المبلغ (ر.س)": liab + equity},
            ])
            st.dataframe(bs_summary, use_container_width=True, hide_index=True)

    # ------------------------------------------
    # 8. الشركاء والمصروفات والأرباح
    # ------------------------------------------
    elif menu == "🤝 الشركاء والمصروفات والأرباح":
        st.header("🤝 تقرير الشركاء (رأس المال، المصروفات، وتوزيع الأرباح)")
        
        edited_partners = st.data_editor(st.session_state.partners, num_rows="dynamic", use_container_width=True, key="partners_editor")
        if st.button("💾 حفظ بيانات الشركاء"):
            st.session_state.partners = edited_partners
            st.success("تم حفظ بيانات الشركاء.")

        st.subheader("التقرير الختامي لتسوية الشركاء")
        report_rows = []
        for _, p in st.session_state.partners.iterrows():
            p_name = p["اسم الشريك"]
            pct = float(p["نسبة الشراكة %"])
            cap = float(p["رأس المال المدفوع"])
            
            # المصروفات التي دفعها الشريك من ماله الخاص (سندات صرف مسجلة باسمه)
            p_exp = st.session_state.vouchers[
                (st.session_state.vouchers["النوع"] == "سند صرف") &
                (st.session_state.vouchers["الشريك"] == p_name)
            ]["المبلغ"].sum()
            
            profit_share = net_profit * (pct / 100.0)
            total_due = profit_share + p_exp
            
            report_rows.append({
                "اسم الشريك": p_name,
                "نسبة الشراكة %": pct,
                "رأس المال": cap,
                "حصة الشريك من صافي الربح": round(profit_share, 2),
                "مصروفات دفعها الشريك": round(p_exp, 2),
                "إجمالي المستحق للشريك": round(total_due, 2)
            })
        
        st.dataframe(pd.DataFrame(report_rows), use_container_width=True, hide_index=True)
        st.caption("إجمالي المستحق للشركاء = (حصة الشريك من صافي الربح) + (المصروفات التي دفعها الشريك من حسابه الخاص).")
