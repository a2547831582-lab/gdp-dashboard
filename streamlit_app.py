import streamlit as st
import pandas as pd
from datetime import datetime, timedelta
import hashlib

st.set_page_config(
    page_title="مكتب ضمان السداد | منصة سداد السحابية المتكاملة",
    page_icon="🏛️",
    layout="wide",
    initial_sidebar_state="expanded"
)

def hash_pwd(pwd: str) -> str:
    return hashlib.sha256(str(pwd).encode()).hexdigest()

st.markdown("""
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Cairo:wght@400;600;700;800&display=swap');

    html, body, [data-testid="stSidebar"], .stMarkdown, .stSelectbox, .stButton, div, span, label, input, textarea {
        font-family: 'Cairo', sans-serif !important;
        direction: RTL !important;
        text-align: right !important;
    }

    .main .block-container {
        padding-top: 1.4rem;
        padding-bottom: 2.5rem;
        max-width: 1400px;
    }

    [data-testid="stSidebar"] {
        background: linear-gradient(180deg, #091629 0%, #12284a 100%);
        border-left: 1px solid rgba(255, 255, 255, 0.08);
    }

    [data-testid="stSidebar"] * {
        color: #f8fafc !important;
    }

    [data-testid="stSidebar"] [role="radiogroup"] label {
        background: rgba(255, 255, 255, 0.05);
        border: 1px solid rgba(255, 255, 255, 0.08);
        border-radius: 10px;
        padding: 8px 12px !important;
        margin-bottom: 6px !important;
    }

    .saas-header {
        background: linear-gradient(135deg, #0f294a 0%, #1d4ed8 100%);
        color: #ffffff;
        padding: 28px 24px;
        border-radius: 16px;
        margin-bottom: 22px;
        text-align: center !important;
        box-shadow: 0 8px 24px rgba(15, 41, 74, 0.18);
    }

    .saas-header h1, .saas-header p {
        color: #ffffff !important;
        text-align: center !important;
    }

    .metric-card {
        background-color: #ffffff;
        border-radius: 14px;
        padding: 18px;
        box-shadow: 0 4px 12px rgba(15, 23, 42, 0.05);
        border: 1px solid #e2e8f0;
        border-right: 6px solid #1d4ed8;
        margin-bottom: 12px;
    }

    .plan-card {
        background-color: #f8fafc;
        border: 1px solid #cbd5e1;
        border-radius: 14px;
        padding: 20px;
        text-align: center;
        box-shadow: 0 4px 10px rgba(15, 23, 42, 0.04);
    }

    .guide-box {
        background-color: #eff6ff;
        border: 1px solid #bfdbfe;
        border-right: 6px solid #1d4ed8;
        border-radius: 12px;
        padding: 16px 20px;
        margin-bottom: 16px;
    }

    .receipt-box {
        background-color: #ffffff;
        border: 2px dashed #1d4ed8;
        border-radius: 14px;
        padding: 24px;
        margin-top: 14px;
        box-shadow: 0 4px 12px rgba(0,0,0,0.05);
    }

    .stButton > button {
        width: 100%;
        font-family: 'Cairo', sans-serif !important;
        font-weight: 700 !important;
        border-radius: 10px !important;
        padding: 0.55rem 1rem !important;
    }
    </style>
    """, unsafe_allow_html=True)

if "saas_initialized" not in st.session_state:
    st.session_state.saas_initialized = True
    st.session_state.current_tenant = None
    st.session_state.user_role = None
    st.session_state.logged_user_name = None

    st.session_state.tenants = {
        "daman_sadad": {
            "name": "مكتب ضمان السداد",
            "purpose": "تحصيل وسداد الديون",
            "mode": "تشغيلي رئيسي",
            "active": True,
            "logo": "https://cdn-icons-png.flaticon.com/512/2830/2830284.png",
            "admin_email": "admin@damansadad.com",
            "password_hash": hash_pwd("123456"),
            "plan": "الباقة المتقدمة",
            "policy_label": "اشتراك سنوي (365 يوماً)",
            "expiry_date": (datetime.now() + timedelta(days=365)).strftime("%Y-%m-%d"),
            "currency": "ر.س",
            "chart":
