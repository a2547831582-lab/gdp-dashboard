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
                {"id": "C001", "name": "شركة الفهد للتجارة", "acc_code": "1103001", "phone": "0501234567", "total_debt": 250000.0, "paid": 130000.0, "remaining": 120000.0, "
