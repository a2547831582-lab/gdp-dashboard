import os
import sqlite3
from datetime import date
import pandas as pd
import streamlit as st

st.set_page_config(page_title="مكتب وسام نظم التميز للخدمات العامة", page_icon="🏛️", layout="wide")

DB_PATH = os.environ.get("WISSAM_DB_PATH", "/tmp/wissam_services_only.db")
CURRENCY = "ر.س"
PAYMENT_AR = {"cash": "كاش", "transfer": "تحويل بنكي", "pos": "شبكة", "credit": "آجل"}
DR_BY_PAY = {"cash": "1101", "transfer": "1102", "pos": "1103", "credit": "1201"}

COA_SERVICES = [
    ("1101", "الصندوق الرئيسي", "أصول", "مدين", 0.0),
    ("1102", "البنك الرئيسي", "أصول", "مدين", 0.0),
    ("1103", "الشبكة / نقاط البيع", "أصول", "مدين", 0.0),
    ("1201", "ذمم العملاء", "أصول", "مدين", 0.0),
    ("2102", "مستحقات المعقبين", "خصوم", "دائن", 0.0),
    ("2103", "مستحقات نسبة الموظف", "خصوم", "دائن", 0.0),
    ("4101", "إيرادات الخدمات", "إيرادات", "دائن", 0.0),
    ("5101", "مصروفات رواتب وعمولات", "مصروفات", "مدين", 0.0),
    ("5102", "مصروفات تشغيل وإيجار", "مصروفات", "مدين", 0.0),
    ("5103", "خصم / مصروف التعقيب", "مصروفات", "مدين", 0.0),
]

SERVICES_SEED = [
    ("أُجور / أذر", "أُجور / أذر", 350.0),
    ("إقامة عامل", "جوازات", 650.0),
    ("نقل كفالة", "قوى / عمالة", 1200.0),
    ("سجل تجاري", "تجارة", 500.0),
]


@st.cache_resource
def get_conn(path: str) -> sqlite3.Connection:
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    conn = sqlite3.connect(path, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn


def init_services_db(conn: sqlite3.Connection) -> None:
    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS accounts (
            code TEXT PRIMARY KEY, name TEXT NOT NULL, acc_type TEXT NOT NULL,
            bal_type TEXT NOT NULL, opening_bal REAL NOT NULL DEFAULT 0.0
        );
        CREATE TABLE IF NOT EXISTS service_items (
            id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT UNIQUE NOT NULL,
            category TEXT NOT NULL, default_price REAL NOT NULL DEFAULT 0.0
        );
        CREATE TABLE IF NOT EXISTS sales_invoices (
            id INTEGER PRIMARY KEY AUTOINCREMENT, invoice_no TEXT UNIQUE NOT NULL,
            inv_date TEXT NOT NULL, customer_name TEXT NOT NULL, employee_name TEXT NOT NULL,
            service_name TEXT NOT NULL, agent_name TEXT DEFAULT '', agent_phone TEXT DEFAULT '',
            payment_type TEXT NOT NULL, gross_amount REAL NOT NULL, follow_up_deduction REAL NOT NULL,
            net_amount REAL NOT NULL, emp_pct REAL NOT NULL DEFAULT 40.0,
            emp_commission REAL NOT NULL, emp_withdrawn REAL NOT NULL DEFAULT 0.0
        );
        CREATE TABLE IF NOT EXISTS journal_entries (
            id INTEGER PRIMARY KEY AUTOINCREMENT, jv_no TEXT UNIQUE NOT NULL,
            j_date TEXT NOT NULL, debit_code TEXT NOT NULL, credit_code TEXT NOT NULL,
            amount REAL NOT NULL, description TEXT DEFAULT '', source_invoice_id INTEGER
        );
        """
    )
    if conn.execute("SELECT COUNT(*) FROM accounts").fetchone()[0] == 0:
        conn.executemany("INSERT INTO accounts VALUES (?,?,?,?,?)", COA_SERVICES)
    if conn.execute("SELECT COUNT(*) FROM service_items").fetchone()[0] == 0:
        conn.executemany("INSERT INTO service_items (name,category,default_price) VALUES (?,?,?)", SERVICES_SEED)
    conn.commit()


def sync_invoice_entries(conn: sqlite3.Connection, inv_id: int) -> None:
    inv = conn.execute("SELECT * FROM sales_invoices WHERE id=?", (inv_id,)).fetchone()
    if not inv:
        return
    conn.execute("DELETE FROM journal_entries WHERE source_invoice_id=?", (inv_id,))
    dr_pay = DR_BY_PAY.get(inv["payment_type"], "1101")
    net_amt = float(inv["net_amount"])
    ded_amt = float(inv["follow_up_deduction"])
    emp_comm = float(inv["emp_commission"])
    rows = [
        (f"قيد-{inv['invoice_no']}", inv["inv_date"], dr_pay, "4101", net_amt, f"فاتورة {inv['invoice_no']} ({PAYMENT_AR[inv['payment_type']]}) - {inv['service_name']}", inv_id),
    ]
    if ded_amt > 0:
        rows.append((f"قيد-تعقيب-{inv['invoice_no']}", inv["inv_date"], "5103", "2102", ded_amt, f"خصم تعقيب فاتورة {inv['invoice_no']} - {inv['agent_name']}", inv_id))
    if emp_comm > 0:
        rows.append((f"قيد-نسبة-{inv['invoice_no']}", inv["inv_date"], "5101", "2103", emp_comm, f"نسبة موظف ({inv['employee_name']} {inv['emp_pct']}%) فاتورة {inv['invoice_no']}", inv_id))
    conn.executemany("INSERT INTO journal_entries (jv_no,j_date,debit_code,credit_code,amount,description,source_invoice_id) VALUES (?,?,?,?,?,?,?)", rows)


def compute_balances(conn: sqlite3.Connection) -> dict[str, float]:
    bals = {r["code"]: float(r["opening_bal"]) for r in conn.execute("SELECT code, opening_bal FROM accounts")}
    btype = {r["code"]: r["bal_type"] for r in conn.execute("SELECT code, bal_type FROM accounts")}
    for j in conn.execute("SELECT debit_code, credit_code, amount FROM journal_entries"):
        amt = float(j["amount"])
        if j["debit_code"] in bals:
            bals[j["debit_code"]] += amt if btype.get(j["debit_code"]) == "مدين" else -amt
        if j["credit_code"] in bals:
            bals[j["credit_code"]] += amt if btype.get(j["credit_code"]) == "دائن" else -amt
    return bals


st.markdown(
    """
    <style>
        html, body, [class*="css"] { direction: rtl; text-align: right; }
        .stApp { background: linear-gradient(180deg, #F5F3FF 0%, #EDE9FE 60%, #E6E0FA 100%); }
        [data-testid="stSidebar"] { background: linear-gradient(180deg, #3B0764 0%, #4C1D95 55%, #5B21B6 100%); }
        [data-testid="stSidebar"] .stButton > button { background: #FFFFFF !important; color: #2E1065 !important; font-weight: 800 !important; }
        .hdr { background: #FFFFFF; color: #2E1065; padding: 12px 18px; border-radius: 12px; border-right: 6px solid #6D28D9; margin-bottom: 12px; }
    </style>
    """,
    unsafe_allow_html=True,
)

conn = get_conn(DB_PATH)
init_services_db(conn)
st.session_state.setdefault("svc_name", "أُجور / أذر")
st.session_state.setdefault("svc_price", 350.0)

with st.sidebar:
    st.markdown("### مكتب وسام نظم التميز")
    page = st.radio("القائمة", ["فاتورة مبيعات", "لوحة التحكم", "القيود اليومية", "شجرة الحسابات"])

st.markdown(f'<div class="hdr"><h3>{page}</h3></div>', unsafe_allow_html=True)
bals = compute_balances(conn)

if page == "لوحة التحكم":
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("الصندوق (1101)", f"{bals.get('1101', 0):,.2f} {CURRENCY}")
    c2.metric("البنك (1102)", f"{bals.get('1102', 0):,.2f} {CURRENCY}")
    c3.metric("الشبكة (1103)", f"{bals.get('1103', 0):,.2f} {CURRENCY}")
    c4.metric("ذمم العملاء (1201)", f"{bals.get('1201', 0):,.2f} {CURRENCY}")

elif page == "فاتورة مبيعات":
    items = conn.execute("SELECT * FROM service_items ORDER BY id").fetchall()
    cols = st.columns(4)
    for i, it in enumerate(items):
        with cols[i % 4]:
            st.markdown(f"**{it['name']}** — {it['default_price']:,.2f} {CURRENCY}")
            if st.button("اختيار", key=f"sel_{it['id']}", use_container_width=True):
                st.session_state.svc_name = it["name"]
                st.session_state.svc_price = float(it["default_price"])
                st.rerun()

    with st.expander("إدارة الخدمات (إضافة / تعديل / حذف)"):
        with st.form("add_svc", clear_on_submit=True):
            a1, a2, a3 = st.columns(3)
            n = a1.text_input("اسم الخدمة")
            cat = a2.selectbox("التصنيف", ["أُجور / أذر", "جوازات", "قوى / عمالة", "تجارة", "عام"])
            pr = a3.number_input("السعر", min_value=0.0, step=50.0)
            if st.form_submit_button("إضافة") and n.strip():
                conn.execute("INSERT OR IGNORE INTO service_items (name,category,default_price) VALUES (?,?,?)", (n.strip(), cat, float(pr)))
                conn.commit()
                st.rerun()
        df_it = pd.read_sql_query("SELECT id, name AS الخدمة, category AS التصنيف, default_price AS السعر FROM service_items", conn)
        st.dataframe(df_it, use_container_width=True)
        if not df_it.empty:
            del_id = st.selectbox("حذف خدمة", df_it["id"].tolist())
            if st.button("تأكيد الحذف"):
                conn.execute("DELETE FROM service_items WHERE id=?", (int(del_id),))
                conn.commit()
                st.rerun()

    with st.form("create_inv", clear_on_submit=True):
        c1, c2, c3, c4 = st.columns(4)
        inv_no = c1.text_input("رقم الفاتورة", value=f"INV-{conn.execute('SELECT COALESCE(MAX(id),0)+1 FROM sales_invoices').fetchone()[0]:04d}")
        inv_date = c2.date_input("التاريخ", value=date.today())
        cust = c3.text_input("العميل")
        pay = c4.selectbox("نوع الدفع", ["cash", "transfer", "pos", "credit"], format_func=lambda k: PAYMENT_AR[k])
        c5, c6, c7, c8 = st.columns(4)
        svc = c5.text_input("الخدمة", value=st.session_state.svc_name)
        emp = c6.text_input("الموظف", value="موظف المبيعات")
        ag_name = c7.text_input("اسم المعقب")
        ag_phone = c8.text_input("جوال المعقب")
        c9, c10, c11 = st.columns(3)
        gross = c9.number_input("الإجمالي", min_value=0.0, value=float(st.session_state.svc_price), step=50.0)
        ded = c10.number_input("خصم التعقيب (اختياري)", min_value=0.0, value=0.0, step=50.0)
        pct = c11.number_input("نسبة الموظف %", min_value=0.0, max_value=100.0, value=40.0, step=1.0)
        if st.form_submit_button("حفظ وترحيل الفاتورة", use_container_width=True) and cust.strip() and gross > 0 and ded <= gross:
            net = round(float(gross) - float(ded), 2)
            comm = round(net * (float(pct) / 100.0), 2)
            cur = conn.execute(
                "INSERT INTO sales_invoices (invoice_no,inv_date,customer_name,employee_name,service_name,agent_name,agent_phone,payment_type,gross_amount,follow_up_deduction,net_amount,emp_pct,emp_commission) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (inv_no.strip(), inv_date.isoformat(), cust.strip(), emp.strip(), svc.strip(), ag_name.strip(), ag_phone.strip(), pay, float(gross), float(ded), net, float(pct), comm),
            )
            sync_invoice_entries(conn, int(cur.lastrowid))
            conn.commit()
            st.rerun()

    df_inv = pd.read_sql_query("SELECT * FROM sales_invoices ORDER BY id DESC", conn)
    if not df_inv.empty:
        df_inv["المتبقي"] = (df_inv["emp_commission"] - df_inv["emp_withdrawn"]).round(2)
        st.dataframe(df_inv, use_container_width=True)
        sel = st.selectbox("تعديل نسبة أو سحب للموظف (رقم الفاتورة)", df_inv["id"].tolist(), format_func=lambda i: df_inv.loc[df_inv["id"] == i, "invoice_no"].iloc[0])
        row = df_inv[df_inv["id"] == sel].iloc[0]
        rem = max(0.0, float(row["emp_commission"]) - float(row["emp_withdrawn"]))
        col_a, col_b = st.columns(2)
        with col_a:
            new_pct = st.number_input("تعديل النسبة %", min_value=0.0, max_value=100.0, value=float(row["emp_pct"]), step=1.0)
            if st.button("تحديث النسبة"):
                new_comm = round(float(row["net_amount"]) * (float(new_pct) / 100.0), 2)
                conn.execute("UPDATE sales_invoices SET emp_pct=?, emp_commission=? WHERE id=?", (float(new_pct), new_comm, int(sel)))
                sync_invoice_entries(conn, int(sel))
                conn.commit()
                st.rerun()
        with col_b:
            wd = st.number_input("سحب جزئي أو كامل", min_value=0.0, max_value=rem, value=rem, step=50.0)
            acc = st.selectbox("حساب الصرف", ["1101", "1102", "1103"])
            if st.button("تنفيذ السحب") and wd > 0:
                conn.execute("UPDATE sales_invoices SET emp_withdrawn=emp_withdrawn+? WHERE id=?", (float(wd), int(sel)))
                conn.execute("INSERT INTO journal_entries (jv_no,j_date,debit_code,credit_code,amount,description,source_invoice_id) VALUES (?,?,?,?,?,?,?)", (f"سحب-{row['invoice_no']}-{int(wd)}", date.today().isoformat(), "2103", acc, float(wd), f"سحب نسبة {row['employee_name']}", int(sel)))
                conn.commit()
                st.rerun()

elif page == "القيود اليومية":
    st.dataframe(pd.read_sql_query("SELECT jv_no, j_date, debit_code, credit_code, amount, description FROM journal_entries ORDER BY id DESC", conn), use_container_width=True)

elif page == "شجرة الحسابات":
    df_a = pd.read_sql_query("SELECT code, name, acc_type, bal_type FROM accounts ORDER BY code", conn)
    df_a["الرصيد"] = df_a["code"].map(lambda c: round(bals.get(c, 0.0), 2))
    st.dataframe(df_a, use_container_width=True)
