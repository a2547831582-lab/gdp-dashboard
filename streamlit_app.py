import base64
import hashlib
import urllib.parse
from datetime import date, datetime, timedelta

import pandas as pd
import streamlit as st

st.set_page_config(
    page_title="منصة سداد السحابية المتكاملة",
    page_icon="💼",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown(
    """
    <style>
        .main, .stApp { direction: rtl; text-align: right; }
        .saas-header {
            background: linear-gradient(135deg, #0f172a 0%, #1e3a8a 60%, #1d4ed8 100%);
            color: #ffffff;
            padding: 22px 26px;
            border-radius: 14px;
            margin-bottom: 16px;
        }
        .smak-bar {
            background: #f1f5f9;
            border-right: 4px solid #1e3a8a;
            padding: 10px 16px;
            border-radius: 8px;
            margin-bottom: 14px;
            font-weight: 600;
            color: #0f172a;
        }
        .metric-card, .plan-card {
            background: #ffffff;
            border: 1px solid #e2e8f0;
            border-right: 4px solid #1e3a8a;
            border-radius: 12px;
            padding: 14px;
            margin-bottom: 10px;
        }
        .receipt-box, .printable-report {
            background: #ffffff;
            color: #0f172a;
            border: 1px solid #cbd5e1;
            border-radius: 12px;
            padding: 18px;
            margin: 10px 0;
        }
    </style>
    """,
    unsafe_allow_html=True,
)


def hash_pass(raw: str) -> str:
    return hashlib.sha256(str(raw or "").encode("utf-8")).hexdigest()


def base_daman_chart() -> dict:
    return {
        "1101001": {"name": "صندوق النقدية الرئيسي", "type": "أصول متداولة", "balance_type": "مدين", "opening_balance": 0.0, "balance": 0.0},
        "1102001": {"name": "الحساب البنكي الرئيسي", "type": "أصول متداولة", "balance_type": "مدين", "opening_balance": 0.0, "balance": 0.0},
        "1102002": {"name": "حساب الشبكة (مدى)", "type": "أصول متداولة", "balance_type": "مدين", "opening_balance": 0.0, "balance": 0.0},
        "1103001": {"name": "ذمم العملاء الرئيسية", "type": "أصول متداولة", "balance_type": "مدين", "opening_balance": 0.0, "balance": 0.0},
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


def parse_date_safe(d_str: str) -> date:
    try:
        return date.fromisoformat(str(d_str)[:10])
    except Exception:
        return date.today()


def get_license_status(t_data: dict) -> tuple[bool, str]:
    edition = t_data.get("edition_type", "أصلية")
    if edition == "أصلية":
        return True, "نسخة أصلية مفعّلة بالكامل"
    exp_d = parse_date_safe(t_data.get("expiry_date", str(date.today())))
    days_left = (exp_d - date.today()).days
    if days_left < 0:
        return False, f"انتهت فترة النسخة التجريبية بتاريخ {exp_d} (منذ {abs(days_left)} يوم)"
    return True, f"نسخة تجريبية نشطة — متبقي {days_left} يوم (تنتهي في {exp_d})"


def ensure_tenant_defaults(t_data: dict) -> dict:
    t_data.setdefault("name", "منشأة")
    t_data.setdefault("buyer_name", t_data["name"])
    t_data.setdefault("phone", "")
    t_data.setdefault("logo", "https://cdn-icons-png.flaticon.com/512/2830/2830284.png")
    t_data.setdefault("admin_email", "admin@sadad.sa")
    t_data.setdefault("accountant_email", "acc@sadad.sa")
    t_data.setdefault("accountant_pass", "123456")
    t_data.setdefault("password_hash", hash_pass("123456"))
    t_data.setdefault("plan", "الباقة المتقدمة")
    t_data.setdefault("edition_type", "أصلية")
    t_data.setdefault("start_date", str(date.today()))
    t_data.setdefault("trial_days", 30)
    t_data.setdefault("expiry_date", str(date.today() + timedelta(days=365)))
    t_data.setdefault("currency", "ر.س")
    t_data.setdefault("share_link", "https://gdp-dashboard-7pagcfzag6b.streamlit.app/")
    t_data.setdefault("chart", base_daman_chart())
    t_data.setdefault("clients", [])
    t_data.setdefault("employees", [])
    t_data.setdefault("non_employees", [])
    t_data.setdefault("commissions", [])
    t_data.setdefault("partners", [])
    t_data.setdefault("vouchers", [])
    t_data.setdefault("journal", [])
    return t_data


def rebuild_tenant_accounting(t_data: dict) -> None:
    ensure_tenant_defaults(t_data)
    for _, acc in t_data["chart"].items():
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
        if client_obj and client_obj.get("acc_code") in t_data["chart"]:
            client_code = client_obj["acc_code"]
        elif "1103001" in t_data["chart"]:
            client_code = "1103001"
        else:
            client_code = None

        if v_type == "سند قبض":
            debit_acc = bank_code if bank_code in t_data["chart"] else None
            credit_acc = client_code if client_code else ("4101001" if "4101001" in t_data["chart"] else None)
        else:
            debit_acc = str(v.get("debit_acc", "5101002"))
            if debit_acc not in t_data["chart"]:
                debit_acc = "5101002" if "5101002" in t_data["chart"] else None
            credit_acc = bank_code if bank_code in t_data["chart"] else None

        if debit_acc and credit_acc and amt > 0:
            t_data["journal"].append(
                {
                    "entry_id": entry_counter,
                    "date": v_date,
                    "voucher_id": v_id,
                    "acc_code": debit_acc,
                    "acc_name": t_data["chart"][debit_acc]["name"],
                    "debit": amt,
                    "credit": 0.0,
                    "notes": f"{v_type} {v_id}: {notes}",
                }
            )
            if t_data["chart"][debit_acc]["balance_type"] == "مدين":
                t_data["chart"][debit_acc]["balance"] += amt
            else:
                t_data["chart"][debit_acc]["balance"] -= amt

            t_data["journal"].append(
                {
                    "entry_id": entry_counter,
                    "date": v_date,
                    "voucher_id": v_id,
                    "acc_code": credit_acc,
                    "acc_name": t_data["chart"][credit_acc]["name"],
                    "debit": 0.0,
                    "credit": amt,
                    "notes": f"{v_type} {v_id}: {notes}",
                }
            )
            if t_data["chart"][credit_acc]["balance_type"] == "دائن":
                t_data["chart"][credit_acc]["balance"] += amt
            else:
                t_data["chart"][credit_acc]["balance"] -= amt

            if emp_comm > 0 and "5101001" in t_data["chart"] and "2102001" in t_data["chart"]:
                t_data["journal"].append(
                    {
                        "entry_id": entry_counter,
                        "date": v_date,
                        "voucher_id": v_id,
                        "acc_code": "5101001",
                        "acc_name": t_data["chart"]["5101001"]["name"],
                        "debit": emp_comm,
                        "credit": 0.0,
                        "notes": f"عمولة ({emp_name}) - {v_id}",
                    }
                )
                t_data["chart"]["5101001"]["balance"] += emp_comm
                t_data["journal"].append(
                    {
                        "entry_id": entry_counter,
                        "date": v_date,
                        "voucher_id": v_id,
                        "acc_code": "2102001",
                        "acc_name": t_data["chart"]["2102001"]["name"],
                        "debit": 0.0,
                        "credit": emp_comm,
                        "notes": f"مستحق عمولة ({emp_name}) - {v_id}",
                    }
                )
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


def render_signature_block(left_label: str, right_label: str) -> None:
    c1, c2 = st.columns(2)
    c1.markdown(f"<div style='border-top:1px dashed #94a3b8;padding-top:6px;text-align:center;'>{left_label}</div>", unsafe_allow_html=True)
    c2.markdown(f"<div style='border-top:1px dashed #94a3b8;padding-top:6px;text-align:center;'>{right_label}</div>", unsafe_allow_html=True)


if "saas_initialized" not in st.session_state:
    st.session_state.saas_initialized = True
    st.session_state.current_tenant = None
    st.session_state.user_role = None
    st.session_state.logged_user_name = None

    st.session_state.tenants = {
        "daman_office": ensure_tenant_defaults(
            {
                "name": "مكتب ضمان السداد لتحصيل وسداد الديون",
                "buyer_name": "مكتب ضمان السداد",
                "phone": "0500000000",
                "admin_email": "daman@sadad.sa",
                "accountant_email": "acc@sadad.sa",
                "accountant_pass": "123456",
                "password_hash": hash_pass("123456"),
                "edition_type": "أصلية",
            }
        ),
        "preview_demo": ensure_tenant_defaults(
            {
                "name": "نسخة المعاينة الجاهزة (مكتب ضمان السداد)",
                "buyer_name": "معاينة العمليات والتمويل",
                "phone": "0550000000",
                "admin_email": "preview@sadad.sa",
                "accountant_email": "acc.preview@sadad.sa",
                "accountant_pass": "123456",
                "password_hash": hash_pass("123456"),
                "edition_type": "تجريبية",
                "trial_days": 14,
                "expiry_date": str(date.today() + timedelta(days=14)),
                "clients": [
                    {"id": "C001", "name": "عميل معاينة 1", "acc_code": "1103001", "phone": "0501112233", "total_debt": 60000.0, "paid": 10000.0, "remaining": 50000.0, "commission_rate": 10.0, "due_date": str(date.today() + timedelta(days=2)), "status": "نشط"}
                ],
                "employees": [
                    {"id": "EMP01", "name": "موظف معاينة", "email": "emp@sadad.sa", "password": "123", "role": "مسؤول تحصيل", "comm_type": "مبلغ مقطوع", "comm_val": 1.0, "comm_pct": 0.0, "total_earned_comm": 0.0}
                ],
                "non_employees": [{"name": "وسيط خارجي (غير موظف)", "phone": "0552223344", "fixed_comm": 1.0}],
                "partners": [
                    {"name": "شريك أول", "phone": "0503334455", "acc_code": "3101001", "share_pct": 50.0, "capital": 105000.0, "withdrawn": 0.0},
                    {"name": "شريك ثاني", "phone": "0504445566", "acc_code": "3101001", "share_pct": 50.0, "capital": 105000.0, "withdrawn": 0.0},
                ],
                "vouchers": [
                    {"id": "REC-001", "date": str(date.today()), "type": "سند قبض", "client": "عميل معاينة 1", "amount": 10000.0, "payment_method": "البنك", "bank_acc": "1102001", "employee": "موظف معاينة", "partner_exp": "", "emp_comm": 1.0, "total_deal_comm": 5.0, "rem_for_partners": 4.0, "net_to_partners": 9999.0, "notes": "دفعة معاينة", "posted": True}
                ],
            }
        ),
    }
    rebuild_tenant_accounting(st.session_state.tenants["preview_demo"])

if st.session_state.current_tenant is None:
    st.markdown(
        '<div class="saas-header"><h1>منصة سداد السحابية المتكاملة 💼</h1>'
        '<p>نظام سداد الديون والمحاسبة متعدد المكاتب والشركات - الإصدار المحاسبي الأساسي</p></div>',
        unsafe_allow_html=True,
    )
    tab_login, tab_buyers_ctrl, tab_register, tab_pricing = st.tabs(
        ["🔐 تسجيل دخول المكاتب والموظفين", "🎛️ إعدادات المشترين والنسخة التجريبية", "✨ تسجيل مشتري / مكتب جديد", "💳 باقات الاشتراك"]
    )

    with tab_login:
        tenant_keys = list(st.session_state.tenants.keys())
        chosen_t_id = st.selectbox("اختر الحساب / النسخة:", tenant_keys, format_func=lambda k: st.session_state.tenants[k]["name"])
        chosen_t = ensure_tenant_defaults(st.session_state.tenants[chosen_t_id])
        is_valid_lic, lic_msg = get_license_status(chosen_t)
        st.info(lic_msg)
        user_type = st.selectbox("نوع الحساب / الصلاحية:", ["إدارة", "محاسب (تحكم وإدخال كامل)", "شريك (اطلاع وتقارير)", "موظف تحصيل"])
        login_email = st.text_input("البريد الإلكتروني", value=chosen_t["accountant_email"] if "محاسب" in user_type else chosen_t["admin_email"])
        login_pass = st.text_input("كلمة المرور", type="password", value="123" if user_type == "موظف تحصيل" else "123456")
        if st.button("دخول المنصة 🔓"):
            ok_admin = login_email.strip() == chosen_t["admin_email"] and chosen_t["password_hash"] == hash_pass(login_pass)
            ok_acc = login_email.strip() == chosen_t["accountant_email"] and login_pass == chosen_t["accountant_pass"]
            ok_partner = "شريك" in user_type and login_pass == "123456"
            ok_emp = any(e.get("email") == login_email.strip() and e.get("password") == login_pass for e in chosen_t.get("employees", []))
            if ok_admin or ok_acc or ok_partner or ok_emp:
                st.session_state.current_tenant = chosen_t_id
                st.session_state.user_role = user_type
                st.session_state.logged_user_name = login_email.strip() or chosen_t["name"]
                st.rerun()
            else:
                st.error("بيانات الدخول غير صحيحة!")

    with tab_buyers_ctrl:
        b_keys = list(st.session_state.tenants.keys())
        sel_b_id = st.selectbox("اختر المشتري / الحساب:", b_keys, key="ctrl_buyer_sel")
        b_data = ensure_tenant_defaults(st.session_state.tenants[sel_b_id])
        with st.form("buyer_control_form"):
            b_buyer_name = st.text_input("اسم المشتري", value=b_data.get("buyer_name", b_data["name"]))
            b_office_name = st.text_input("اسم المكتب / الشركة", value=b_data["name"])
            b_edition = st.selectbox("نوع النسخة", ["تجريبية", "أصلية"], index=1 if b_data["edition_type"] == "أصلية" else 0)
            b_expiry = st.date_input("تاريخ نهاية النسخة", value=parse_date_safe(b_data["expiry_date"]))
            if st.form_submit_button("💾 حفظ إعدادات المشتري والنسخة"):
                b_data["buyer_name"] = b_buyer_name.strip() or b_data["name"]
                b_data["name"] = b_office_name.strip() or b_data["name"]
                b_data["edition_type"] = b_edition
                b_data["expiry_date"] = str(b_expiry)
                st.success("تم الحفظ.")
                st.rerun()

    with tab_register:
        with st.form("reg_form"):
            new_comp_name = st.text_input("اسم المؤسسة / المكتب")
            new_email = st.text_input("البريد الإلكتروني للإدارة")
            new_pass = st.text_input("كلمة المرور المطلوبة", type="password")
            if st.form_submit_button("إنشاء الحساب 🚀"):
                if new_comp_name and new_email and new_pass:
                    t_id = f"buyer_{len(st.session_state.tenants) + 101}"
                    st.session_state.tenants[t_id] = ensure_tenant_defaults(
                        {"name": new_comp_name.strip(), "admin_email": new_email.strip(), "password_hash": hash_pass(new_pass)}
                    )
                    st.session_state.current_tenant = t_id
                    st.session_state.user_role = "إدارة"
                    st.session_state.logged_user_name = new_comp_name.strip()
                    st.rerun()

    with tab_pricing:
        st.markdown('<div class="plan-card"><h3>الباقة المتقدمة</h3><p>شجرة الحسابات، السندات، اليومية، ميزان المراجعة، العملاء، والشركاء.</p></div>', unsafe_allow_html=True)
    st.stop()

tenant_id = st.session_state.current_tenant
tenant_data = ensure_tenant_defaults(st.session_state.tenants[tenant_id])
cur = tenant_data["currency"]
role = st.session_state.user_role or "إدارة"
_, active_lic_note = get_license_status(tenant_data)

with st.sidebar:
    st.image(tenant_data["logo"], width=65)
    st.markdown(f"<h3 style='color:#1e3a8a;margin:0;'>{tenant_data['name']}</h3>", unsafe_allow_html=True)
    st.markdown(f"👤 المستخدم: **{st.session_state.logged_user_name}**")
    st.markdown(f"🛡️ الصلاحية: **{role}**")
    if st.button("🚪 تسجيل الخروج", key="logout_btn"):
        st.session_state.current_tenant = None
        st.rerun()
    menu = st.radio(
        "الخيارات المتاحة:",
        [
            "📊 لوحة التحكم والمؤشرات",
            "🔔 تنبيهات الاستحقاق والواتساب",
            "🌳 شجرة الحسابات",
            "📝 سندات القبض والصرف",
            "📖 دفتر اليومية العامة",
            "⚖️ ميزان المراجعة",
            "👥 إدارة العملاء والديون",
            "🧑‍💼 إدارة الموظفين والعمولات",
            "🏦 الخزينة والبنك والشبكة",
            "💰 توزيع أرباح الشركاء",
            "📈 التقارير المالية الختامية",
            "⚙️ إعدادات الشركة والشعار والروابط",
        ],
    )

st.markdown(f"<div class='smak-bar'>🏛️ {tenant_data['name']} | {active_lic_note}</div>", unsafe_allow_html=True)

if menu == "📊 لوحة التحكم والمؤشرات":
    st.title("📊 لوحة التحكم والملخص المالي للمنشأة")
    total_debts = sum(float(c.get("total_debt", 0.0)) for c in tenant_data["clients"])
    total_paid = sum(float(c.get("paid", 0.0)) for c in tenant_data["clients"])
    remaining_debts = sum(float(c.get("remaining", 0.0)) for c in tenant_data["clients"])
    cash_bal = float(tenant_data["chart"].get("1101001", {}).get("balance", 0.0))
    bank_bal = float(tenant_data["chart"].get("1102001", {}).get("balance", 0.0))
    net_bal = float(tenant_data["chart"].get("1102002", {}).get("balance", 0.0))

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("إجمالي الديون", f"{total_debts:,.2f} {cur}")
    c2.metric("المحصل والمسدد", f"{total_paid:,.2f} {cur}")
    c3.metric("المتبقي المستحق", f"{remaining_debts:,.2f} {cur}")
    c4.metric("إجمالي السيولة", f"{cash_bal + bank_bal + net_bal:,.2f} {cur}")
    if tenant_data["vouchers"]:
        st.dataframe(pd.DataFrame(tenant_data["vouchers"]), use_container_width=True)

elif menu == "🔔 تنبيهات الاستحقاق والواتساب":
    st.title("🔔 تنبيهات مواعيد الاستحقاق والواتساب")
    if tenant_data["clients"]:
        c_pick = st.selectbox("اختر العميل:", [c["name"] for c in tenant_data["clients"]])
        c_obj = next(c for c in tenant_data["clients"] if c["name"] == c_pick)
        msg = f"السلام عليكم {c_obj['name']}، المتبقي المستحق {float(c_obj.get('remaining', 0.0)):,.2f} {cur}."
        st.link_button("💬 إرسال واتساب", whatsapp_url(c_obj.get("phone", ""), msg))
    else:
        st.info("لا يوجد عملاء مسجلون.")

elif menu == "🌳 شجرة الحسابات":
    st.title("🌳 شجرة ودليل الحسابات المحاسبية")
    with st.form("حساب_جديد"):
        code = st.text_input("رمز الحساب")
        name = st.text_input("اسم الحساب")
        acc_type = st.selectbox("نوع الحساب", ["أصول متداولة", "التزامات متداولة", "حقوق ملكية", "إيرادات", "مصروفات"])
        nature = st.selectbox("طبيعة الحساب", ["مدين", "دائن"])
        bal = st.number_input("الرصيد الافتتاحي", min_value=0.0)
        if st.form_submit_button("حفظ الحساب"):
            if code.strip() and name.strip():
                tenant_data["chart"][code.strip()] = {"name": name.strip(), "type": acc_type, "balance_type": nature, "opening_balance": float(bal), "balance": float(bal)}
                rebuild_tenant_accounting(tenant_data)
                st.rerun()
    rows = [{"الرمز": k, "اسم الحساب": v["name"], "التصنيف": v["type"], "الطبيعة": v["balance_type"], "الرصيد الافتتاحي": v.get("opening_balance", 0.0), "الرصيد الحالي": v.get("balance", 0.0)} for k, v in tenant_data["chart"].items()]
    st.dataframe(pd.DataFrame(rows), use_container_width=True)

elif menu == "📝 سندات القبض والصرف":
    st.title("📝 سندات القبض والصرف")
    t1, t2, t3 = st.tabs(["💵 سند قبض", "💸 سند صرف", "📋 السجل"])
    with t1:
        if not tenant_data["clients"]:
            st.warning("أضف عميلاً أولاً من (إدارة العملاء والديون).")
        else:
            with st.form("سند_قبض"):
                c_sel = st.selectbox("العميل", [c["name"] for c in tenant_data["clients"]])
                amount_val = st.number_input("المبلغ المقبوض", min_value=1.0, value=1000.0)
                pay_m = st.selectbox("طريقة السداد", ["الصندوق", "البنك", "الشبكة"])
                notes_val = st.text_input("البيان", "قسط سداد مديونية")
                if st.form_submit_button("حفظ وترحيل سند القبض"):
                    bank_code = "1101001" if pay_m == "الصندوق" else ("1102001" if pay_m == "البنك" else "1102002")
                    v_id = f"REC-{len(tenant_data['vouchers']) + 1:03d}"
                    tenant_data["vouchers"].append({"id": v_id, "date": str(date.today()), "type": "سند قبض", "client": c_sel, "amount": float(amount_val), "payment_method": pay_m, "bank_acc": bank_code, "notes": notes_val})
                    rebuild_tenant_accounting(tenant_data)
                    st.rerun()
    with t2:
        with st.form("سند_صرف"):
            payee = st.text_input("المستفيد")
            amt_s = st.number_input("المبلغ", min_value=1.0, value=500.0)
            notes_s = st.text_input("البيان", "مصروف تشغيلي")
            if st.form_submit_button("حفظ وترحيل سند الصرف"):
                if payee.strip():
                    v_id = f"PAY-{len(tenant_data['vouchers']) + 1:03d}"
                    tenant_data["vouchers"].append({"id": v_id, "date": str(date.today()), "type": "سند صرف", "client": payee.strip(), "amount": float(amt_s), "payment_method": "الصندوق", "bank_acc": "1101001", "debit_acc": "5101002", "notes": notes_s})
                    rebuild_tenant_accounting(tenant_data)
                    st.rerun()
    with t3:
        if tenant_data["vouchers"]:
            st.dataframe(pd.DataFrame(tenant_data["vouchers"]), use_container_width=True)

elif menu == "📖 دفتر اليومية العامة":
    st.title("📖 دفتر اليومية العامة")
    if tenant_data["journal"]:
        st.dataframe(pd.DataFrame(tenant_data["journal"]), use_container_width=True)
    else:
        st.info("لا توجد قيود حالياً.")

elif menu == "⚖️ ميزان المراجعة":
    st.title("⚖️ ميزان المراجعة بالأرصدة")
    tb_df = pd.DataFrame(
        [
            {
                "كود الحساب": k,
                "اسم الحساب": v["name"],
                "الرصيد الافتتاحي": float(v.get("opening_balance", 0.0)),
                "مجموع مدين": sum(j["debit"] for j in tenant_data["journal"] if j["acc_code"] == k),
                "مجموع دائن": sum(j["credit"] for j in tenant_data["journal"] if j["acc_code"] == k),
                "الرصيد الحالي": float(v.get("balance", 0.0)),
            }
            for k, v in tenant_data["chart"].items()
        ]
    )
    st.dataframe(tb_df, use_container_width=True)

elif menu == "👥 إدارة العملاء والديون":
    st.title("👥 إدارة العملاء ومتابعة تحصيل الديون")
    with st.form("عميل"):
        c_name = st.text_input("اسم العميل")
        c_phone = st.text_input("رقم الجوال", value="0500000000")
        c_debt = st.number_input("إجمالي الدين", min_value=0.0)
        if st.form_submit_button("حفظ"):
            if c_name.strip():
                code = f"1103{len(tenant_data['clients']) + 1:03d}"
                tenant_data["chart"][code] = {"name": f"ذمم - {c_name.strip()}", "type": "أصول متداولة", "balance_type": "مدين", "opening_balance": float(c_debt), "balance": float(c_debt)}
                tenant_data["clients"].append({"id": f"C{len(tenant_data['clients'])+1:03d}", "name": c_name.strip(), "acc_code": code, "phone": c_phone, "total_debt": float(c_debt), "paid": 0.0, "remaining": float(c_debt)})
                rebuild_tenant_accounting(tenant_data)
                st.rerun()
    if tenant_data["clients"]:
        st.dataframe(pd.DataFrame(tenant_data["clients"]), use_container_width=True)

elif menu == "🧑‍💼 إدارة الموظفين والعمولات":
    st.title("🧑‍💼 إدارة الموظفين والعمولات")
    with st.form("موظف_جديد"):
        e_name = st.text_input("اسم الموظف")
        e_email = st.text_input("البريد الإلكتروني")
        e_pass = st.text_input("كلمة المرور", value="123")
        if st.form_submit_button("حفظ الموظف"):
            if e_name.strip():
                tenant_data["employees"].append({"id": f"EMP{len(tenant_data['employees'])+1:02d}", "name": e_name.strip(), "email": e_email.strip(), "password": e_pass, "role": "مسؤول تحصيل", "comm_type": "مبلغ مقطوع", "comm_val": 1.0, "comm_pct": 0.0, "total_earned_comm": 0.0})
                st.rerun()
    if tenant_data["employees"]:
        st.dataframe(pd.DataFrame(tenant_data["employees"]), use_container_width=True)

elif menu == "🏦 الخزينة والبنك والشبكة":
    st.title("🏦 أرصدة الخزينة والبنك والشبكة")
    for code in ["1101001", "1102001", "1102002"]:
        acc = tenant_data["chart"].get(code)
        if acc:
            st.metric(f"{code} - {acc['name']}", f"{float(acc.get('balance', 0.0)):,.2f} {cur}")

elif menu == "💰 توزيع أرباح الشركاء":
    st.title("💰 الشركاء وتقرير توزيع الأرباح")
    with st.form("شريك_جديد"):
        p_name = st.text_input("اسم الشريك")
        p_share = st.number_input("نسبة توزيع الأرباح %", min_value=0.0, max_value=100.0, value=50.0)
        p_cap = st.number_input("رأس المال", min_value=0.0, value=0.0)
        if st.form_submit_button("حفظ الشريك"):
            if p_name.strip():
                tenant_data["partners"].append({"name": p_name.strip(), "share_pct": float(p_share), "capital": float(p_cap), "withdrawn": 0.0})
                st.rerun()
    if tenant_data["partners"]:
        st.dataframe(pd.DataFrame(tenant_data["partners"]), use_container_width=True)
        render_signature_block("المحاسب", "اعتماد الشركاء")

elif menu == "📈 التقارير المالية الختامية":
    st.title("📈 التقارير المالية الختامية")
    rev = sum(float(v.get("balance", 0.0)) for k, v in tenant_data["chart"].items() if k.startswith("4"))
    exp = sum(float(v.get("balance", 0.0)) for k, v in tenant_data["chart"].items() if k.startswith("5"))
    st.metric("صافي الربح / الخسارة", f"{rev - exp:,.2f} {cur}")
    render_signature_block("المحاسب", "المدير العام")

elif menu == "⚙️ إعدادات الشركة والشعار والروابط":
    st.title("⚙️ إعدادات الشركة والشعار")
    with st.form("company_settings_form"):
        new_name = st.text_input("اسم الشركة / المكتب", value=tenant_data["name"])
        new_logo_url = st.text_input("رابط الشعار (URL)", value=tenant_data["logo"])
        uploaded_logo = st.file_uploader("أو رفع ملف شعار جديد", type=["png", "jpg", "jpeg"])
        if st.form_submit_button("💾 حفظ"):
            tenant_data["name"] = new_name.strip() or tenant_data["name"]
            if uploaded_logo is not None:
                b64 = base64.b64encode(uploaded_logo.getvalue()).decode()
                tenant_data["logo"] = f"data:{uploaded_logo.type or 'image/png'};base64,{b64}"
            elif new_logo_url.strip():
                tenant_data["logo"] = new_logo_url.strip()
            st.rerun()
