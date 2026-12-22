def apply_style() -> None:
    st.markdown(
        f"""
        <style>
            @import url('https://fonts.googleapis.com/css2?family=Cairo:wght@600;700;800;900&family=IBM+Plex+Sans+Arabic:wght@500;600;700&display=swap');
            html, body, [class*="css"] {{
                font-family: 'Cairo', 'IBM Plex Sans Arabic', 'Tahoma', sans-serif;
                font-weight: 700;
                direction: rtl;
                text-align: right;
                font-variant-numeric: tabular-nums;
                -webkit-font-smoothing: antialiased;
                -moz-osx-font-smoothing: grayscale;
            }}
            h1, h2, h3, h4, .kpi-val, .hdr h3, .panel-title {{
                font-family: 'Cairo', 'IBM Plex Sans Arabic', sans-serif;
                font-weight: 900;
                letter-spacing: -0.01em;
            }}
            .c-ico {{
                display: inline-flex;
                align-items: center;
                justify-content: center;
                vertical-align: middle;
                flex-shrink: 0;
            }}
            .c-ico svg {{
                width: 100%;
                height: 100%;
            }}
            .stApp {{
                background: linear-gradient(180deg, #F5F3FF 0%, #EDE9FE 55%, #E6E0FA 100%);
                color: #0B1F33;
                position: relative;
            }}
            /* طبقة برج المملكة المعمارية في خلفية لوحة التحكم */
            .stApp::before {{
                content: "";
                position: fixed;
                inset: 0;
                background:
                    linear-gradient(180deg, rgba(245, 243, 255, 0.52) 0%, rgba(237, 233, 254, 0.62) 65%, rgba(221, 214, 254, 0.72) 100%),
                    url("{KINGDOM_TOWER_BG_URI}") center bottom / cover no-repeat;
                opacity: 0.95;
                pointer-events: none;
                z-index: 0;
            }}
            .stApp > div {{
                position: relative;
                z-index: 1;
            }}
            .block-container {{
                padding-top: 1.05rem !important;
                padding-bottom: 2.0rem !important;
                max-width: 1440px !important;
            }}
            .dash-drop {{
                margin-top: 18px;
            }}
            .kingdom-stage {{
                position: relative;
                background:
                    linear-gradient(180deg, rgba(255, 255, 255, 0.45) 0%, rgba(237, 233, 254, 0.55) 100%),
                    url("{KINGDOM_TOWER_BG_URI}") center bottom / cover no-repeat;
                border: 1.5px solid #A78BFA;
                border-radius: 16px;
                padding: 16px 16px 34px;
                box-shadow: 0 10px 26px rgba(76, 29, 149, 0.12);
                margin-bottom: 12px;
                overflow: hidden;
            }}
            .kingdom-stage::after {{
                content: "برج المملكة • نبض التجارة والتمويل";
                position: absolute;
                left: 16px;
                bottom: 10px;
                font-size: 11.5px;
                font-weight: 900;
                color: #3B0764;
                background: rgba(255, 255, 255, 0.90);
                border: 1px solid #C4B5FD;
                padding: 3px 11px;
                border-radius: 999px;
                pointer-events: none;
            }}
            header[data-testid="stHeader"] {{
                background: linear-gradient(90deg, #4C1D95 0%, #6D28D9 55%, #5B21B6 100%) !important;
                height: 2.35rem !important;
                border-bottom: 2px solid #C4B5FD !important;
            }}
            header[data-testid="stHeader"] * {{
                color: #FFFFFF !important;
            }}
            [data-testid="stSidebar"] {{
                background: linear-gradient(180deg, #3B0764 0%, #4C1D95 52%, #5B21B6 100%);
                border-left: 2px solid #A78BFA;
                z-index: 2;
            }}
            [data-testid="stSidebar"] * {{
                color: #F5F3FF !important;
                font-weight: 800 !important;
            }}
            [data-testid="stSidebar"] .stButton > button {{
                background: rgba(255, 255, 255, 0.10) !important;
                color: #FFFFFF !important;
                border: 1px solid rgba(221, 214, 254, 0.35) !important;
            }}
            [data-testid="stSidebar"] .stButton > button:hover {{
                background: rgba(255, 255, 255, 0.22) !important;
                border-color: #DDD6FE !important;
            }}
            .sb-brand {{
                display: flex;
                align-items: center;
                gap: 8px;
                padding: 6px 2px 10px;
                border-bottom: 1.5px solid rgba(221, 214, 254, 0.35);
                margin-bottom: 10px;
                color: #FFFFFF;
                font-weight: 900;
                font-size: 14.5px;
            }}
            .hdr {{
                background: linear-gradient(90deg, rgba(255,255,255,0.95) 0%, rgba(245,243,255,0.92) 100%);
                color: #0B1F33;
                padding: 13px 18px;
                border-radius: 12px;
                border: 1px solid #C4B5FD;
                border-right: 6px solid #6D28D9;
                box-shadow: 0 4px 14px rgba(76, 29, 149, 0.09);
                margin-bottom: 12px;
                display: flex;
                justify-content: space-between;
                align-items: center;
                gap: 12px;
            }}
            .hdr-title {{
                display: flex;
                align-items: center;
                gap: 10px;
                margin: 0;
                font-size: 21px;
                font-weight: 900;
                color: #2E1065;
            }}
            .kpi-row {{
                display: grid;
                grid-template-columns: repeat(4, minmax(170px, 1fr));
                gap: 12px;
                margin: 8px 0 14px;
            }}
            .kpi-card {{
                border-radius: 12px;
                padding: 16px 18px;
                color: #FFFFFF;
                box-shadow: 0 6px 16px rgba(46, 16, 101, 0.18);
                display: flex;
                justify-content: space-between;
                align-items: center;
                gap: 10px;
            }}
            .kpi-teal {{ background: linear-gradient(135deg, #0D9488 0%, #0F766E 100%); }}
            .kpi-blue {{ background: linear-gradient(135deg, #0284C7 0%, #0369A1 100%); }}
            .kpi-navy {{ background: linear-gradient(135deg, #1E3A8A 0%, #172554 100%); }}
            .kpi-indigo {{ background: linear-gradient(135deg, #6D28D9 0%, #4C1D95 100%); }}
            .kpi-label {{ font-size: 13.5px; opacity: 0.98; font-weight: 800; }}
            .kpi-val {{ font-size: 22px; font-weight: 900; margin-top: 3px; }}
            .kpi-ico {{ display: inline-flex; width: 32px; height: 32px; opacity: 0.95; }}
            .panel-card {{
                background: rgba(255, 255, 255, 0.84);
                backdrop-filter: blur(2px);
                border: 1px solid #C4B5FD;
                border-top: 3px solid #7C3AED;
                border-radius: 12px;
                padding: 14px 16px;
                box-shadow: 0 4px 12px rgba(76, 29, 149, 0.08);
                margin-bottom: 12px;
            }}
            .panel-title {{
                display: flex;
                align-items: center;
                gap: 8px;
                font-family: 'Cairo', sans-serif;
                font-size: 15.5px;
                font-weight: 900;
                color: #2E1065;
                margin: 0 0 10px 0;
                padding-bottom: 8px;
                border-bottom: 1.5px solid #EDE9FE;
            }}
            .report-sheet {{
                background: rgba(255, 255, 255, 0.92);
                border: 1px solid #DDD6FE;
                border-radius: 12px;
                padding: 18px 20px;
                margin: 10px 0 14px;
                box-shadow: 0 4px 12px rgba(76, 29, 149, 0.06);
                overflow-x: auto;
            }}
            .report-table {{
                width: 100%;
                border-collapse: collapse;
                font-size: 13.5px;
                direction: rtl;
            }}
            .report-table thead th {{
                background: #F5F3FF;
                color: #2E1065;
                font-weight: 900;
                padding: 11px 12px;
                border-bottom: 2px solid #A78BFA;
                text-align: right;
                white-space: nowrap;
            }}
            .report-table tbody td {{
                padding: 10px 12px;
                border-bottom: 1px solid #EDE9FE;
                color: #1E293B;
                font-weight: 700;
                text-align: right;
                vertical-align: middle;
            }}
            .report-table tbody tr:hover {{
                background: #FAF5FF;
            }}
            .report-table tbody tr.total-row td {{
                background: #EDE9FE;
                color: #2E1065;
                font-weight: 900;
                border-top: 2px solid #7C3AED;
                border-bottom: 2px solid #7C3AED;
            }}
            .box {{
                background: #FFFFFF;
                color: #0B1F33;
                border: 1px solid #DDD6FE;
                border-top: 4px solid #6D28D9;
                border-radius: 12px;
                padding: 16px 18px;
                margin-top: 10px;
                box-shadow: 0 4px 12px rgba(76, 29, 149, 0.07);
            }}
            .kpi-grid {{
                display: grid;
                grid-template-columns: repeat(4, minmax(160px, 1fr));
                gap: 10px;
                margin: 10px 0 14px;
            }}
            .kpi {{
                background: #FAF5FF;
                border: 1px solid #DDD6FE;
                border-right: 4px solid #7C3AED;
                border-radius: 8px;
                padding: 10px 12px;
            }}
            .empty-box {{
                background: #FFFFFF;
                border: 1.5px dashed #A78BFA;
                border-radius: 10px;
                padding: 18px;
                text-align: center;
                color: #4C1D95;
                font-weight: 800;
            }}
            [data-testid="stMetric"] {{
                background: rgba(255, 255, 255, 0.90);
                border: 1px solid #DDD6FE;
                border-top: 3px solid #6D28D9;
                border-radius: 10px;
                padding: 12px 14px;
                box-shadow: 0 2px 8px rgba(76, 29, 149, 0.06);
            }}
            [data-testid="stMetricValue"] {{
                font-weight: 900 !important;
                color: #2E1065 !important;
            }}
            [data-testid="stForm"] {{
                background: rgba(255, 255, 255, 0.92);
                border: 1px solid #DDD6FE;
                border-radius: 12px;
                padding: 16px 18px;
                box-shadow: 0 2px 8px rgba(76, 29, 149, 0.06);
            }}
            .stTabs [data-baseweb="tab-list"] {{
                gap: 6px;
                background: #FFFFFF;
                padding: 6px;
                border-radius: 10px;
                border: 1px solid #DDD6FE;
            }}
            .stTabs [data-baseweb="tab"] {{
                border-radius: 7px;
                font-weight: 900;
                padding: 8px 14px;
                font-size: 14px;
            }}
            .stTabs [aria-selected="true"] {{
                background: linear-gradient(135deg, #6D28D9 0%, #4C1D95 100%) !important;
                color: #FFFFFF !important;
            }}
            .stButton > button, .stDownloadButton > button {{
                border-radius: 8px;
                font-weight: 900;
                font-size: 14px;
            }}
            @media (max-width: 900px) {{
                .kpi-row, .kpi-grid {{ grid-template-columns: repeat(2, minmax(140px, 1fr)); }}
            }}
            @media print {{
                [data-testid="stSidebar"], .stButton, .stDownloadButton, header, footer, .stApp::before {{ display: none !important; }}
                .stApp {{ background: #FFFFFF !important; }}
            }}
        </style>
        """,
        unsafe_allow_html=True,
    )
