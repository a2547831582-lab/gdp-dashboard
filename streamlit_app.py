import streamlit as st
import pandas as pd
from datetime import datetime, timedelta
import hashlib

st.set_page_config(
    page_title="مكتب ضمان السداد | منصة سداد",
    page_icon="🏛️",
    layout="wide",
)


def h_pwd(p):
    return hashlib.sha256(str(p).encode()).hexdigest()


st.markdown(
    """
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Cairo:wght@400;600;700;800&display=swap');
    html, body, [data-testid="stSidebar"], div, span, label, input, button, textarea {
        font-family: 'Cairo', sans-serif !important;
        direction: RTL !important;
        text-align: right !important;
    }
    .hero {
        background: linear-gradient(135deg, #091629 0%, #1d4ed8 100%);
        color: #fff;
        padding: 24px;
        border-radius: 14px;
        text-align: center !important;
        margin-bottom: 18px;
    }
    .hero h1, .hero p {
        color: #fff !important;
        text-align: center !important;
    }
    .card {
        background: #fff;
        border: 1px solid #e2e8f0;
        border-right: 6px solid #1d4ed8;
        border-radius: 12px;
        padding: 16px;
        margin-bottom: 12px;
        box-shadow: 0 3px 10px rgba(15, 23, 42, 0.04);
    }
    .guide {
        background: #eff6ff;
        border: 1px solid #bfdbfe;
        border-right: 5px solid #1d4ed8;
        border-radius: 10px;
        padding: 14px 18px;
        margin-bottom: 14px;
    }
    [data-testid="stSidebar"] {
        background: linear-gradient(180deg, #091629 0%, #12284a 100%);
    }
    [data-testid="stSidebar"] * {
        color: #f8fafc !important;
    }
    </style>
    """,
    unsafe_allow_html=True,
)


def make_tenant(name, email, pwd, plan, days, purpose, mode, is_demo=False):
    today = datetime.now().date()
    return {
        "name": name,
        "email": email,
        "pwd_hash": h_pwd(pwd),
        "plan": plan,
        "days_policy": days,
        "expiry_date": (today + timedelta(days=days)).strftime("%Y-%m-%d"),
        "active": True,
        "purpose": purpose,
        "mode": mode,
        "currency": "ر.س",
        "chart": {
            "1101001": {"name": "صندوق النقدية الرئيسي", "type": "أصول متداولة", "bal_type": "مدين", "bal": 45000.0 if is_demo else 0.0},
            "1101002": {"name": "صندوق الشريك - أحمد خالد", "type": "أصول متداولة", "bal_type": "مدين", "bal": 10000.0 if is_demo else 0.0},
            "1101003": {"name": "صندوق الشريك - سلطان العتيبي", "type": "أصول متداولة", "bal_type": "مدين", "bal": 8000.0 if is_demo else 0.0},
            "1102001": {"name": "مصرف الراجحي - البنك", "type": "أصول متداولة", "bal_type": "مدين", "bal": 350000.0 if is_demo else 0.0},
            "1103001": {"name": "ذمم العملاء - شركة الفهد", "type": "أصول متداولة", "bal_type": "مدين", "bal": 120000.0 if is_demo else 0.0},
            "2102001": {"name": "مستحقات عمولات الموظفين", "type": "التزامات متداولة", "bal_type": "دائن", "bal": 680.0 if is_demo else 0.0},
            "3101001": {"name": "رأس مال الشريك - أحمد خالد", "type": "حقوق ملكية", "bal_type": "دائن", "bal": 500000.0 if is_demo else 0.0},
            "3101002": {"name": "رأس مال الشريك - سلطان العتيبي", "type": "حقوق ملكية", "bal_type": "دائن", "bal": 400000.0 if is_demo else 0.0},
            "5101001": {"name": "مصروفات عمولات التحصيل", "type": "مصروفات", "bal_type": "مدين", "bal": 680.0 if is_demo else 0.0},
            "5101002": {"name": "مصروفات تشغيلية وإدارية", "type": "مصروفات", "bal_type": "مدين", "bal": 8500.0 if is_demo else 0.0},
        },
        "clients": [
            {"id": "C001", "name": "شركة الفهد", "acc": "1103001", "phone": "0501234567", "debt": 250000.0, "paid": 130000.0, "rem": 120000.0, "status": "نشط"}
        ] if is_demo else [],
        "employees": [
            {"id": "EMP01", "name": "أحمد منصور", "email": "ahmed@sadad.com", "pwd": "123", "rate": 5.0, "earned": 150.0}
        ],
        "partners": [
            {"name": "أحمد خالد", "box_acc": "1101002", "share_pct": 60.0, "withdrawn": 15000.0, "paid_exp": 3000.0},
            {"name": "سلطان العتيبي", "box_acc": "1101003", "share_pct": 40.0, "withdrawn": 10000.0, "paid_exp": 1500.0},
        ],
        "vouchers": [
           "vouchers": [
            {
                "id": "REC-001",
                "date": "2026-01-10",
                "type": "سند قبض",
                "party": "شركة الفهد",
                "amount": 5000.0,
                "acc": "1101001",
                "emp": "أحمد منصور",
                "comm": 250.0,
                "partner": "أحمد خالد",
                "notes": "قسط محصل",
            }
        ] if is_demo else [],
            {
                "id": "REC-001",
                "date": "2026-01-10",
                "type": "سند قبض",
                "party": "شركة الفهد",
                "amount": 5000.0,
                "acc": "1101001",
                "emp": "أحمد منصور",
                "comm": 250.0,
                "partner": "أحمد خالد",
                "notes": "قسط محصل",
            }
        ] if is_demo else [],
        "journal": [
            {
                "eid": 1,
                "date": "2026-01-10",
                "ref": "REC-001",
                "acc": "1101001",
                "name": "صندوق النقدية الرئيسي",
                "debit": 5000.0,
                "credit": 0.0,
                "notes": "تحصيل قسط",
            }
        ] if is_demo else [],
    }


if "init_v2" not in st.session_state:
    st.session_state.init_v2 = True
    st.session_state.tid = None
    st.session_state.role = None
    st.session_state.user = None
    st.session_state.tenants = {
        "daman_sadad": make_tenant(
            "مكتب ضمان السداد",
            "admin@damansadad.com",
            "123456",
            "الباقة المتقدمة",
            365,
            "تحصيل وسداد الديون",
            "رئيسي - سنة",
            is_demo=True,
        ),
        "comp_101": make_tenant(
            "مؤسسة سداد الرياض لخدمات التحصيل",
            "train@sadad.com",
            "123456",
            "نسخة التدريب",
            365,
            "تدريب العملاء والموظفين",
            "تدريبي",
            is_demo=True,
        ),
    }

if st.session_state.tid is None:
    st.markdown(
        '<div class="hero">'
        '<h1>منصة سداد السحابية - مكتب ضمان السداد 🏛️</h1>'
        '<p>إدارة الديون، المحاسبة، الشركاء، بيئة التدريب، والنسخة التجريبية</p>'
        '</div>',
        unsafe_allow_html=True,
    )
    t1, t2, t3 = st.tabs(["🔐 تسجيل الدخول", "🎓 التدريب والتجربة", "🏢 تسجيل منشأة جديدة"])
    with t1:
        u_type = st.selectbox("نوع الحساب", ["إدارة المنشأة", "موظف تحصيل"])
        em = st.text_input("البريد الإلكتروني / اليوزر", value="admin@damansadad.com")
        pw = st.text_input("كلمة المرور", type="password", value="123456")
        if st.button("دخول"):
            for k, t_obj in st.session_state.tenants.items():
                if not t_obj["active"] or datetime.now().date() > datetime.strptime(t_obj["expiry_date"], "%Y-%m-%d").date():
                    continue
                if u_type == "إدارة المنشأة" and t_obj["email"] == em and t_obj["pwd_hash"] == h_pwd(pw):
                    st.session_state.tid, st.session_state.role, st.session_state.user = k, "إدارة", t_obj["name"]
                    st.rerun()
                for e in t_obj["employees"]:
                    if u_type == "موظف تحصيل" and e["email"] == em and e["pwd"] == pw:
                        st.session_state.tid, st.session_state.role, st.session_state.user = k, "موظف", e["name"]
                        st.rerun()
            st.error("بيانات الدخول غير صحيحة أو الحساب معطّل / منتهي الصلاحية.")
    with t2:
        c_tr1, c_tr2 = st.columns(2)
        with c_tr1:
            st.markdown(
                '<div class="card">'
                '<h3>🎓 نسخة البرنامج المعد'<h3>🎓 نسخة البرنامج المعدة للتدريب</h3>'
                '<p>بيانات جاهزة للتعلم وتدريب العملاء دون التأثير على مكتب ضمان السداد.</p>'
                '</div>',
                unsafe_allow_html=True,
            )
            if st.button("دخول نسخة التدريب"):
                st.session_state.tid, st.session_state.role, st.session_state.user = "comp_101", "إدارة", "متدرب / عميل"
                st.rerun()
        with c_tr2:
            st.markdown(
                '<div class="card">'
                '<h3>🧪 النسخة التجريبية</h3>'
                '<p>تجربة سريعة على بيانات مكتب ضمان السداد.</p>'
                '</div>',
                unsafe_allow_html=True,
            )
            if st.button("دخول النسخة التجريبية"):
                st.session_state.tid, st.session_state.role, st.session_state.user = "daman_sadad", "إدارة", "مستخدم تجريبي"
                st.rerun()
    with t3:
        n_name = st.text_input("اسم المؤسسة أو الشركة")
        n_email = st.text_input("البريد الإلكتروني / اليوزر")
        n_pwd = st.text_input("كلمة المرور", type="password")
        n_plan = st.selectbox("الباقة", ["الباقة الأساسية", "الباقة المتقدمة", "باقة المؤسسات"])
        n_days = st.number_input("مدة الاشتراك (بالأيام)", min_value=1, max_value=1095, value=14)
        if st.button("إنشاء المنشأة"):
            if n_name and n_email and n_pwd:
                nid = f"org_{len(st.session_state.tenants)+1}"
                st.session_state.tenants[nid] = make_tenant(
                    n_name, n_email, n_pwd, n_plan, int(n_days), "إدارة الديون والحسابات", "منشأة مسجلة", is_demo=False
                )
                st.session_state.tid, st.session_state.role, st.session_state.user = nid, "إدارة", n_name
                st.rerun()
    st.stop()

t = st.session_state.tenants[st.session_state.tid]
cur = t["currency"]


def add_entry(ref, dt, d_acc, c_acc, amt, notes):
    eid = len({x["eid"] for x in t["journal"]}) + 1
    for acc_k, deb, cre in [(d_acc, float(amt), 0.0), (c_acc, 0.0, float(amt))]:
        t["journal"].append({
            "eid": eid,
            "date": str(dt),
            "ref": ref,
            "acc": acc_k,
            "name": t["chart"][acc_k]["name"],
            "debit": deb,
            "credit": cre,
            "notes": notes,
        })
        if t["chart"][acc_k]["bal_type"] == "مدين":
            t["chart"][acc_k]["bal"] += (deb - cre)
        else:
            t["chart"][acc_k]["bal"] += (cre - deb)


with st.sidebar:
    st.markdown(f"### {t['name']}")
    st.write(f"👤 {st.session_state.user} ({st.session_state.role})")
    st.write(f"📅 ينتهي: {t['expiry_date']} | {'مفعل ✅' if t['active'] else 'معطّل ❌'}")
    if st.button("🚪 تسجيل الخروج"):
        st.session_state.tid = None
        st.rerun()
    st.markdown("---")
    if st.session_state.role == "إدارة":
        opts = [
            "📊 لوحة التحكم والإرشادات",
            "🌳 شجرة الحسابات وفروع الشركاء",
            "👥 العملاء والديون",
            "📝 السندات واليومية",
            "🤝 تقرير الشركاء المنفصل",
            "📈 التقارير وكشوفات الحساب",
            "⚙️ الإعدادات والتحكم بالمنشآت",
        ]
    else:
        opts = [
            "📊 لوحة التحكم والإرشادات",
            "👥 العملاء والديون",
            "📝 السندات واليومية",
            "📈 التقارير وكشوفات الحساب",
        ]
    page = st.radio("القائمة", opts)

if page == "📊 لوحة التحكم والإرشادات":
    st.title(f"📊 {t['name']}")
    c1, c2, c3, c4 = st.columns(4)
    c1.markdown(f"<div class='card'><h4>إجمالي الديون</h4><h2>{sum(x['debt'] for x in t['clients']):,.2f} {cur}</h2></div>", unsafe_allow_html=True)
    c2.markdown(f"<div class='card'><h4>المحصل</h4><h2>{sum(x['paid'] for x in t['clients']):,.2f} {cur}</h2></div>", unsafe_allow_html=True)
    c3.markdown(f"<div class='card'><h4>المتبقي</h4><h2>{sum(x['rem'] for x in t['clients']):,.2f} {cur}</h2></div>", unsafe_allow_html=True)
    c4.markdown(f"<div class='card'><h4>الصناديق والبنك</h4><h2>{sum(v['bal'] for k, v in t['chart'].items() if k.startswith(('1101', '1102'))):,.2f} {cur}</h2></div>", unsafe_allow_html=True)
    st.markdown(
        "<div class='guide'>"
        "<h4>📌 إرشادات الموظفين وقسم المحاسبة</h4>"
        "<p>1. <b>الموظف:</b> يسجل سند القبض ويحدد العميل وحساب التحصيل أو الصندوق لمتابعة التحصيل بدقة.<br>"
        "2. <b>المحاسب:</b> يراجع شجرة الحسابات وفروع الشركاء، يتابع كشوفات الحساب واليومية، ويعتمد تقرير الشركاء.<br>"
        "3. <b>التدريب:</b> استخدم <b>مؤسسة سداد الرياض لخدمات التحصيل</b> لتدريب العملاء دون المساس ببيانات <b>مكتب ضمان السداد</b>.</p>"
        "</div>",
        unsafe_allow_html=True,
    )

elif page == "🌳 شجرة الحسابات وفروع الشركاء":
    st.title("🌳 شجرة الحسابات وإضافة الفروع (مثل صندوق شريك)")
    with st.form("add_acc"):
        ac1, ac2, ac3, ac4 = st.columns(4)
        code = ac1.text_input("رمز الحساب الفرعي (مثال 1101004)")
        aname = ac2.text_input("اسم الحساب (مثال صندوق الشريك - فهد)")
        atype = ac3.selectbox("النوع", ["أصول متداولة", "التزامات متداولة", "حقوق ملكية", "إيرادات", "مصروفات"])
        btype = ac4.selectbox("الطبيعة", ["مدين", "دائن"])
        abal = st.number_input("الرصيد الافتتاحي", min_value=0.0)
        if st.form_submit_button("إضافة الحساب الفرعي"):
            if code and aname:
                t["chart"][code] = {"name": aname, "type": atype, "bal_type": btype, "bal": float(abal)}
                st.rerun()
    st.dataframe(
        pd.DataFrame([
            {"الرمز": k, "الاسم": v["name"], "النوع": v["type"], "الطبيعة": v["bal_type"], "الرصيد": v["bal"]}
            for k, v in t["chart"].items()
        ]),
        use_container_width=True,
    )

elif page == "👥 العملاء والديون":
    st.title("👥 إدارة العملاء وحسابات الديون")
    with st.form("add_client"):
        cc1, cc2, cc3 = st.columns(3)
        cname = cc1.text_input("اسم العميل")
        cphone = cc2.text_input("رقم الجوال", value="0500000000")
        cdebt = cc3.number_input("مبلغ المديونية", min_value=0.0)
        if st.form_submit_button("إضافة عميل"):
            if cname:
                acc_k = f"1103{len(t['clients'])+1:03d}"
                t["chart"][acc_k] = {"name": f"ذمم - {cname}", "type": "أصول متداولة", "bal_type": "مدين", "bal": float(cdebt)}
                t["clients"].append({
                    "id": f"C{len(t['clients'])+1:03d}",
                    "name": cname,
                    "acc": acc_k,
                    "phone": cphone,
                    "debt": float(cdebt),
                    "paid": 0.0,
                    "rem": float(cdebt),
                    "status": "نشط",
                })
                st.rerun()
    if t["clients"]:
        st.dataframe(pd.DataFrame(t["clients"]), use_container_width=True)
    else:
        st.info("لا توجد حسابات عملاء مسجلة حالياً.")

elif page == "📝 السندات واليومية":
    st.title("📝 سندات القبض والصرف واليومية")
    with st.form("v_form"):
        vc1, vc2, vc3, vc4 = st.columns(4)
        vtype = vc1.selectbox("النوع", ["سند قبض", "سند صرف"])
        vparty = vc2.text_input("العميل / المستفيد", value=t["clients"][0]["name"] if t["clients"] else "عميل")
        vamt = vc3.number_input("المبلغ", min_value=1.0, value=1000.0)
        vacc = vc4.selectbox("حساب الصندوق / البنك", [f"{k} - {v['name']}" for k, v in t["chart"].items() if k.startswith(("1101", "1102"))])
        vp_sel = st.selectbox("الشريك المرتبط بالمصروف/السحب (إن وجد)", ["لا يوجد"] + [p["name"] for p in t["partners"]])
        vnotes = st.text_input("البيان", value="عملية مالية")
        if st.form_submit_button("ترحيل السند"):
            ak = vacc.split(" - ")[0]
            vid = f"V-{len(t['vouchers'])+1:03d}"
            t["vouchers"].append({
                "id": vid,
                "date": datetime.now().strftime("%Y-%m-%d"),
                "type": vtype,
                "party": vparty,
                "amount": float(vamt),
                "acc": ak,
                "emp": st.session_state.user,
                "comm": 0.0,
                "partner": vp_sel,
                "notes": vnotes,
            })
            if vtype == "سند قبض":
                c_obj = next((c for c in t["clients"] if c["name"] == vparty), None)
                c_acc = c_obj["acc"] if c_obj else "1103001"
                if c_acc not in t["chart"]:
                    t["chart"][c_acc] = {"name": f"ذمم - {vparty}", "type": "أصول متداولة", "bal_type": "مدين", "bal": 0.0}
                if c_obj:
                    c_obj["paid"] += float(vamt)
                    c_obj["rem"] = max(0.0, c_obj["debt"] - c_obj["paid"])
                add_entry(vid, datetime.now().date(), ak, c_acc, vamt, vnotes)
            else:
                add_entry(vid, datetime.now().date(), "5101002", ak, vamt, vnotes)
                if vp_sel != "لا يوجد":
                    for p in t["partners"]:
                        if p["name"] == vp_sel:
                            p["paid_exp"] += float(vamt)
            st.rerun()
    st.subheader("سجل السندات")
    if t["vouchers"]:
        st.dataframe(pd.DataFrame(t["vouchers"]), use_container_width=True)
    else:
        st.info("لا توجد سندات مسجلة حالياً.")
    st.subheader("دفتر اليومية")
    if t["journal"]:
        st.dataframe(pd.DataFrame(t["journal"]), use_container_width=True)
    else:
        st.info("لا توجد قيود يومية حالياً.")

elif page == "🤝 تقرير الشركاء المنفصل":
    st.title("🤝 تقرير الشركاء المنفصل (الربح، المسحوبات، المصاريف، والرصيد الحالي)")
    net_profit = sum(x["amount"] for x in t["vouchers"] if x["type"] == "سند قبض") - sum(x["amount"] for x in
