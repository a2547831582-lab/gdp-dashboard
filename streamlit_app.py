import streamlit as st
import pandas as pd
from datetime import datetime, timedelta
import hashlib

st.set_page_config(page_title="مكتب ضمان السداد | منصة سداد", page_icon="🏛️", layout="wide")

def h_pwd(p): return hashlib.sha256(str(p).encode()).hexdigest()

st.markdown("""<style>
@import url('https://fonts.googleapis.com/css2?family=Cairo:wght@400;600;700&display=swap');
html, body, [data-testid="stSidebar"], div, span, label, input, button {font-family:'Cairo',sans-serif!important;direction:RTL!important;text-align:right!important;}
.hero{background:linear-gradient(135deg,#0f294a,#1d4ed8);color:#fff;padding:24px;border-radius:14px;text-align:center!important;margin-bottom:20px;}
.card{background:#fff;border:1px solid #e2e8f0;border-right:6px solid #1d4ed8;border-radius:12px;padding:15px;margin-bottom:10px;box-shadow:0 2px 8px rgba(0,0,0,.04);}
.guide{background:#eff6ff;border:1px solid #bfdbfe;border-right:5px solid #1d4ed8;border-radius:10px;padding:14px;margin-bottom:14px;}
[data-testid="stSidebar"]{background:linear-gradient(180deg,#091629,#12284a);}
[data-testid="stSidebar"] *{color:#f8fafc!important;}
