import os, json, sqlite3, hashlib, secrets, hmac, csv, io
from datetime import datetime, date
from contextlib import contextmanager
import pandas as pd
import streamlit as st

APP = "نظام إدارة مكاتب التمويل والتحصيل"
DB_PATH = os.getenv("SADAD_DB_PATH", "sadad_finance.db")
INITIAL_ADMIN_PASSWORD = os.getenv("SADAD_INITIAL_ADMIN_PASSWORD", "")
CURRENCY = "ر.س"

st.set_page_config(page_title=APP, page_icon="🏦", layout="wide")
st.markdown("""<style>
@import url('https://fonts.googleapis.com/css2?family=Tajawal:wght@400;500;700;800&display=swap');
html, body, [class*="css"] {font-family:'Tajawal',sans-serif; direction:rtl; text-align:right}
[data-testid="stSidebar"] {direction:rtl}
.block-container {padding-top:1.3rem}
div[data-testid="stMetric"] {background:#f3f7fb;padding:12px;border-radius:10px;border-right:4px solid #1d5b79}
h1,h2,h3 {color:#12344a}
</style>""", unsafe_allow_html=True)

# -------------------------- Database --------------------------
@contextmanager
def db():
    con = sqlite3.connect(DB_PATH, timeout=30)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys=ON")
    con.execute("PRAGMA journal_mode=WAL")
    try:
        yield con
        con.commit()
    except:
        con.rollback()
        raise
    finally:
        con.close()

def pw_hash(password, salt=None):
    salt = salt or secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), 250000).hex()
    return salt + "$" + digest

def pw_verify(password, stored):
    try:
        salt, digest = stored.split("$", 1)
        return hmac.compare_digest(hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), 250000).hex(), digest)
    except Exception:
        return False

def init_db():
    with db() as c:
        c.executescript("""
        CREATE TABLE IF NOT EXISTS users(
          id INTEGER PRIMARY KEY, username TEXT UNIQUE NOT NULL, full_name TEXT NOT NULL,
          password_hash TEXT NOT NULL, role TEXT NOT NULL CHECK(role IN ('admin','accountant','employee','viewer')),
          active INTEGER NOT NULL DEFAULT 1, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);
        CREATE TABLE IF NOT EXISTS customers(
          id INTEGER PRIMARY KEY, code TEXT UNIQUE, name TEXT NOT NULL, national_id TEXT, phone TEXT,
          salary REAL NOT NULL DEFAULT 0, sector TEXT, employer TEXT, obligations REAL NOT NULL DEFAULT 0,
          installments REAL NOT NULL DEFAULT 0, debt REAL NOT NULL DEFAULT 0, notes TEXT,
          created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP, updated_at TEXT);
        CREATE TABLE IF NOT EXISTS partners(
          id INTEGER PRIMARY KEY, name TEXT NOT NULL, phone TEXT, share_pct REAL NOT NULL DEFAULT 0,
          active INTEGER NOT NULL DEFAULT 1, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);
        CREATE TABLE IF NOT EXISTS lenders(
          id INTEGER PRIMARY KEY, name TEXT NOT NULL, kind TEXT NOT NULL, active INTEGER NOT NULL DEFAULT 1,
          min_salary REAL NOT NULL DEFAULT 0, gov_dbr REAL NOT NULL DEFAULT 0.45,
          private_dbr REAL NOT NULL DEFAULT 0.3333, max_months INTEGER NOT NULL DEFAULT 60,
          annual_rate REAL NOT NULL DEFAULT 0, max_amount REAL NOT NULL DEFAULT 0, notes TEXT);
        CREATE TABLE IF NOT EXISTS customer_profits(
          id INTEGER PRIMARY KEY, customer_id INTEGER NOT NULL REFERENCES customers(id),
          reference TEXT, amount REAL NOT NULL, collected REAL NOT NULL DEFAULT 0,
          profit_date TEXT NOT NULL, notes TEXT, created_by TEXT, distributed INTEGER NOT NULL DEFAULT 0);
        CREATE TABLE IF NOT EXISTS distributions(
          id INTEGER PRIMARY KEY, profit_id INTEGER NOT NULL REFERENCES customer_profits(id),
          partner_id INTEGER NOT NULL REFERENCES partners(id), pct REAL NOT NULL,
          allocated REAL NOT NULL, paid REAL NOT NULL DEFAULT 0, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
          UNIQUE(profit_id,partner_id));
        CREATE TABLE IF NOT EXISTS accounts(
          code TEXT PRIMARY KEY, name TEXT NOT NULL, category TEXT NOT NULL,
          opening_debit REAL NOT NULL DEFAULT 0, opening_credit REAL NOT NULL DEFAULT 0);
        CREATE TABLE IF NOT EXISTS vouchers(
          id INTEGER PRIMARY KEY, voucher_no TEXT UNIQUE NOT NULL, kind TEXT NOT NULL,
          voucher_date TEXT NOT NULL, party TEXT NOT NULL, amount REAL NOT NULL,
          method TEXT NOT NULL, cash_account TEXT NOT NULL REFERENCES accounts(code),
          contra_account TEXT NOT NULL REFERENCES accounts(code), description TEXT,
          created_by TEXT, posted INTEGER NOT NULL DEFAULT 1, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);
        CREATE TABLE IF NOT EXISTS journal_entries(
          id INTEGER PRIMARY KEY, entry_no TEXT UNIQUE NOT NULL, entry_date TEXT NOT NULL,
          description TEXT, reference TEXT, created_by TEXT, posted INTEGER NOT NULL DEFAULT 1,
          created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);
        CREATE TABLE IF NOT EXISTS journal_lines(
          id INTEGER PRIMARY KEY, entry_id INTEGER NOT NULL REFERENCES journal_entries(id) ON DELETE CASCADE,
          account_code TEXT NOT NULL REFERENCES accounts(code), debit REAL NOT NULL DEFAULT 0,
          credit REAL NOT NULL DEFAULT 0, memo TEXT);
        CREATE TABLE IF NOT EXISTS expenses(
          id INTEGER PRIMARY KEY, expense_date TEXT NOT NULL, category TEXT NOT NULL,
          description TEXT, amount REAL NOT NULL, payment_account TEXT NOT NULL REFERENCES accounts(code),
          created_by TEXT, journal_entry_id INTEGER REFERENCES journal_entries(id));
        CREATE TABLE IF NOT EXISTS audit_log(
          id INTEGER PRIMARY KEY, username TEXT, action TEXT, item TEXT, details TEXT,
          created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);
        """)
        if c.execute("SELECT COUNT(*) n FROM users").fetchone()["n"] == 0:
            if not INITIAL_ADMIN_PASSWORD or len(INITIAL_ADMIN_PASSWORD) < 12:
                raise RuntimeError("اضبط SADAD_INITIAL_ADMIN_PASSWORD بكلمة مرور لا تقل عن 12 حرفاً قبل أول تشغيل.")
            c.execute("INSERT INTO users(username,full_name,password_hash,role) VALUES(?,?,?,?)",
                      ("admin","مدير النظام",pw_hash(INITIAL_ADMIN_PASSWORD),"admin"))
        defaults = [
          ("1101","الصندوق","asset"),("1102","البنك","asset"),("1103","الشبكة / نقاط البيع","asset"),
          ("1201","ذمم العملاء","asset"),("1202","أرباح مستحقة التحصيل","asset"),
          ("2101","مستحقات جهات تمويلية","liability"),("2201","مستحقات الشركاء","liability"),
          ("3100","رأس المال","equity"),("4101","إيرادات أتعاب وأرباح العملاء","revenue"),
          ("5101","مصروفات الرواتب والعمولات","expense"),("5102","مصروفات الإيجار والتشغيل","expense"),
          ("5103","مصروفات أخرى","expense")]
        for row in defaults:
            c.execute("INSERT OR IGNORE INTO accounts(code,name,category) VALUES(?,?,?)",row)
        lenders = [
          ("مصرف الراجحي","bank",4000,.45,.3333,60,4.25,2000000),
          ("البنك الأهلي السعودي","bank",5000,.45,.3333,60,4.45,2500000),
          ("بنك الرياض","bank",5000,.45,.3333,60,4.65,1500000),
          ("مصرف الإنماء","bank",4500,.45,.3333,60,4.40,2000000),
          ("إمكان","finance",4000,.45,.3333,60,7.90,250000),
          ("تمويل الأولى","finance",5000,.45,.3333,48,7.95,300000)]
        for x in lenders:
            c.execute("""INSERT OR IGNORE INTO lenders(name,kind,min_salary,gov_dbr,private_dbr,max_months,annual_rate,max_amount)
                         VALUES(?,?,?,?,?,?,?,?)""",x)

init_db()

def audit(action, item="", details=""):
    with db() as c:
        c.execute("INSERT INTO audit_log(username,action,item,details) VALUES(?,?,?,?)",
                  (st.session_state.get("username",""),action,item,details))

def qdf(sql, params=()):
    with db() as c:
        return pd.read_sql_query(sql,c,params=params)

def money(x): return f"{float(x or 0):,.2f} {CURRENCY}"

def next_code(prefix, table, col):
    with db() as c:
        n = c.execute(f"SELECT COUNT(*) n FROM {table}").fetchone()["n"] + 1
    return f"{prefix}-{n:05d}"

ROLES = {"admin":"الإدارة","accountant":"المحاسب","employee":"الموظف","viewer":"إدارة للاطلاع"}
def can_write():
    return st.session_state.get("role") in ("admin","accountant")
def is_admin():
    return st.session_state.get("role") == "admin"

# -------------------------- Login --------------------------
if "username" not in st.session_state:
    st.session_state.username = None
if not st.session_state.username:
    st.title("🏦 " + APP)
    st.caption("نظام سحابي • قاعدة بيانات دائمة على الخادم • صلاحيات مستخدمين • محاسبة مزدوجة القيد")
    with st.form("login"):
        u=st.text_input("اسم المستخدم")
        p=st.text_input("كلمة المرور",type="password")
        ok=st.form_submit_button("تسجيل الدخول",use_container_width=True)
    if ok:
        with db() as c:
            user=c.execute("SELECT * FROM users WHERE username=? AND active=1",(u.strip(),)).fetchone()
        if user and pw_verify(p,user["password_hash"]):
            st.session_state.username=user["username"]; st.session_state.role=user["role"]
            st.session_state.full_name=user["full_name"]; st.rerun()
        else: st.error("بيانات الدخول غير صحيحة أو الحساب موقوف")
    st.warning("الدخول الأولي: admin / ChangeMe@123 — غيّر كلمة المرور فور أول دخول من الإعدادات.")
    st.stop()

# -------------------------- Navigation --------------------------
with st.sidebar:
    st.markdown("## 🏦 مكتب التمويل")
    st.write(f"المستخدم: **{st.session_state.full_name}**")
    st.caption(ROLES[st.session_state.role])
    pages=["لوحة التحكم","العملاء","الأهلية التمويلية","البنوك وشركات التمويل","أرباح العملاء والشركاء",
           "سندات القبض والصرف","المصروفات","الصندوق والبنك والشبكة","دفتر الأستاذ وميزان المراجعة",
           "التقارير المالية","الموظفون والمستخدمون","الإعدادات والنسخ الاحتياطي","مساعد الذكاء الاصطناعي"]
    if st.session_state.role=="employee":
        pages=["لوحة التحكم","العملاء","الأهلية التمويلية"]
    if st.session_state.role=="viewer":
        pages=["لوحة التحكم","التقارير المالية","دفتر الأستاذ وميزان المراجعة"]
    page=st.radio("القائمة الرئيسية",pages)
    if st.button("تسجيل الخروج"):
        for k in ["username","role","full_name"]: st.session_state.pop(k,None)
        st.rerun()

st.title(page)

# -------------------------- Dashboard --------------------------
if page=="لوحة التحكم":
    customers=qdf("SELECT * FROM customers")
    with db() as c:
        rev=c.execute("SELECT COALESCE(SUM(amount),0) n FROM customer_profits").fetchone()["n"]
        collected=c.execute("SELECT COALESCE(SUM(collected),0) n FROM customer_profits").fetchone()["n"]
        cash=c.execute("""SELECT COALESCE(SUM(CASE WHEN v.kind='receipt' THEN v.amount ELSE -v.amount END),0) n
                          FROM vouchers v WHERE v.cash_account='1101'""").fetchone()["n"]
        bank=c.execute("""SELECT COALESCE(SUM(CASE WHEN v.kind='receipt' THEN v.amount ELSE -v.amount END),0) n
                          FROM vouchers v WHERE v.cash_account='1102'""").fetchone()["n"]
    a,b,d,e=st.columns(4)
    a.metric("عدد العملاء",len(customers)); b.metric("إجمالي الأرباح المسجلة",money(rev))
    d.metric("الأرباح المحصلة",money(collected)); e.metric("رصيد الصندوق والبنك",money(cash+bank))
    st.subheader("آخر العملاء")
    st.dataframe(qdf("SELECT code AS 'رقم العميل',name AS 'الاسم',phone AS 'الجوال',salary AS 'الراتب',debt AS 'الدين' FROM customers ORDER BY id DESC LIMIT 10"),use_container_width=True,hide_index=True)

# -------------------------- Customers --------------------------
elif page=="العملاء":
    if can_write():
        with st.expander("➕ إضافة عميل",expanded=True):
            with st.form("customer_add"):
                a,b,d=st.columns(3)
                name=a.text_input("اسم العميل *"); nid=b.text_input("رقم الهوية/الإقامة"); phone=d.text_input("رقم الجوال")
                a,b,d=st.columns(3)
                salary=a.number_input("الراتب الشهري",min_value=0.0); sector=b.selectbox("جهة العمل",["حكومي","خاص","متقاعد","عسكري","أخرى"])
                employer=d.text_input("اسم جهة العمل")
                a,b,d=st.columns(3)
                obligations=a.number_input("الالتزامات الشهرية",min_value=0.0); installments=b.number_input("الأقساط الحالية",min_value=0.0)
                debt=d.number_input("إجمالي الدين/المبلغ المطلوب",min_value=0.0)
                notes=st.text_area("ملاحظات")
                if st.form_submit_button("حفظ العميل") and name.strip():
                    with db() as c:
                        code=next_code("CUS","customers","id")
                        c.execute("""INSERT INTO customers(code,name,national_id,phone,salary,sector,employer,obligations,installments,debt,notes)
                                     VALUES(?,?,?,?,?,?,?,?,?,?,?)""",
                                  (code,name.strip(),nid,phone,salary,sector,employer,obligations,installments,debt,notes))
                    audit("إضافة عميل",code,name); st.success("تم حفظ العميل"); st.rerun()
    df=qdf("SELECT id,code AS 'الرقم',name AS 'اسم العميل',national_id AS 'الهوية',phone AS 'الجوال',salary AS 'الراتب',sector AS 'القطاع',employer AS 'جهة العمل',obligations AS 'الالتزامات',installments AS 'الأقساط',debt AS 'الدين',notes AS 'ملاحظات' FROM customers ORDER BY id DESC")
    st.dataframe(df.drop(columns=["id"]) if not df.empty else df,use_container_width=True,hide_index=True)
    if can_write() and not df.empty:
        ids=df["id"].tolist()
        selected=st.selectbox("اختر العميل للتعديل أو الحذف",ids,format_func=lambda x: f"{df.loc[df.id==x,'اسم العميل'].iloc[0]} — {df.loc[df.id==x,'الرقم'].iloc[0]}")
        with db() as c: rec=c.execute("SELECT * FROM customers WHERE id=?",(selected,)).fetchone()
        with st.form("customer_edit"):
            a,b,d=st.columns(3)
            nm=a.text_input("الاسم",rec["name"]); nid=b.text_input("الهوية",rec["national_id"] or ""); ph=d.text_input("الجوال",rec["phone"] or "")
            a,b,d=st.columns(3)
            sal=a.number_input("الراتب",min_value=0.0,value=float(rec["salary"])); sec=b.selectbox("القطاع",["حكومي","خاص","متقاعد","عسكري","أخرى"],index=["حكومي","خاص","متقاعد","عسكري","أخرى"].index(rec["sector"] or "أخرى")); emp=d.text_input("جهة العمل",rec["employer"] or "")
            a,b,d=st.columns(3)
            obl=a.number_input("الالتزامات",min_value=0.0,value=float(rec["obligations"])); ins=b.number_input("الأقساط",min_value=0.0,value=float(rec["installments"])); deb=d.number_input("الدين",min_value=0.0,value=float(rec["debt"]))
            note=st.text_area("ملاحظات",rec["notes"] or "")
            save=st.form_submit_button("حفظ التعديلات")
        x,y=st.columns(2)
        if save:
            with db() as c:
                c.execute("""UPDATE customers SET name=?,national_id=?,phone=?,salary=?,sector=?,employer=?,obligations=?,installments=?,debt=?,notes=?,updated_at=CURRENT_TIMESTAMP WHERE id=?""",
                          (nm,nid,ph,sal,sec,emp,obl,ins,deb,note,selected))
            audit("تعديل عميل",str(selected),nm); st.success("تم التعديل"); st.rerun()
        if y.button("🗑️ حذف العميل",type="secondary"):
            with db() as c:
                used=c.execute("SELECT COUNT(*) n FROM customer_profits WHERE customer_id=?",(selected,)).fetchone()["n"]
                if used: st.error("لا يمكن حذف عميل مرتبط بأرباح؛ يمكن تعديل بياناته بدلاً من ذلك.")
                else: c.execute("DELETE FROM customers WHERE id=?",(selected,)); audit("حذف عميل",str(selected)); st.rerun()

# -------------------------- Eligibility --------------------------
elif page=="الأهلية التمويلية":
    st.info("هذه حاسبة تقديرية قابلة للتعديل وليست موافقة ائتمانية. يجب تحديث نسب الاستقطاع والحدود من الجهة الممولة والتحقق من اللوائح السارية.")
    a,b,d=st.columns(3)
    salary=a.number_input("الراتب الشهري",min_value=0.0,value=8000.0)
    sector=b.selectbox("القطاع",["حكومي","خاص"])
    existing=d.number_input("إجمالي الالتزامات والأقساط",min_value=0.0)
    with db() as c: lenders=c.execute("SELECT * FROM lenders WHERE active=1 ORDER BY kind,name").fetchall()
    rows=[]
    for l in lenders:
        ratio=l["gov_dbr"] if sector=="حكومي" else l["private_dbr"]
        cap=max(0,salary*ratio-existing)
        rows.append({"الجهة":l["name"],"النوع":"بنك" if l["kind"]=="bank" else "شركة تمويل",
                     "الحد التقديري للقسط":round(cap,2),"الحد الأدنى للراتب":l["min_salary"],
                     "النتيجة":"مبدئي" if salary>=l["min_salary"] and cap>0 else "غير مستوفٍ مبدئياً",
                     "مدة المنتج (شهر)":l["max_months"],"معدل سنوي مدخل %":l["annual_rate"]})
    st.dataframe(pd.DataFrame(rows),use_container_width=True,hide_index=True)
    st.caption("لا تمثل نسب الاستقطاع أو معدلات الربح المعروضة عروضاً حالية أو قواعد رسمية ملزمة. أدخل بيانات كل منتج بعد التحقق منها.")

# -------------------------- Lenders --------------------------
elif page=="البنوك وشركات التمويل":
    if is_admin():
        with st.form("lender_add"):
            a,b,d=st.columns(3)
            name=a.text_input("اسم البنك/الشركة"); kind=b.selectbox("النوع",["bank","finance"],format_func=lambda x:"بنك" if x=="bank" else "شركة تمويل")
            minimum=d.number_input("الحد الأدنى للراتب",min_value=0.0)
            a,b,d=st.columns(3)
            gov=a.number_input("نسبة الاستقطاع حكومي",0.0,1.0,.45,step=.01); priv=b.number_input("نسبة الاستقطاع خاص",0.0,1.0,.3333,step=.01)
            months=d.number_input("المدة بالأشهر",1,120,60)
            a,b=st.columns(2); rate=a.number_input("معدل سنوي تقديري %",0.0,100.0,0.0); maxamt=b.number_input("الحد الأعلى للمبلغ",0.0)
            if st.form_submit_button("إضافة جهة") and name.strip():
                with db() as c:
                    c.execute("INSERT INTO lenders(name,kind,min_salary,gov_dbr,private_dbr,max_months,annual_rate,max_amount) VALUES(?,?,?,?,?,?,?,?)",
                              (name,kind,minimum,gov,priv,months,rate,maxamt))
                audit("إضافة جهة تمويل",name); st.rerun()
    st.dataframe(qdf("SELECT name AS 'الجهة',CASE kind WHEN 'bank' THEN 'بنك' ELSE 'شركة تمويل' END AS 'النوع',min_salary AS 'أدنى راتب',gov_dbr AS 'استقطاع حكومي',private_dbr AS 'استقطاع خاص',max_months AS 'المدة',annual_rate AS 'المعدل السنوي',max_amount AS 'الحد الأعلى',active AS 'نشط' FROM lenders"),use_container_width=True,hide_index=True)

# -------------------------- Customer profits & partners --------------------------
elif page=="أرباح العملاء والشركاء":
    t1,t2,t3=st.tabs(["تسجيل ربح عميل","الشركاء وتوزيع الأرباح","التقارير"])
    with t1:
        cust=qdf("SELECT id,name FROM customers ORDER BY name")
        if cust.empty: st.warning("أضف عميلاً أولاً.")
        elif can_write():
            with st.form("profit_add"):
                cid=st.selectbox("العميل",cust.id.tolist(),format_func=lambda x:cust.loc[cust.id==x,"name"].iloc[0])
                ref=st.text_input("مرجع العملية"); amt=st.number_input("الربح المتفق عليه",min_value=0.0); coll=st.number_input("المبلغ المحصل",min_value=0.0)
                pdate=st.date_input("التاريخ",date.today()); notes=st.text_input("ملاحظات")
                if st.form_submit_button("حفظ الربح") and amt>0 and coll<=amt:
                    with db() as c:
                        c.execute("INSERT INTO customer_profits(customer_id,reference,amount,collected,profit_date,notes,created_by) VALUES(?,?,?,?,?,?,?)",
                                  (cid,ref,amt,coll,pdate.isoformat(),notes,st.session_state.username))
                    audit("تسجيل ربح عميل",str(cid),str(amt)); st.success("تم الحفظ"); st.rerun()
    with t2:
        if is_admin():
            with st.form("partner_add"):
                a,b,d=st.columns(3); pn=a.text_input("اسم الشريك"); pm=b.text_input("الجوال"); pct=d.number_input("نسبة الربح %",0.0,100.0,0.0)
                if st.form_submit_button("إضافة شريك") and pn.strip():
                    with db() as c: c.execute("INSERT INTO partners(name,phone,share_pct) VALUES(?,?,?)",(pn,pm,pct))
                    audit("إضافة شريك",pn); st.rerun()
        st.dataframe(qdf("SELECT name AS 'الشريك',phone AS 'الجوال',share_pct AS 'النسبة %',active AS 'نشط' FROM partners"),use_container_width=True,hide_index=True)
        pending=qdf("""SELECT cp.id,cu.name,cp.amount,cp.collected,cp.distributed FROM customer_profits cp JOIN customers cu ON cu.id=cp.customer_id WHERE cp.distributed=0""")
        if can_write() and not pending.empty:
            pid=st.selectbox("ربح العميل للتوزيع",pending.id.tolist(),format_func=lambda x:f"{pending.loc[pending.id==x,'name'].iloc[0]} — {money(pending.loc[pending.id==x,'amount'].iloc[0])}")
            ps=qdf("SELECT id,name,share_pct FROM partners WHERE active=1")
            if not ps.empty:
                total=float(ps.share_pct.sum()); st.write(f"إجمالي نسب الشركاء: **{total:.2f}%**")
                if st.button("اعتماد التوزيع"):
                    if abs(total-100)>0.01: st.error("يجب أن يكون مجموع نسب الشركاء 100% قبل الاعتماد.")
                    else:
                        with db() as c:
                            profit=c.execute("SELECT * FROM customer_profits WHERE id=?",(pid,)).fetchone()
                            for _,p in ps.iterrows():
                                alloc=round(profit["amount"]*float(p.share_pct)/100,2)
                                c.execute("INSERT INTO distributions(profit_id,partner_id,pct,allocated) VALUES(?,?,?,?)",(pid,int(p.id),float(p.share_pct),alloc))
                            c.execute("UPDATE customer_profits SET distributed=1 WHERE id=?",(pid,))
                        audit("توزيع أرباح",str(pid)); st.success("تم توزيع الأرباح"); st.rerun()
    with t3:
        st.dataframe(qdf("""SELECT cp.id AS 'رقم',cu.name AS 'العميل',cp.reference AS 'المرجع',cp.amount AS 'الربح',cp.collected AS 'المحصل',cp.amount-cp.collected AS 'المتبقي',cp.profit_date AS 'التاريخ' FROM customer_profits cp JOIN customers cu ON cu.id=cp.customer_id ORDER BY cp.id DESC"""),use_container_width=True,hide_index=True)
        st.subheader("تفصيل مستحقات الشركاء")
        st.dataframe(qdf("""SELECT p.name AS 'الشريك',cu.name AS 'العميل',d.pct AS 'النسبة',d.allocated AS 'المستحق',d.paid AS 'المدفوع',d.allocated-d.paid AS 'المتبقي' FROM distributions d JOIN partners p ON p.id=d.partner_id JOIN customer_profits cp ON cp.id=d.profit_id JOIN customers cu ON cu.id=cp.customer_id"""),use_container_width=True,hide_index=True)

# -------------------------- Vouchers --------------------------
elif page=="سندات القبض والصرف":
    if can_write():
        with st.form("voucher"):
            kind=st.radio("نوع السند",["receipt","payment"],horizontal=True,format_func=lambda x:"قبض" if x=="receipt" else "صرف")
            a,b,d=st.columns(3); party=a.text_input("اسم الطرف"); amount=b.number_input("المبلغ",min_value=0.0); method=d.selectbox("وسيلة الدفع",["نقداً","تحويل بنكي","شبكة","شيك"])
            accounts=qdf("SELECT code,name FROM accounts WHERE code IN ('1101','1102','1103')")
            cash=a.selectbox("حساب النقدية",accounts.code.tolist(),format_func=lambda x:accounts.loc[accounts.code==x,"name"].iloc[0])
            contra_df=qdf("SELECT code,name FROM accounts WHERE code NOT IN ('1101','1102','1103')")
            contra=b.selectbox("الحساب المقابل",contra_df.code.tolist(),format_func=lambda x:f"{x} - {contra_df.loc[contra_df.code==x,'name'].iloc[0]}")
            vdate=d.date_input("تاريخ السند",date.today()); desc=st.text_input("البيان")
            if st.form_submit_button("حفظ وترحيل السند") and party.strip() and amount>0:
                no=next_code("RV" if kind=="receipt" else "PV","vouchers","id")
                with db() as c:
                    c.execute("""INSERT INTO vouchers(voucher_no,kind,voucher_date,party,amount,method,cash_account,contra_account,description,created_by)
                                 VALUES(?,?,?,?,?,?,?,?,?,?)""",(no,kind,vdate.isoformat(),party,amount,method,cash,contra,desc,st.session_state.username))
                    entry=f"JV-{no}"
                    c.execute("INSERT INTO journal_entries(entry_no,entry_date,description,reference,created_by) VALUES(?,?,?,?,?)",(entry,vdate.isoformat(),desc,no,st.session_state.username))
                    eid=c.execute("SELECT id FROM journal_entries WHERE entry_no=?",(entry,)).fetchone()["id"]
                    debit,credit=(cash,contra) if kind=="receipt" else (contra,cash)
                    c.execute("INSERT INTO journal_lines(entry_id,account_code,debit,credit,memo) VALUES(?,?,?,?,?)",(eid,debit,amount,0,desc))
                    c.execute("INSERT INTO journal_lines(entry_id,account_code,debit,credit,memo) VALUES(?,?,?,?,?)",(eid,credit,0,amount,desc))
                audit("ترحيل سند",no,party); st.success(f"تم ترحيل {no}"); st.rerun()
    st.dataframe(qdf("SELECT voucher_no AS 'رقم السند',voucher_date AS 'التاريخ',kind AS 'النوع',party AS 'الطرف',amount AS 'المبلغ',method AS 'الوسيلة',description AS 'البيان' FROM vouchers ORDER BY id DESC"),use_container_width=True,hide_index=True)

# -------------------------- Expenses --------------------------
elif page=="المصروفات":
    if can_write():
        with st.form("expense"):
            a,b,d=st.columns(3); cat=a.selectbox("التصنيف",["إيجار","رواتب","عمولات","اتصالات","رسوم حكومية","ضيافة","أخرى"]); amt=b.number_input("المبلغ",min_value=0.0); dt=d.date_input("التاريخ",date.today())
            desc=st.text_input("البيان"); acc=st.selectbox("طريقة الدفع",["1101","1102","1103"],format_func=lambda x:{"1101":"الصندوق","1102":"البنك","1103":"الشبكة"}[x])
            if st.form_submit_button("حفظ المصروف وترحيله") and amt>0:
                expense_account={"إيجار":"5102","رواتب":"5101","عمولات":"5101"}.get(cat,"5103")
                with db() as c:
                    no=f"JV-EXP-{datetime.now().strftime('%Y%m%d%H%M%S%f')}"
                    c.execute("INSERT INTO journal_entries(entry_no,entry_date,description,created_by) VALUES(?,?,?,?)",(no,dt.isoformat(),f"{cat}: {desc}",st.session_state.username))
                    eid=c.execute("SELECT id FROM journal_entries WHERE entry_no=?",(no,)).fetchone()["id"]
                    c.execute("INSERT INTO journal_lines(entry_id,account_code,debit,credit) VALUES(?,?,?,0)",(eid,expense_account,amt))
                    c.execute("INSERT INTO journal_lines(entry_id,account_code,debit,credit) VALUES(?,?,0,?)",(eid,acc,amt))
                    c.execute("INSERT INTO expenses(expense_date,category,description,amount,payment_account,created_by,journal_entry_id) VALUES(?,?,?,?,?,?,?)",(dt.isoformat(),cat,desc,amt,acc,st.session_state.username,eid))
                audit("مصروف مرحل",cat,str(amt)); st.success("تم الحفظ والترحيل"); st.rerun()
    st.dataframe(qdf("SELECT expense_date AS 'التاريخ',category AS 'التصنيف',description AS 'البيان',amount AS 'المبلغ',payment_account AS 'حساب الدفع' FROM expenses ORDER BY id DESC"),use_container_width=True,hide_index=True)

# -------------------------- Cash/bank --------------------------
elif page=="الصندوق والبنك والشبكة":
    st.dataframe(qdf("""SELECT a.code AS 'الكود',a.name AS 'الحساب',
      a.opening_debit-a.opening_credit+COALESCE(SUM(jl.debit-jl.credit),0) AS 'الرصيد'
      FROM accounts a LEFT JOIN journal_lines jl ON jl.account_code=a.code
      WHERE a.code IN ('1101','1102','1103') GROUP BY a.code,a.name"""),use_container_width=True,hide_index=True)
    st.caption("الأرصدة مشتقة من القيود اليومية المرحلة، ولا تُدخل يدوياً.")

# -------------------------- Ledger & Trial balance --------------------------
elif page=="دفتر الأستاذ وميزان المراجعة":
    with db() as c:
        accts=c.execute("SELECT * FROM accounts ORDER BY code").fetchall()
        rows=[]
        for a in accts:
            totals=c.execute("SELECT COALESCE(SUM(debit),0) d,COALESCE(SUM(credit),0) cr FROM journal_lines WHERE account_code=?",(a["code"],)).fetchone()
            debit=float(a["opening_debit"])+totals["d"]; credit=float(a["opening_credit"])+totals["cr"]
            rows.append({"الكود":a["code"],"الحساب":a["name"],"مدين":debit,"دائن":credit,"الرصيد":debit-credit})
    st.dataframe(pd.DataFrame(rows),use_container_width=True,hide_index=True)
    st.subheader("حركة حساب تفصيلية")
    codes=[x["code"] for x in accts]
    code=st.selectbox("الحساب",codes,format_func=lambda x:f"{x} - {next(a['name'] for a in accts if a['code']==x)}")
    st.dataframe(qdf("""SELECT je.entry_date AS 'التاريخ',je.entry_no AS 'القيد',je.description AS 'البيان',jl.debit AS 'مدين',jl.credit AS 'دائن'
                       FROM journal_lines jl JOIN journal_entries je ON je.id=jl.entry_id WHERE jl.account_code=? ORDER BY je.entry_date,je.id""",(code,)),use_container_width=True,hide_index=True)

# -------------------------- Reports --------------------------
elif page=="التقارير المالية":
    with db() as c:
        rev=c.execute("SELECT COALESCE(SUM(credit-debit),0) n FROM journal_lines jl JOIN accounts a ON a.code=jl.account_code WHERE a.category='revenue'").fetchone()["n"]
        exp=c.execute("SELECT COALESCE(SUM(debit-credit),0) n FROM journal_lines jl JOIN accounts a ON a.code=jl.account_code WHERE a.category='expense'").fetchone()["n"]
    a,b,d=st.columns(3); a.metric("الإيرادات",money(rev)); b.metric("المصروفات",money(exp)); d.metric("صافي الربح",money(rev-exp))
    st.subheader("قائمة الدخل")
    st.write({"الإيرادات":money(rev),"المصروفات":money(exp),"صافي الربح":money(rev-exp)})
    st.subheader("المركز المالي - أرصدة الأستاذ")
    st.dataframe(qdf("""SELECT a.code AS 'الكود',a.name AS 'الحساب',a.category AS 'التصنيف',
      a.opening_debit-a.opening_credit+COALESCE(SUM(j.debit-j.credit),0) AS 'الرصيد'
      FROM accounts a LEFT JOIN journal_lines j ON j.account_code=a.code GROUP BY a.code,a.name,a.category ORDER BY a.code"""),use_container_width=True,hide_index=True)
    if st.button("تصدير ميزان المراجعة CSV"):
        st.download_button("تنزيل CSV",qdf("SELECT * FROM accounts").to_csv(index=False).encode("utf-8-sig"),"accounts.csv","text/csv")

# -------------------------- Users --------------------------
elif page=="الموظفون والمستخدمون":
    if not is_admin(): st.error("هذه الشاشة للإدارة فقط.")
    else:
        with st.form("user_add"):
            a,b,d=st.columns(3); username=a.text_input("اسم المستخدم"); fullname=b.text_input("الاسم الكامل"); role=d.selectbox("الصلاحية",list(ROLES),format_func=lambda x:ROLES[x])
            a,b=st.columns(2); password=a.text_input("كلمة المرور المؤقتة",type="password"); active=b.checkbox("الحساب نشط",True)
            if st.form_submit_button("إنشاء مستخدم") and username.strip() and password:
                with db() as c:
                    try: c.execute("INSERT INTO users(username,full_name,password_hash,role,active) VALUES(?,?,?,?,?)",(username,fullname,pw_hash(password),role,int(active)))
                    except sqlite3.IntegrityError: st.error("اسم المستخدم مستخدم مسبقاً")
                    else: audit("إنشاء مستخدم",username,role); st.success("تم إنشاء المستخدم")
        st.dataframe(qdf("SELECT username AS 'المستخدم',full_name AS 'الاسم',role AS 'الصلاحية',active AS 'نشط' FROM users"),use_container_width=True,hide_index=True)

# -------------------------- Settings --------------------------
elif page=="الإعدادات والنسخ الاحتياطي":
    st.subheader("تغيير كلمة المرور")
    with st.form("change_pw"):
        old=st.text_input("كلمة المرور الحالية",type="password"); new=st.text_input("كلمة المرور الجديدة",type="password"); confirm=st.text_input("تأكيد كلمة المرور",type="password")
        if st.form_submit_button("تغيير كلمة المرور"):
            with db() as c: rec=c.execute("SELECT password_hash FROM users WHERE username=?",(st.session_state.username,)).fetchone()
            if not pw_verify(old,rec["password_hash"]): st.error("كلمة المرور الحالية غير صحيحة")
            elif len(new)<10 or new!=confirm: st.error("اجعلها 10 أحرف على الأقل وتأكد من التطابق")
            else:
                with db() as c: c.execute("UPDATE users SET password_hash=? WHERE username=?",(pw_hash(new),st.session_state.username))
                st.success("تم تغيير كلمة المرور")
    st.subheader("النسخ الاحتياطي")
    if st.button("إنشاء نسخة احتياطية لقاعدة البيانات"):
        with open(DB_PATH,"rb") as f: data=f.read()
        st.download_button("تنزيل نسخة SQLite",data,f"sadad_backup_{date.today()}.db","application/octet-stream")
    st.warning("احفظ النسخ الاحتياطية في مكان آمن ومشفّر، ولا ترسل قاعدة البيانات عبر قنوات عامة.")
    if is_admin():
        st.subheader("سجل التدقيق")
        st.dataframe(qdf("SELECT created_at AS 'التاريخ',username AS 'المستخدم',action AS 'العملية',item AS 'المرجع',details AS 'التفاصيل' FROM audit_log ORDER BY id DESC LIMIT 300"),use_container_width=True,hide_index=True)

# -------------------------- AI assistant --------------------------
elif page=="مساعد الذكاء الاصطناعي":
    st.info("يعمل عند إضافة مفتاح OpenAI API في متغير البيئة OPENAI_API_KEY. لا ترسل بيانات الهوية أو الحسابات البنكية أو المستندات الحساسة إلى المساعد.")
    question=st.text_area("اكتب سؤالك المحاسبي أو الإداري")
    if st.button("إرسال للمساعد") and question.strip():
        key=os.getenv("OPENAI_API_KEY")
        if not key: st.error("لم يتم إعداد OPENAI_API_KEY على الخادم.")
        else:
            try:
                from openai import OpenAI
                client=OpenAI(api_key=key)
                response=client.responses.create(
                    model=os.getenv("OPENAI_MODEL","gpt-4.1-mini"),
                    instructions="أنت مساعد محاسبي وإداري لمكتب تمويل في السعودية. قدم شرحاً عاماً، ولا تدّع اعتماد أهلية تمويلية أو فتوى نظامية. اطلب التحقق من اللوائح والجهات الرسمية عند الحاجة. لا تخترع بيانات.",
                    input=question)
                st.markdown(response.output_text)
            except Exception as ex: st.error(f"تعذر الاتصال بالمساعد: {ex}")

st.caption("نسخة تأسيسية قابلة للتطوير. يجب إجراء اختبار محاسبي وأمني ونسخ احتياطي قبل استخدامها في الإنتاج.")
