import base64
import hashlib
import html
import json
import urllib.parse
from datetime import date, timedelta

import pandas as pd
import streamlit as st

st.set_page_config(
    page_title="مكتب ضمان السداد لتحصيل الديون",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded",
)

DEFAULT_CURRENCY = "ر.س"

CSS = """
<style>
    @import url('https://fonts.googleapis.com/css2?family=Cairo:wght@400;600;700;800&display=swap');
    html, body, [class*="css"] { font-family: 'Cairo', sans-serif; direction: rtl; text-align: right; }
    .stApp { background: #f3f5f8; }
    .office-header {
        background: #ffffff;
        border: 1px solid #d7dee7;
        border-right: 6px solid #0f2942;
        border-radius: 10px;
        padding: 16px 22px;
        margin-bottom: 14px;
    }
    .kpi {
        background: #ffffff;
        border: 1px solid #dce3ec;
        border-top: 3px solid #1b4965;
        border-radius: 8px;
        padding: 12px 14px;
    }
    .kpi-lbl { font-size: 12px; color: #52606d; font-weight: 700; }
    .kpi-val { font-size: 21px; color: #0f2942; font-weight: 800; margin-top: 4px; }
    .print-sheet {
        background: #ffffff;
        color: #111827;
        border: 1px solid #cbd5e1;
        border-radius: 8px;
        padding: 20px;
    }
    @media print {
        [data-testid="stSidebar"], .stButton, .stDownloadButton, header, footer { display: none !important; }
        .stApp { background: #ffffff !important; }
    }
</style>
"""
st.markdown(CSS, unsafe_allow_html=True)

SAUDI_ENTITIES = {
    "مصرف الراجحي": {"cat": "بنك", "gov_dbr": 0.45, "priv_dbr": 0.3333, "min_sal": 4000.0, "apr": 4.25, "max_m": 60},
    "البنك الأهلي السعودي": {"cat": "بنك", "gov_dbr": 0.45, "priv_dbr": 0.3333, "min_sal": 5000.0, "apr": 4.45, "max_m": 60},
    "بنك الرياض": {"cat": "بنك", "gov_dbr": 0.45, "priv_dbr": 0.3333, "min_sal": 5000.0, "apr": 4.65, "max_m": 60},
    "مصرف الإنماء": {"cat": "بنك", "gov_dbr": 0.45, "priv_dbr": 0.3333, "min_sal": 4500.0, "apr": 4.40, "max_m": 60},
    "تمويل الأولى": {"cat": "تمويل", "gov_dbr": 0.45, "priv_dbr": 0.3333, "min_sal": 5000.0, "apr": 7.95, "max_m": 48},
    "سلفة": {"cat": "تمويل", "gov_dbr": 0.45, "priv_dbr": 0.3333, "min_sal": 4000.0, "apr": 8.90, "max_m": 36},
}

DEFAULT_CHART = {
    "1101": {"name": "الصندوق الرئيسي", "type": "أصول", "balance_type": "مدين", "opening_balance": 30000.0, "balance": 30000.0},
    "1102": {"name": "البنك / الشبكة", "type": "أصول", "balance_type": "مدين", "opening_balance": 120000.0, "balance": 120000.0},
    "1201": {"name": "ذمم العملاء (المديونيات)", "type": "أصول", "balance_type": "مدين", "opening_balance": 0.0, "balance": 0.0},
    "2101": {"name": "دائنون / جهات تمويلية", "type": "خصوم", "balance_type": "دائن", "opening_balance": 0.0, "balance": 0.0},
    "3100": {"name": "رأس المال التأسيسي", "type": "حقوق ملكية", "balance_type": "دائن", "opening_balance": 150000.0, "balance": 150000.0},
    "4101": {"name": "إيرادات أتعاب التحصيل والتسوية", "type": "إيرادات", "balance_type": "دائن", "opening_balance": 0.0, "balance": 0.0},
    "5101": {"name": "مصروفات رواتب وعمولات محصلين", "type": "مصروفات", "balance_type": "مدين", "opening_balance": 0.0, "balance": 0.0},
    "5102": {"name": "مصروفات إيجار وتشغيل", "type": "مصروفات", "balance_type": "مدين", "opening_balance": 0.0, "balance": 0.0},
}


def make_office(office_id: str, name: str, plan: str = "trial", days: int = 30) -> dict:
    chart = {k: dict(v) for k, v in DEFAULT_CHART.items()}
    partners = [
        {"name": "الشريك الأول", "phone": "0501111111", "acc_code": "3101001", "share_pct": 40.0, "capital": 60000.0, "withdrawn": 0.0, "token": "P-DAM01"},
        {"name": "الشريك الثاني", "phone": "0502222222", "acc_code": "3101002", "share_pct": 30.0, "capital": 45000.0, "withdrawn": 0.0, "token": "P-DAM02"},
        {"name": "الشريك الثالث", "phone": "0503333333", "acc_code": "3101003", "share_pct": 30.0, "capital": 45000.0, "withdrawn": 0.0, "token": "P-DAM03"},
    ]
    for p in partners:
        chart[p["acc_code"]] = {
            "name": f"رأس مال الشريك ({p['name']})",
            "type": "حقوق ملكية",
            "balance_type": "دائن",
            "opening_balance": p["capital"],
            "balance": p["capital"],
        }
    return {
        "office_id": office_id,
        "license": {"plan": plan, "active": True, "expiry_date": (date.today() + timedelta(days=days)).isoformat()},
        "company": {
            "name": name,
            "cr_number": "1010887766",
            "address": "الرياض - حي العليا",
            "phone": "0500000000",
            "email": "accounts@daman-sadad.sa",
            "logo_b64": "",
            "accountant_user": "acc",
            "accountant_pass": "1234",
        },
        "chart": chart,
        "clients": [
            {
                "code": "CL-001",
                "name": "سالم فهد الدوسري",
                "phone": "0554443322",
                "sector": "حكومي",
                "salary": 15000.0,
                "existing_installment": 2500.0,
                "total_debt": 120000.0,
                "paid": 30000.0,
                "remaining": 90000.0,
                "commission_pct": 10.0,
                "status": "تحت التحصيل",
            }
        ],
        "partners": partners,
        "vouchers": [],
        "journal": [],
    }


def init_db() -> dict:
    if "dam_db" not in st.session_state:
        st.session_state.dam_db = {
            "admin_pass": "admin123",
            "offices": {"DAMAN-01": make_office("DAMAN-01", "مكتب ضمان السداد لتحصيل الديون", plan="full", days=365)},
        }
    return st.session_state.dam_db


def rebuild_ledger(office: dict) -> None:
    chart = office.setdefault("chart", {k: dict(v) for k, v in DEFAULT_CHART.items()})
    for acc in chart.values():
        acc["balance"] = float(acc.get("opening_balance", 0.0))

    journal = []
    for i, v in enumerate(office.get("vouchers", []), start=1):
        amt = float(v.get("amount", 0.0))
        dr = str(v.get("debit_acc", "")).strip()
        cr = str(v.get("credit_acc", "")).strip()
        if dr in chart:
            a = chart[dr]
            a["balance"] = a["balance"] + amt if a.get("balance_type") == "مدين" else a["balance"] - amt
        if cr in chart:
            a = chart[cr]
            a["balance"] = a["balance"] + amt if a.get("balance_type") == "دائن" else a["balance"] - amt
        journal.append(
            {
                "رقم القيد": v.get("voucher_no", f"JV-{i:04d}"),
                "التاريخ": v.get("date", date.today().isoformat()),
                "النوع": v.get("type", "قيد"),
                "مدين": dr,
                "دائن": cr,
                "المبلغ": round(amt, 2),
                "البيان": v.get("desc", ""),
            }
        )
    office["journal"] = journal


def partner_link(office_id: str, token: str) -> str:
    base = st.secrets.get("APP_BASE_URL", "https://gdp-dashboard.streamlit.app")
    q = urllib.parse.urlencode({"tenant": office_id, "role": "partner", "token": token})
    return f"{base}/?{q}"


def compute_profit_and_shares(office: dict) -> tuple[float, float, float, list[dict]]:
    chart = office.get("chart", {})
    rev = sum(float(v.get("balance", 0.0)) for k, v in chart.items() if str(k).startswith("4"))
    exp = sum(float(v.get("balance", 0.0)) for k, v in chart.items() if str(k).startswith("5"))
    net = rev - exp
    rows = []
    for p in office.get("partners", []):
        share = float(p.get("share_pct", 0.0))
        cap = float(p.get("capital", 0.0))
        wd = float(p.get("withdrawn", 0.0))
        paid_exp = sum(
            float(v.get("amount", 0.0))
            for v in office.get("vouchers", [])
            if v.get("type") == "سند صرف" and v.get("partner_exp") == p.get("name")
        )
        profit_amt = net * share / 100.0
        due = profit_amt + paid_exp - wd
        rows.append(
            {
                "الشريك": p["name"],
                "الجوال": p.get("phone", ""),
                "النسبة %": round(share, 2),
                "رأس المال": round(cap, 2),
                "حصة الربح": round(profit_amt, 2),
                "مصروفات دفعها": round(paid_exp, 2),
                "المسحوبات": round(wd, 2),
                "صافي المستحق": round(due, 2),
                "الرمز": p.get("token", ""),
                "رابط الدخول": partner_link(office["office_id"], p.get("token", "")),
            }
        )
    return rev, exp, net, rows


def print_report(title: str, company: dict, df: pd.DataFrame) -> None:
    table_html = df.to_html(index=False, border=1) if not df.empty else "<p>لا توجد بيانات.</p>"
    sheet = f"""
    <div class="print-sheet">
        <div style="display:flex;justify-content:space-between;border-bottom:2px solid #0f2942;padding-bottom:8px;margin-bottom:12px;">
            <div>
                <h3 style="margin:0;color:#0f2942;">{html.escape(company.get('name', ''))}</h3>
                <div style="font-size:12px;color:#475569;">س.ت: {html.escape(company.get('cr_number', ''))} | هاتف: {html.escape(company.get('phone', ''))}</div>
            </div>
            <div style="text-align:left;">
                <strong>{html.escape(title)}</strong><br/>
                <span style="font-size:12px;color:#475569;">{date.today().isoformat()} | {DEFAULT_CURRENCY}</span>
            </div>
        </div>
        {table_html}
        <div style="display:flex;justify-content:space-between;margin-top:34px;font-size:13px;">
            <div>توقيع المحاسب: _____________________</div>
            <div>اعتماد المدير العام: _____________________</div>
        </div>
    </div>
    """
    st.markdown(sheet, unsafe_allow_html=True)
    c1, c2 = st.columns(2)
    c1.download_button("⬇️ تصدير CSV", df.to_csv(index=False).encode("utf-8-sig"), f"{title}.csv", "text/csv")
    c2.download_button("⬇️ تصدير HTML للطباعة", sheet.encode("utf-8"), f"{title}.html", "text/html")


db = init_db()
offices = db["offices"]
qp = st.query_params

# بوابة الشريك المباشرة (قراءة فقط)
if qp.get("role") == "partner" and qp.get("tenant") in offices and qp.get("token"):
    off = offices[qp["tenant"]]
    p_match = next((p for p in off.get("partners", []) if p.get("token") == qp["token"]), None)
    if p_match:
        _, _, _, rows = compute_profit_and_shares(off)
        row = next((r for r in rows if r["الشريك"] == p_match["name"]), {})
        st.markdown(f'<div class="office-header"><h2>بوابة الشريك — {html.escape(off["company"]["name"])}</h2><div>{html.escape(p_match["name"])}</div></div>', unsafe_allow_html=True)
        a, b, c, d = st.columns(4)
        a.metric("نسبة الشراكة", f"{row.get('النسبة %', 0)}%")
        b.metric("رأس المال", f"{row.get('رأس المال', 0):,.2f} {DEFAULT_CURRENCY}")
        c.metric("حصة الربح", f"{row.get('حصة الربح', 0):,.2f} {DEFAULT_CURRENCY}")
        d.metric("صافي المستحق", f"{row.get('صافي المستحق', 0):,.2f} {DEFAULT_CURRENCY}")
        st.stop()

st.session_state.setdefault("office_id", "DAMAN-01")
st.session_state.setdefault("role", "Accountant")

with st.sidebar:
    st.markdown("### المكتب والترخيص")
    ids = list(offices.keys())
    oid = st.selectbox("المكتب", ids, index=ids.index(st.session_state.office_id) if st.session_state.office_id in ids else 0)
    st.session_state.office_id = oid
    off = offices[oid]
    comp = off["company"]
    if comp.get("logo_b64"):
        st.image(base64.b64decode(comp["logo_b64"]), width=130)

    lic = off["license"]
    exp_ok = True
    try:
        exp_ok = bool(lic.get("active", True)) and date.today() <= date.fromisoformat(lic["expiry_date"])
    except Exception:
        exp_ok = bool(lic.get("active", True))
    st.success(f"{'نسخة كاملة' if lic.get('plan') == 'full' else 'تجريبية'} — حتى {lic.get('expiry_date')}") if exp_ok else st.error("الترخيص منتهٍ أو موقوف")

    st.markdown("---")
    st.markdown("### الدخول")
    r_sel = st.selectbox("الدور", ["Admin", "Accountant", "Collector", "Partner"])
    pw = st.text_input("كلمة المرور / الرمز", type="password")
    if st.button("تأكيد الدخول", use_container_width=True):
        if r_sel == "Admin" and pw == db["admin_pass"]:
            st.session_state.role = "Admin"
        elif r_sel == "Accountant" and pw == comp.get("accountant_pass"):
            st.session_state.role = "Accountant"
        elif r_sel == "Collector" and pw in ("1234", comp.get("accountant_pass")):
            st.session_state.role = "Collector"
        elif r_sel == "Partner" and any(p.get("token") == pw.strip() for p in off.get("partners", [])):
            st.session_state.role = "Partner"
        else:
            st.error("بيانات غير صحيحة")
    st.caption(f"الصلاحية الحالية: **{st.session_state.role}**")

role = st.session_state.role
chart = off.get("chart", {})
rev_tot, exp_tot, net_prof, share_rows = compute_profit_and_shares(off)
cash_tot = float(chart.get("1101", {}).get("balance", 0.0)) + float(chart.get("1102", {}).get("balance", 0.0))
debt_tot = sum(float(c.get("remaining", 0.0)) for c in off.get("clients", []))

st.markdown(f'<div class="office-header"><h2 style="margin:0;color:#0f2942;">{html.escape(comp["name"])}</h2><div style="color:#52606d;font-size:13px;">المكتب: {html.escape(oid)} | الصلاحية: {html.escape(role)}</div></div>', unsafe_allow_html=True)

k1, k2, k3, k4 = st.columns(4)
k1.markdown(f'<div class="kpi"><div class="kpi-lbl">الصندوق والبنك / الشبكة</div><div class="kpi-val">{cash_tot:,.2f} {DEFAULT_CURRENCY}</div></div>', unsafe_allow_html=True)
k2.markdown(f'<div class="kpi"><div class="kpi-lbl">إجمالي الإيرادات</div><div class="kpi-val">{rev_tot:,.2f} {DEFAULT_CURRENCY}</div></div>', unsafe_allow_html=True)
k3.markdown(f'<div class="kpi"><div class="kpi-lbl">صافي الربح / الخسارة</div><div class="kpi-val">{net_prof:,.2f} {DEFAULT_CURRENCY}</div></div>', unsafe_allow_html=True)
k4.markdown(f'<div class="kpi"><div class="kpi-lbl">المتبقي من الديون</div><div class="kpi-val">{debt_tot:,.2f} {DEFAULT_CURRENCY}</div></div>', unsafe_allow_html=True)

t1, t2, t3, t4, t5, t6, t7 = st.tabs([
    "السندات واليومية",
    "ميزان المراجعة",
    "العملاء والتحصيل",
    "الشركاء (3 شركاء+)",
    "التمويل وDBR",
    "التقارير والطباعة",
    "الإعدادات والتراخيص",
])

with t1:
    acc_labels = {f"{k} - {v['name']}": k for k, v in sorted(chart.items())}
    with st.form("v_form", clear_on_submit=True):
        c1, c2, c3 = st.columns(3)
        v_type = c1.selectbox("نوع السند", ["سند قبض", "سند صرف", "قيد يومية"])
        v_date = c2.date_input("التاريخ", value=date.today())
        v_amt = c3.number_input(f"المبلغ ({DEFAULT_CURRENCY})", min_value=0.0, step=100.0)
        c4, c5, c6 = st.columns(3)
        dr_lbl = c4.selectbox("حساب مدين", list(acc_labels.keys()))
        cr_lbl = c5.selectbox("حساب دائن", list(acc_labels.keys()), index=min(5, len(acc_labels) - 1))
        p_exp = c6.selectbox("مصروف عن شريك", [""] + [p["name"] for p in off.get("partners", [])])
        desc = st.text_input("البيان")
        if st.form_submit_button("ترحيل السند"):
            if role not in ("Admin", "Accountant"):
                st.error("الترحيل للمحاسب أو المدير فقط.")
            elif v_amt <= 0:
                st.error("أدخل مبلغاً أكبر من صفر.")
            else:
                v_no = f"V-{len(off['vouchers']) + 1:04d}"
                off["vouchers"].append({
                    "voucher_no": v_no, "date": v_date.isoformat(), "type": v_type,
                    "debit_acc": acc_labels[dr_lbl], "credit_acc": acc_labels[cr_lbl],
                    "amount": float(v_amt), "partner_exp": p_exp, "desc": desc.strip(),
                })
                rebuild_ledger(off)
                st.success(f"تم ترحيل {v_no}")
                st.rerun()
    st.dataframe(pd.DataFrame(off.get("journal", [])), use_container_width=True)

with t2:
    rows_tb, td, tc = [], 0.0, 0.0
    for code, acc in sorted(chart.items()):
        bal = float(acc.get("balance", 0.0))
        dr = bal if acc.get("balance_type") == "مدين" and bal >= 0 else (-bal if acc.get("balance_type") == "دائن" and bal < 0 else 0.0)
        cr = bal if acc.get("balance_type") == "دائن" and bal >= 0 else (-bal if acc.get("balance_type") == "مدين" and bal < 0 else 0.0)
        td += dr
        tc += cr
        rows_tb.append({"الحساب": code, "الاسم": acc.get("name", ""), "مدين": round(dr, 2), "دائن": round(cr, 2)})
    st.dataframe(pd.DataFrame(rows_tb), use_container_width=True)
    m1, m2, m3 = st.columns(3)
    m1.metric("إجمالي المدين", f"{td:,.2f}")
    m2.metric("إجمالي الدائن", f"{tc:,.2f}")
    m3.metric("الفرق", f"{td - tc:,.2f}")

with t3:
    with st.form("cl_form", clear_on_submit=True):
        c1, c2, c3, c4 = st.columns(4)
        cname = c1.text_input("اسم العميل")
        cphone = c2.text_input("الجوال")
        cdebt = c3.number_input("إجمالي الدين", min_value=0.0, step=1000.0)
        ccomm = c4.number_input("عمولة التحصيل %", min_value=0.0, max_value=50.0, value=10.0)
        if st.form_submit_button("إضافة ملف عميل"):
            if cname.strip():
                off["clients"].append({
                    "code": f"CL-{len(off['clients']) + 1:03d}", "name": cname.strip(), "phone": cphone.strip(),
                    "sector": "حكومي", "salary": 0.0, "existing_installment": 0.0,
                    "total_debt": float(cdebt), "paid": 0.0, "remaining": float(cdebt),
                    "commission_pct": float(ccomm), "status": "تحت التحصيل",
                })
                st.rerun()
    st.dataframe(pd.DataFrame(off.get("clients", [])), use_container_width=True)

with t4:
    with st.form("p_form", clear_on_submit=True):
        c1, c2, c3, c4 = st.columns(4)
        pname = c1.text_input("اسم الشريك")
        pphone = c2.text_input("الجوال")
        pshare = c3.number_input("النسبة %", min_value=0.0, max_value=100.0, value=10.0)
        pcap = c4.number_input("رأس المال", min_value=0.0, step=5000.0)
        if st.form_submit_button("إضافة شريك"):
            if pname.strip():
                code = f"3101{len(off['partners']) + 1:03d}"
                seed = f"{oid}-{pname}-{len(off['partners'])}".encode("utf-8")
                tok = f"P-{hashlib.sha256(seed).hexdigest()[:8].upper()}"
                chart[code] = {"name": f"رأس مال الشريك ({pname.strip()})", "type": "حقوق ملكية", "balance_type": "دائن", "opening_balance": float(pcap), "balance": float(pcap)}
                off["partners"].append({"name": pname.strip(), "phone": pphone.strip(), "acc_code": code, "share_pct": float(pshare), "capital": float(pcap), "withdrawn": 0.0, "token": tok})
                rebuild_ledger(off)
                st.rerun()

    st.dataframe(pd.DataFrame(share_rows), use_container_width=True)
    if share_rows:
        sel_p = st.selectbox("إرسال رابط بوابة الشريك عبر واتساب", [r["الشريك"] for r in share_rows])
        r_obj = next(r for r in share_rows if r["الشريك"] == sel_p)
        ph = "".join(ch for ch in r_obj["الجوال"] if ch.isdigit())
        txt = urllib.parse.quote(f"مرحباً {r_obj['الشريك']}، رابط بوابة الشريك:\n{r_obj['رابط الدخول']}")
        st.link_button("واتساب", f"https://wa.me/{ph}?text={txt}" if ph else f"https://wa.me/?text={txt}")

with t5:
    c1, c2, c3, c4 = st.columns(4)
    sec = c1.selectbox("القطاع", ["حكومي", "خاص"])
    sal = c2.number_input("الراتب", min_value=0.0, value=14000.0, step=500.0)
    inst = c3.number_input("الأقساط الحالية", min_value=0.0, value=2500.0, step=250.0)
    months = c4.slider("الأشهر", 12, 60, 48, 6)
    res = []
    for name, cfg in SAUDI_ENTITIES.items():
        cap_dbr = cfg["gov_dbr"] if sec == "حكومي" else cfg["priv_dbr"]
        avail = max(0.0, sal * cap_dbr - inst)
        m = min(months, cfg["max_m"])
        r_m = (cfg["apr"] / 100.0) / 12.0
        prin = avail * ((1 - (1 + r_m) ** (-m)) / r_m)
        res.append({"الجهة": name, "الفئة": cfg["cat"], "القسط المتاح": round(avail, 2), "التمويل التقديري": round(prin, 2), "الأهلية": "مؤهل" if avail > 0 and sal >= cfg["min_sal"] else "غير مؤهل"})
    st.dataframe(pd.DataFrame(res), use_container_width=True)

with t6:
    kind = st.selectbox("نوع التقرير", ["حصص الشركاء", "المديونيات", "اليومية العامة", "السندات"])
    df_map = {
        "حصص الشركاء": pd.DataFrame(share_rows),
        "المديونيات": pd.DataFrame(off.get("clients", [])),
        "اليومية العامة": pd.DataFrame(off.get("journal", [])),
        "السندات": pd.DataFrame(off.get("vouchers", [])),
    }
    print_report(kind, comp, df_map[kind])

with t7:
    with st.form("comp_form"):
        c1, c2 = st.columns(2)
        n_name = c1.text_input("اسم المكتب", value=comp["name"])
        n_cr = c2.text_input("السجل التجاري", value=comp["cr_number"])
        c3, c4 = st.columns(2)
        n_ph = c3.text_input("الهاتف", value=comp["phone"])
        n_pw = c4.text_input("كلمة مرور المحاسب", value=comp["accountant_pass"])
        logo = st.file_uploader("الشعار", type=["png", "jpg", "jpeg"])
        if st.form_submit_button("حفظ"):
            comp.update({"name": n_name.strip() or comp["name"], "cr_number": n_cr.strip(), "phone": n_ph.strip(), "accountant_pass": n_pw.strip()})
            if logo:
                comp["logo_b64"] = base64.b64encode(logo.getvalue()).decode("utf-8")
            st.rerun()

    if role == "Admin":
        with st.form("new_off"):
            o_id = st.text_input("رمز مكتب جديد")
            o_nm = st.text_input("اسم المكتب الجديد")
            o_pl = st.selectbox("النوع", ["trial", "full"])
            if st.form_submit_button("إضافة مكتب"):
                k = o_id.strip().upper()
                if k and k not in offices:
                    offices[k] = make_office(k, o_nm.strip() or k, plan=o_pl)
                    st.session_state.office_id = k
                    st.rerun()
        lic = off["license"]
        c1, c2 = st.columns(2)
        lic["plan"] = c1.selectbox("الترخيص", ["trial", "full"], index=0 if lic.get("plan") == "trial" else 1)
        if c2.button("تمديد 30 يوماً"):
            lic["expiry_date"] = (date.today() + timedelta(days=30)).isoformat()
            st.rerun()

    st.download_button("نسخ احتياطي JSON", json.dumps(off, ensure_ascii=False, indent=2).encode("utf-8"), f"{oid}.json", "application/json")
