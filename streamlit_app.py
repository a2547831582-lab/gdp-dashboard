import base64
import hashlib
import hmac
import html
import os
import re
import secrets
import sqlite3
import urllib.parse
from datetime import date, datetime

import pandas as pd
import streamlit as st
import streamlit.components.v1 as components

st.set_page_config(
    page_title="مكتب ضمان السداد لتحصيل الديون",
    page_icon="🏛️",
    layout="wide",
    initial_sidebar_state="expanded",
)

DB_PATH = os.environ.get("SADAD_DB_PATH", "/tmp/sadad_guarantee_zero.db")
CURRENCY = "ر.س"

KIND_AR = {"receipt": "سند قبض", "payment": "سند صرف"}
STATUS_AR = {"Draft": "مسودة", "Posted": "مرحّل", "Cancelled": "ملغي"}
PROVIDER_KIND_AR = {"bank": "بنك", "finance": "شركة تمويل"}

CORE_ACCOUNT_CODES = {
    "1101", "1102", "1103", "1201",
    "2101", "3100", "3200", "4101",
    "5101", "5102",
}

DEFAULT_PARTNERS_SEED = [
    ("متلع سميليل سعود الميزاني المطيري", "", 33.33, 50000.0, 0.0),
    ("سامي علي سويد البديري المطيري", "", 33.33, 50000.0, 0.0),
    ("عبد الله حمد عبد العالي الجش المطيري", "", 33.34, 50000.0, 0.0),
]

BANKS_SEED = [
    ("مصرف الراجحي", "التمويل الشخصي", 0.45, 0.3333, 4000.0, 4.25, 60, 1.0, 5000.0, 2000000.0),
    ("البنك الأهلي السعودي (SNB)", "التمويل الشخصي المرابح", 0.45, 0.3333, 5000.0, 4.45, 60, 1.0, 5000.0, 2500000.0),
    ("بنك الرياض", "التمويل الشخصي", 0.45, 0.3333, 5000.0, 4.65, 60, 1.0, 5000.0, 1500000.0),
    ("البنك السعودي الفرنسي", "التمويل الشخصي", 0.45, 0.3333, 6000.0, 4.75, 60, 1.0, 5000.0, 1500000.0),
    ("البنك السعودي الأول (SAB)", "التمويل الشخصي", 0.45, 0.3333, 5500.0, 4.60, 60, 1.0, 5000.0, 2500000.0),
    ("مصرف الإنماء", "التمويل الشخصي", 0.45, 0.3333, 4500.0, 4.40, 60, 1.0, 5000.0, 2500000.0),
    ("بنك البلاد", "التمويل الشخصي", 0.45, 0.3333, 4500.0, 4.35, 60, 1.0, 5000.0, 1500000.0),
    ("البنك العربي الوطني", "التمويل الشخصي", 0.45, 0.3333, 5000.0, 4.70, 60, 1.0, 5000.0, 1500000.0),
    ("بنك الجزيرة", "التمويل الشخصي", 0.45, 0.3333, 4500.0, 4.55, 60, 1.0, 5000.0, 1500000.0),
]

FINANCE_SEED = [
    ("إمكان (Emkan)", "التمويل الشخصي الفوري", 0.45, 0.3333, 4000.0, 7.90, 60, 1.0, 5000.0, 2500000.0),
    ("جيني (Jeeny)", "تمويل شخصي مرن", 0.45, 0.3333, 4000.0, 8.40, 48, 1.0, 5000.0, 1500000.0),
    ("تمويل الأولى", "التورق الشخصي", 0.45, 0.3333, 5000.0, 7.95, 48, 1.0, 5000.0, 3000000.0),
    ("سلفة للتمويل", "تمويل ميسر", 0.45, 0.3333, 4000.0, 8.90, 36, 1.0, 5000.0, 100000.0),
]

COA_SEED = [
    ("1101", "الصندوق الرئيسي", "أصول", "مدين", 0.0),
    ("1102", "البنك الرئيسي", "أصول", "مدين", 0.0),
    ("1103", "الشبكة / نقاط البيع", "أصول", "مدين", 0.0),
    ("1201", "ذمم العملاء", "أصول", "مدين", 0.0),
    ("2101", "التزامات وجهات تمويلية", "خصوم", "دائن", 0.0),
    ("3100", "رأس المال", "حقوق ملكية", "دائن", 0.0),
    ("3200", "مسحوبات الشركاء", "حقوق ملكية", "مدين", 0.0),
    ("4101", "إيرادات التحصيل والتسوية", "إيرادات", "دائن", 0.0),
    ("5101", "مصروفات رواتب وعمولات", "مصروفات", "مدين", 0.0),
    ("5102", "مصروفات تشغيل وإيجار", "مصروفات", "مدين", 0.0),
]

NAV = [
    ("dashboard", "📊 لوحة التحكم"),
    ("customers", "👥 العملاء"),
    ("eligibility", "🧮 كشف أهلية التمويل"),
    ("providers", "🏦 البنوك وشركات التمويل"),
    ("vouchers", "🧾 السندات ومراجعتها"),
    ("treasury", "💳 الصندوق والبنك والشبكة"),
    ("journals", "📒 القيود اليومية"),
    ("accounts", "🌳 شجرة الحسابات"),
    ("reports", "📑 التقارير المالية"),
    ("partners", "🤝 الشركاء وتقرير الأرباح"),
    ("settings", "⚙️ الإعدادات ورابط الإدارة"),
]
NAV_LABELS = dict(NAV)


def hash_pw(pw: str, salt: str | None = None) -> str:
    salt = salt or secrets.token_hex(8)
    dk = hashlib.pbkdf2_hmac("sha256", pw.encode("utf-8"), salt.encode("utf-8"), 150_000)
    return f"{salt}${dk.hex()}"


def verify_pw(pw: str, stored: str) -> bool:
    if "$" not in stored:
        return hmac.compare_digest(pw, stored)
    salt, digest = stored.split("$", 1)
    cand = hashlib.pbkdf2_hmac("sha256", pw.encode("utf-8"), salt.encode("utf-8"), 150_000).hex()
    return hmac.compare_digest(cand, digest)


def normalize_sa_phone(phone: str) -> str:
    digits = re.sub(r"\D+", "", str(phone or ""))
    if not digits:
        return ""
    if digits.startswith("00966"):
        digits = digits[2:]
    elif digits.startswith("05") and len(digits) == 10:
        digits = "966" + digits[1:]
    elif digits.startswith("5") and len(digits) == 9:
        digits = "966" + digits
    return digits


def build_whatsapp_url(phone: str, text: str) -> str:
    clean = normalize_sa_phone(phone)
    encoded_text = urllib.parse.quote(text, safe="")
    if clean:
        return f"https://wa.me/{clean}?text={encoded_text}"
    return f"https://wa.me/?text={encoded_text}"


def get_logo_data_uri(org_row: sqlite3.Row) -> str:
    try:
        b64 = (org_row["logo_base64"] or "").strip()
    except (KeyError, IndexError):
        b64 = ""
    if not b64:
        return ""
    if b64.startswith("data:image/"):
        return b64
    return f"data:image/png;base64,{b64}"


@st.cache_resource
def get_conn(db_path: str) -> sqlite3.Connection:
    os.makedirs(os.path.dirname(db_path) or ".", exist_ok=True)
    conn = sqlite3.connect(db_path, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn


def ensure_partner_accounts(conn: sqlite3.Connection, partner_id: int, partner_name: str) -> tuple[str, str]:
    row = conn.execute(
        "SELECT capital_acc_code, draw_acc_code FROM partners WHERE id = ?",
        (int(partner_id),),
    ).fetchone()
    old_cap = row["capital_acc_code"] if row else None
    old_draw = row["draw_acc_code"] if row else None

    cap_code = old_cap if old_cap and str(old_cap) != "3100" else f"31{int(partner_id):02d}"
    draw_code = old_draw if old_draw and str(old_draw) != "3200" else f"32{int(partner_id):02d}"

    clean_name = str(partner_name).strip()
    cap_name = f"رأس مال الشريك - {clean_name}"
    draw_name = f"مسحوبات الشريك - {clean_name}"

    if conn.execute("SELECT code FROM accounts WHERE code = ?", (cap_code,)).fetchone():
        conn.execute("UPDATE accounts SET name=?, acc_type='حقوق ملكية', bal_type='دائن' WHERE code=?", (cap_name, cap_code))
    else:
        conn.execute(
            "INSERT INTO accounts (code, name, acc_type, bal_type, opening_bal) VALUES (?, ?, 'حقوق ملكية', 'دائن', 0.0)",
            (cap_code, cap_name),
        )

    if conn.execute("SELECT code FROM accounts WHERE code = ?", (draw_code,)).fetchone():
        conn.execute("UPDATE accounts SET name=?, acc_type='حقوق ملكية', bal_type='مدين' WHERE code=?", (draw_name, draw_code))
    else:
        conn.execute(
            "INSERT INTO accounts (code, name, acc_type, bal_type, opening_bal) VALUES (?, ?, 'حقوق ملكية', 'مدين', 0.0)",
            (draw_code, draw_name),
        )

    conn.execute(
        "UPDATE partners SET capital_acc_code = ?, draw_acc_code = ? WHERE id = ?",
        (cap_code, draw_code, int(partner_id)),
    )
    return cap_code, draw_code


def sync_partner_capital_journal(
    conn: sqlite3.Connection,
    partner_id: int,
    debit_acc_code: str = "1102",
    username: str = "system",
) -> None:
    p = conn.execute("SELECT * FROM partners WHERE id = ?", (int(partner_id),)).fetchone()
    if not p:
        return
    cap = float(p["capital"] or 0.0)
    cap_acc, _ = ensure_partner_accounts(conn, int(partner_id), str(p["name"]))
    existing = conn.execute(
        "SELECT id, debit_code FROM journal_entries WHERE source_partner_id = ? AND source_type = 'partner_capital' ORDER BY id ASC LIMIT 1",
        (int(partner_id),),
    ).fetchone()
    jv_no = f"قيد-شريك-{int(partner_id):03d}"
    desc = f"إثبات رأس مال الشريك: {p['name']}"
    dr_code = str(debit_acc_code or (existing["debit_code"] if existing else "") or "1102").strip()

    if cap > 0:
        if existing:
            conn.execute(
                """UPDATE journal_entries
                   SET jv_no=?, debit_code=?, credit_code=?, amount=?, description=?, status='Posted'
                   WHERE id=?""",
                (jv_no, dr_code, cap_acc, cap, desc, int(existing["id"])),
            )
            conn.execute(
                "DELETE FROM journal_entries WHERE source_partner_id = ? AND source_type = 'partner_capital' AND id != ?",
                (int(partner_id), int(existing["id"])),
            )
        else:
            conflict = conn.execute("SELECT id FROM journal_entries WHERE jv_no = ?", (jv_no,)).fetchone()
            if conflict:
                conn.execute(
                    """UPDATE journal_entries
                       SET j_date=?, debit_code=?, credit_code=?, amount=?, description=?, source_type='partner_capital', source_partner_id=?, status='Posted', created_by=?
                       WHERE id=?""",
                    (date.today().isoformat(), dr_code, cap_acc, cap, desc, int(partner_id), str(username), int(conflict["id"])),
                )
            else:
                conn.execute(
                    """INSERT INTO journal_entries
                       (jv_no, j_date, debit_code, credit_code, amount, description, source_type, source_partner_id, status, created_by)
                       VALUES (?,?,?,?,?,?,'partner_capital',?,'Posted',?)""",
                    (jv_no, date.today().isoformat(), dr_code, cap_acc, cap, desc, int(partner_id), str(username)),
                )
    else:
        conn.execute(
            "DELETE FROM journal_entries WHERE source_partner_id = ? AND source_type = 'partner_capital'",
            (int(partner_id),),
        )


def sync_partner_withdrawal_journal(
    conn: sqlite3.Connection,
    partner_id: int,
    credit_acc_code: str = "1102",
    username: str = "system",
) -> None:
    p = conn.execute("SELECT * FROM partners WHERE id = ?", (int(partner_id),)).fetchone()
    if not p:
        return
    wd = float(p["withdrawn"] or 0.0)
    _, draw_acc = ensure_partner_accounts(conn, int(partner_id), str(p["name"]))
    existing = conn.execute(
        "SELECT id, credit_code FROM journal_entries WHERE source_partner_id = ? AND source_type = 'partner_draw' ORDER BY id ASC LIMIT 1",
        (int(partner_id),),
    ).fetchone()
    jv_no = f"قيد-مسحوبات-{int(partner_id):03d}"
    desc = f"إثبات مسحوبات الشريك: {p['name']}"
    cr_code = str(credit_acc_code or (existing["credit_code"] if existing else "") or "1102").strip()

    if wd > 0:
        if existing:
            conn.execute(
                """UPDATE journal_entries
                   SET jv_no=?, debit_code=?, credit_code=?, amount=?, description=?, status='Posted'
                   WHERE id=?""",
                (jv_no, draw_acc, cr_code, wd, desc, int(existing["id"])),
            )
        else:
            conn.execute(
                """INSERT INTO journal_entries
                   (jv_no, j_date, debit_code, credit_code, amount, description, source_type, source_partner_id, status, created_by)
                   VALUES (?,?,?,?,?,?,'partner_draw',?,'Posted',?)""",
                (jv_no, date.today().isoformat(), draw_acc, cr_code, wd, desc, int(partner_id), str(username)),
            )
    else:
        conn.execute(
            "DELETE FROM journal_entries WHERE source_partner_id = ? AND source_type = 'partner_draw'",
            (int(partner_id),),
        )


def sync_all_partners_capital(
    conn: sqlite3.Connection,
    debit_acc_code: str = "1102",
    username: str = "system",
    force_update: bool = False,
    *,
    default_debit_acc: str | None = None,
) -> int:
    effective_dr = str(debit_acc_code or default_debit_acc or "1102").strip()
    partners = conn.execute("SELECT id, capital, withdrawn FROM partners ORDER BY id").fetchall()
    synced = 0
    for p in partners:
        pid = int(p["id"])
        cap = float(p["capital"] or 0.0)
        wd = float(p["withdrawn"] or 0.0)
        has_cap_jv = conn.execute(
            "SELECT id FROM journal_entries WHERE source_partner_id = ? AND source_type = 'partner_capital'",
            (pid,),
        ).fetchone() is not None
        if cap > 0 and (force_update or not has_cap_jv):
            sync_partner_capital_journal(conn, pid, effective_dr, str(username))
            synced += 1
        elif cap <= 0 and has_cap_jv:
            conn.execute(
                "DELETE FROM journal_entries WHERE source_partner_id = ? AND source_type = 'partner_capital'",
                (pid,),
            )
        if wd > 0 or force_update:
            sync_partner_withdrawal_journal(conn, pid, effective_dr, str(username))
    return synced


def seed_default_partners(conn: sqlite3.Connection, debit_acc_code: str = "1102", username: str = "system") -> int:
    if conn.execute("SELECT COUNT(*) FROM partners").fetchone()[0] > 0:
        return 0
    added = 0
    for name, phone, share_pct, capital, withdrawn in DEFAULT_PARTNERS_SEED:
        cur = conn.execute(
            "INSERT INTO partners (name, phone, share_pct, capital, withdrawn) VALUES (?,?,?,?,?)",
            (name, phone, float(share_pct), float(capital), float(withdrawn)),
        )
        pid = int(cur.lastrowid)
        ensure_partner_accounts(conn, pid, name)
        sync_partner_capital_journal(conn, pid, debit_acc_code, username)
        sync_partner_withdrawal_journal(conn, pid, debit_acc_code, username)
        added += 1
    return added


def init_db(conn: sqlite3.Connection) -> None:
    cur = conn.cursor()
    cur.executescript(
        """
        CREATE TABLE IF NOT EXISTS org_settings (
            id INTEGER PRIMARY KEY CHECK (id = 1),
            name TEXT NOT NULL,
            cr_number TEXT NOT NULL,
            phone TEXT NOT NULL,
            address TEXT NOT NULL,
            mgmt_report_token TEXT NOT NULL,
            logo_base64 TEXT DEFAULT ''
        );

        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            role TEXT NOT NULL,
            active INTEGER NOT NULL DEFAULT 1,
            must_change_pw INTEGER NOT NULL DEFAULT 0
        );

        CREATE TABLE IF NOT EXISTS accounts (
            code TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            acc_type TEXT NOT NULL,
            bal_type TEXT NOT NULL,
            opening_bal REAL NOT NULL DEFAULT 0.0
        );

        CREATE TABLE IF NOT EXISTS providers (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            kind TEXT NOT NULL,
            name TEXT UNIQUE NOT NULL,
            product TEXT NOT NULL,
            gov_dbr REAL NOT NULL DEFAULT 0.45,
            priv_dbr REAL NOT NULL DEFAULT 0.3333,
            min_salary REAL NOT NULL DEFAULT 4000.0,
            apr REAL NOT NULL DEFAULT 5.0,
            max_months INTEGER NOT NULL DEFAULT 60,
            fee_pct REAL NOT NULL DEFAULT 1.0,
            fee_cap REAL NOT NULL DEFAULT 5000.0,
            max_amount REAL NOT NULL DEFAULT 1000000.0,
            active INTEGER NOT NULL DEFAULT 1
        );

        CREATE TABLE IF NOT EXISTS customers (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            code TEXT UNIQUE NOT NULL,
            name TEXT NOT NULL,
            phone TEXT NOT NULL,
            sector TEXT NOT NULL,
            salary REAL NOT NULL DEFAULT 0.0,
            installments REAL NOT NULL DEFAULT 0.0,
            obligations REAL NOT NULL DEFAULT 0.0,
            simah TEXT NOT NULL DEFAULT 'منتظم',
            total_debt REAL NOT NULL DEFAULT 0.0,
            paid_amount REAL NOT NULL DEFAULT 0.0,
            entry_date TEXT DEFAULT '',
            notes TEXT DEFAULT ''
        );

        CREATE TABLE IF NOT EXISTS vouchers (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            voucher_no TEXT UNIQUE NOT NULL,
            kind TEXT NOT NULL,
            v_date TEXT NOT NULL,
            party TEXT NOT NULL,
            amount REAL NOT NULL,
            method TEXT NOT NULL,
            acc_code TEXT NOT NULL,
            offset_code TEXT NOT NULL,
            description TEXT DEFAULT '',
            status TEXT NOT NULL DEFAULT 'Draft',
            created_by TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS journal_entries (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            jv_no TEXT UNIQUE NOT NULL,
            j_date TEXT NOT NULL,
            debit_code TEXT NOT NULL,
            credit_code TEXT NOT NULL,
            amount REAL NOT NULL,
            description TEXT DEFAULT '',
            source_type TEXT NOT NULL DEFAULT 'manual',
            source_voucher_id INTEGER,
            source_partner_id INTEGER,
            status TEXT NOT NULL DEFAULT 'Posted',
            created_by TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS partners (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            phone TEXT NOT NULL,
            share_pct REAL NOT NULL,
            capital REAL NOT NULL DEFAULT 0.0,
            withdrawn REAL NOT NULL DEFAULT 0.0,
            capital_acc_code TEXT NOT NULL DEFAULT '3100',
            draw_acc_code TEXT NOT NULL DEFAULT '3200'
        );

        CREATE TABLE IF NOT EXISTS customer_profits (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            customer_code TEXT NOT NULL,
            customer_name TEXT NOT NULL,
            tx_ref TEXT NOT NULL,
            realized_date TEXT NOT NULL,
            profit_amount REAL NOT NULL DEFAULT 0.0,
            collected_amount REAL NOT NULL DEFAULT 0.0,
            notes TEXT DEFAULT '',
            created_by TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS assessments (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            created_at TEXT NOT NULL,
            customer_name TEXT NOT NULL,
            sector TEXT NOT NULL,
            simah TEXT NOT NULL,
            salary REAL NOT NULL DEFAULT 0.0,
            obligations REAL NOT NULL DEFAULT 0.0,
            dbr_pct REAL NOT NULL DEFAULT 0.0,
            dbr_cap_pct REAL NOT NULL DEFAULT 45.0,
            available_installment REAL NOT NULL DEFAULT 0.0,
            provider_kind TEXT NOT NULL,
            provider_name TEXT NOT NULL,
            product TEXT NOT NULL,
            requested_amount REAL NOT NULL DEFAULT 0.0,
            max_eligible_amount REAL NOT NULL DEFAULT 0.0,
            estimated_amount REAL NOT NULL DEFAULT 0.0,
            months INTEGER NOT NULL DEFAULT 48,
            apr REAL NOT NULL DEFAULT 0.0,
            monthly_installment REAL NOT NULL DEFAULT 0.0,
            admin_fee REAL NOT NULL DEFAULT 0.0,
            total_profit REAL NOT NULL DEFAULT 0.0,
            total_repayment REAL NOT NULL DEFAULT 0.0,
            net_received REAL NOT NULL DEFAULT 0.0,
            eligible INTEGER NOT NULL DEFAULT 0,
            status_text TEXT NOT NULL DEFAULT 'غير مؤهل',
            reason TEXT NOT NULL DEFAULT ''
        );
        """
    )

    cust_cols = {r["name"] for r in cur.execute("PRAGMA table_info(customers)").fetchall()}
    if "entry_date" not in cust_cols:
        cur.execute("ALTER TABLE customers ADD COLUMN entry_date TEXT DEFAULT ''")

    org_cols = {r["name"] for r in cur.execute("PRAGMA table_info(org_settings)").fetchall()}
    if "logo_base64" not in org_cols:
        cur.execute("ALTER TABLE org_settings ADD COLUMN logo_base64 TEXT DEFAULT ''")

    jv_cols = {r["name"] for r in cur.execute("PRAGMA table_info(journal_entries)").fetchall()}
    if "source_type" not in jv_cols:
        cur.execute("ALTER TABLE journal_entries ADD COLUMN source_type TEXT NOT NULL DEFAULT 'manual'")
    if "source_voucher_id" not in jv_cols:
        cur.execute("ALTER TABLE journal_entries ADD COLUMN source_voucher_id INTEGER")
    if "source_partner_id" not in jv_cols:
        cur.execute("ALTER TABLE journal_entries ADD COLUMN source_partner_id INTEGER")

    pt_cols = {r["name"] for r in cur.execute("PRAGMA table_info(partners)").fetchall()}
    if "capital_acc_code" not in pt_cols:
        cur.execute("ALTER TABLE partners ADD COLUMN capital_acc_code TEXT NOT NULL DEFAULT '3100'")
    if "draw_acc_code" not in pt_cols:
        cur.execute("ALTER TABLE partners ADD COLUMN draw_acc_code TEXT NOT NULL DEFAULT '3200'")

    cur.execute("CREATE INDEX IF NOT EXISTS idx_vouchers_acc_status ON vouchers(acc_code, status)")
    cur.execute("CREATE INDEX IF NOT EXISTS idx_jv_voucher_id ON journal_entries(source_voucher_id)")
    cur.execute("CREATE INDEX IF NOT EXISTS idx_jv_partner_id ON journal_entries(source_partner_id)")

    if cur.execute("SELECT COUNT(*) FROM org_settings").fetchone()[0] == 0:
        cur.execute(
            "INSERT INTO org_settings (id, name, cr_number, phone, address, mgmt_report_token, logo_base64) VALUES (1, ?, ?, ?, ?, ?, '')",
            ("مكتب ضمان السداد لتحصيل الديون", "1010887766", "0500000000", "الرياض", secrets.token_urlsafe(12)),
        )

    if cur.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 0:
        cur.executemany(
            "INSERT INTO users (username, password_hash, role, active, must_change_pw) VALUES (?, ?, ?, 1, 0)",
            [
                ("admin", hash_pw("Admin@12345"), "مدير النظام"),
                ("accountant", hash_pw("Accountant@12345"), "محاسب"),
            ],
        )

    if cur.execute("SELECT COUNT(*) FROM accounts").fetchone()[0] == 0:
        cur.executemany(
            "INSERT INTO accounts (code, name, acc_type, bal_type, opening_bal) VALUES (?, ?, ?, ?, ?)",
            COA_SEED,
        )
    else:
        if not cur.execute("SELECT code FROM accounts WHERE code = '3200'").fetchone():
            cur.execute(
                "INSERT INTO accounts (code, name, acc_type, bal_type, opening_bal) VALUES ('3200', 'مسحوبات الشركاء', 'حقوق ملكية', 'مدين', 0.0)"
            )

    if cur.execute("SELECT COUNT(*) FROM providers").fetchone()[0] == 0:
        for row in BANKS_SEED:
            cur.execute(
                "INSERT INTO providers (kind, name, product, gov_dbr, priv_dbr, min_salary, apr, max_months, fee_pct, fee_cap, max_amount, active) VALUES ('bank', ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1)",
                row,
            )
        for row in FINANCE_SEED:
            cur.execute(
                "INSERT INTO providers (kind, name, product, gov_dbr, priv_dbr, min_salary, apr, max_months, fee_pct, fee_cap, max_amount, active) VALUES ('finance', ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1)",
                row,
            )

    seed_default_partners(conn, debit_acc_code="1102", username="system")
    sync_all_partners_capital(conn, debit_acc_code="1102", username="system", force_update=False)
    conn.commit()


def sync_voucher_journal(conn: sqlite3.Connection, voucher_id: int, username: str) -> None:
    v = conn.execute("SELECT * FROM vouchers WHERE id = ?", (int(voucher_id),)).fetchone()
    if not v:
        return
    dr, cr = (v["acc_code"], v["offset_code"]) if v["kind"] == "receipt" else (v["offset_code"], v["acc_code"])
    desc = f"{KIND_AR.get(v['kind'], v['kind'])} رقم {v['voucher_no']} — {v['party']}" + (f" ({v['description']})" if v["description"] else "")
    jv_no = f"قيد-{v['voucher_no']}"
    existing = conn.execute("SELECT id FROM journal_entries WHERE source_voucher_id = ?", (int(voucher_id),)).fetchone()

    if v["status"] == "Posted":
        if existing:
            conn.execute(
                """UPDATE journal_entries
                   SET jv_no=?, j_date=?, debit_code=?, credit_code=?, amount=?, description=?, status='Posted'
                   WHERE id=?""",
                (jv_no, v["v_date"], dr, cr, float(v["amount"]), desc, int(existing["id"])),
            )
        else:
            conn.execute(
                """INSERT INTO journal_entries
                   (jv_no, j_date, debit_code, credit_code, amount, description, source_type, source_voucher_id, status, created_by)
                   VALUES (?,?,?,?,?,?,'voucher',?,'Posted',?)""",
                (jv_no, v["v_date"], dr, cr, float(v["amount"]), desc, int(voucher_id), username),
            )
    else:
        conn.execute("DELETE FROM journal_entries WHERE source_voucher_id = ?", (int(voucher_id),))


def zero_operational_data(conn: sqlite3.Connection) -> None:
    conn.executescript(
        """
        DELETE FROM journal_entries;
        DELETE FROM vouchers;
        DELETE FROM customers;
        DELETE FROM customer_profits;
        DELETE FROM assessments;
        DELETE FROM partners;
        DELETE FROM accounts WHERE (code LIKE '31__' OR code LIKE '32__') AND code NOT IN ('3100', '3200');
        UPDATE accounts SET opening_bal = 0.0;
        """
    )
    conn.commit()


def compute_balances(conn: sqlite3.Connection) -> dict[str, float]:
    bals = {r["code"]: float(r["opening_bal"]) for r in conn.execute("SELECT code, opening_bal FROM accounts")}
    btype = {r["code"]: r["bal_type"] for r in conn.execute("SELECT code, bal_type FROM accounts")}

    def post(dr: str, cr: str, amt: float) -> None:
        if dr in bals:
            bals[dr] += amt if btype.get(dr) == "مدين" else -amt
        if cr in bals:
            bals[cr] += amt if btype.get(cr) == "دائن" else -amt

    for j in conn.execute("SELECT debit_code, credit_code, amount FROM journal_entries WHERE status='Posted'"):
        post(j["debit_code"], j["credit_code"], float(j["amount"]))

    return bals


def _allocate_partner_shares(amount: float, partner_rows: list[sqlite3.Row]) -> list[float]:
    if not partner_rows or amount == 0.0:
        return [0.0 for _ in partner_rows]
    total_pct = sum(float(pt["share_pct"] or 0.0) for pt in partner_rows)
    if total_pct <= 0:
        return [0.0 for _ in partner_rows]
    shares = [round(amount * (float(pt["share_pct"] or 0.0) / total_pct), 2) for pt in partner_rows]
    if abs(total_pct - 100.0) <= 0.05 and shares:
        diff = round(amount - sum(shares), 2)
        shares[-1] = round(shares[-1] + diff, 2)
    return shares


def build_customer_profit_reports(
    conn: sqlite3.Connection, fallback_profit_pct: float = 100.0
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    df_c = pd.read_sql_query("SELECT * FROM customers ORDER BY id ASC", conn)
    pt_rows = conn.execute("SELECT * FROM partners ORDER BY id ASC").fetchall()
    df_cp = pd.read_sql_query("SELECT * FROM customer_profits ORDER BY id ASC", conn)
    df_v = pd.read_sql_query(
        "SELECT party, v_date FROM vouchers WHERE status='Posted' ORDER BY v_date ASC, id ASC",
        conn,
    )

    profit_by_code: dict[str, dict[str, object]] = {}
    profit_by_name: dict[str, dict[str, object]] = {}
    if not df_cp.empty:
        for _, cp in df_cp.iterrows():
            cc = str(cp["customer_code"] or "").strip()
            cn = str(cp["customer_name"] or "").strip()
            col = float(cp["collected_amount"] or 0.0)
            prof = float(cp["profit_amount"] or 0.0)
            dt_str = str(cp["realized_date"] or "").strip()
            for bucket, key in ((profit_by_code, cc), (profit_by_name, cn)):
                if not key:
                    continue
                entry = bucket.setdefault(key, {"collected": 0.0, "profit": 0.0, "dates": []})
                entry["collected"] = float(entry["collected"]) + col
                entry["profit"] = float(entry["profit"]) + prof
                if dt_str and dt_str not in entry["dates"]:
                    entry["dates"].append(dt_str)

    voucher_dates_by_party: dict[str, list[str]] = {}
    if not df_v.empty:
        for _, vr in df_v.iterrows():
            party = str(vr["party"] or "").strip()
            dt_str = str(vr["v_date"] or "").strip()
            if party and dt_str:
                lst = voucher_dates_by_party.setdefault(party, [])
                if dt_str not in lst:
                    lst.append(dt_str)

    cust_rows = []
    partner_totals: dict[int, dict[str, object]] = {
        int(pt["id"]): {
            "الشريك": pt["name"],
            "النسبة %": float(pt["share_pct"] or 0.0),
            "رأس المال": round(float(pt["capital"] or 0.0), 2),
            "المسحوبات": round(float(pt["withdrawn"] or 0.0), 2),
            "إجمالي الحصص": 0.0,
            "صافي مستحق الأرباح": 0.0,
            "إجمالي الحقوق (رأس المال + أرباح - مسحوبات)": 0.0,
        }
        for pt in pt_rows
    }

    seen_codes: set[str] = set()
    for _, c in df_c.iterrows():
        cc = str(c["code"] or "").strip()
        cn = str(c["name"] or "").strip()
        c_date = str(c["entry_date"] or "").strip() if "entry_date" in c.index else ""
        seen_codes.add(cc)
        c_paid_tbl = float(c["paid_amount"] or 0.0)
        rec = profit_by_code.get(cc) or profit_by_name.get(cn) or {"collected": 0.0, "profit": 0.0, "dates": []}
        eff_paid = max(c_paid_tbl, float(rec["collected"]))
        recorded_prof = float(rec["profit"])
        if recorded_prof > 0:
            eff_prof = recorded_prof
            source_note = "مسجّل"
        elif eff_paid > 0 and fallback_profit_pct > 0:
            eff_prof = round(eff_paid * (fallback_profit_pct / 100.0), 2)
            source_note = f"تقديري ({fallback_profit_pct:.0f}%)"
        else:
            eff_prof = 0.0
            source_note = "—"
        prof_pct = (eff_prof / eff_paid * 100.0) if eff_paid > 0 else 0.0

        dates_list = list(rec.get("dates") or [])
        if c_date and c_date not in dates_list:
            dates_list.insert(0, c_date)
        if not dates_list:
            dates_list = voucher_dates_by_party.get(cn, [])
        last_date = dates_list[-1] if dates_list else "—"
        all_dates = " ، ".join(dates_list) if dates_list else "—"

        row_dict = {
            "الرمز": cc,
            "العميل": cn,
            "تاريخ آخر عملية": last_date,
            "تواريخ العمليات": all_dates,
            "إجمالي الدين": round(float(c["total_debt"] or 0.0), 2),
            "المدفوع": round(eff_paid, 2),
            "الربح من المدفوع": round(eff_prof, 2),
            "نسبة الربح %": round(prof_pct, 2),
            "نوع الربح": source_note,
        }
        shares = _allocate_partner_shares(eff_prof, pt_rows)
        for pt, sh in zip(pt_rows, shares):
            pid = int(pt["id"])
            pct = float(pt["share_pct"] or 0.0)
            row_dict[f"حصة {pt['name']} ({pct}%)"] = sh
            partner_totals[pid]["إجمالي الحصص"] = round(float(partner_totals[pid]["إجمالي الحصص"]) + sh, 2)
        cust_rows.append(row_dict)

    if not df_cp.empty:
        extra_groups: dict[str, dict[str, object]] = {}
        for _, cp in df_cp.iterrows():
            cc = str(cp["customer_code"] or "").strip()
            cn = str(cp["customer_name"] or "").strip()
            if cc in seen_codes:
                continue
            key = f"{cc}|{cn}"
            g = extra_groups.setdefault(
                key, {"الرمز": cc or "—", "العميل": cn or "—", "المدفوع": 0.0, "الربح": 0.0, "dates": []}
            )
            g["المدفوع"] = float(g["المدفوع"]) + float(cp["collected_amount"] or 0.0)
            g["الربح"] = float(g["الربح"]) + float(cp["profit_amount"] or 0.0)
            dt_str = str(cp["realized_date"] or "").strip()
            if dt_str and dt_str not in g["dates"]:
                g["dates"].append(dt_str)

        for g in extra_groups.values():
            eff_paid = float(g["المدفوع"])
            eff_prof = float(g["الربح"])
            prof_pct = (eff_prof / eff_paid * 100.0) if eff_paid > 0 else 0.0
            dates_list = list(g.get("dates") or [])
            row_dict = {
                "الرمز": g["الرمز"],
                "العميل": g["العميل"],
                "تاريخ آخر عملية": dates_list[-1] if dates_list else "—",
                "تواريخ العمليات": " ، ".join(dates_list) if dates_list else "—",
                "إجمالي الدين": 0.0,
                "المدفوع": round(eff_paid, 2),
                "الربح من المدفوع": round(eff_prof, 2),
                "نسبة الربح %": round(prof_pct, 2),
                "نوع الربح": "مسجّل",
            }
            shares = _allocate_partner_shares(eff_prof, pt_rows)
            for pt, sh in zip(pt_rows, shares):
                pid = int(pt["id"])
                pct = float(pt["share_pct"] or 0.0)
                row_dict[f"حصة {pt['name']} ({pct}%)"] = sh
                partner_totals[pid]["إجمالي الحصص"] = round(float(partner_totals[pid]["إجمالي الحصص"]) + sh, 2)
            cust_rows.append(row_dict)

    for pid, pt_sum in partner_totals.items():
        cap = float(pt_sum["رأس المال"])
        wd = float(pt_sum["المسحوبات"])
        sh_tot = float(pt_sum["إجمالي الحصص"])
        pt_sum["صافي مستحق الأرباح"] = round(sh_tot - wd, 2)
        pt_sum["إجمالي الحقوق (رأس المال + أرباح - مسحوبات)"] = round(cap + sh_tot - wd, 2)

    df_cust = pd.DataFrame(cust_rows)
    df_partners_summary = pd.DataFrame(list(partner_totals.values())) if partner_totals else pd.DataFrame()

    dist_rows = []
    for r in cust_rows:
        for pt in pt_rows:
            pct = float(pt["share_pct"] or 0.0)
            share = r.get(f"حصة {pt['name']} ({pct}%)", 0.0)
            dist_rows.append({
                "الرمز": r["الرمز"],
                "العميل": r["العميل"],
                "تاريخ آخر عملية": r["تاريخ آخر عملية"],
                "المدفوع": r["المدفوع"],
                "الربح من المدفوع": r["الربح من المدفوع"],
                "الشريك": pt["name"],
                "النسبة %": pct,
                "حصة الربح": share,
            })
    df_dist = pd.DataFrame(dist_rows)
    return df_cust, df_partners_summary, df_dist


def build_trial_balance(conn: sqlite3.Connection, bals: dict[str, float]) -> pd.DataFrame:
    accs = conn.execute("SELECT code, name, acc_type, bal_type, opening_bal FROM accounts ORDER BY code").fetchall()
    rows = []
    for a in accs:
        code = a["code"]
        dr_mv = conn.execute(
            "SELECT COALESCE(SUM(amount), 0) FROM journal_entries WHERE status='Posted' AND debit_code=?",
            (code,),
        ).fetchone()[0]
        cr_mv = conn.execute(
            "SELECT COALESCE(SUM(amount), 0) FROM journal_entries WHERE status='Posted' AND credit_code=?",
            (code,),
        ).fetchone()[0]
        close_bal = float(bals.get(code, 0.0))
        if a["bal_type"] == "مدين":
            close_dr = max(0.0, close_bal)
            close_cr = max(0.0, -close_bal)
        else:
            close_cr = max(0.0, close_bal)
            close_dr = max(0.0, -close_bal)
        rows.append({
            "رقم الحساب": code,
            "اسم الحساب": a["name"],
            "التصنيف": a["acc_type"],
            "الرصيد الافتتاحي": round(float(a["opening_bal"]), 2),
            "حركة مدين": round(float(dr_mv), 2),
            "حركة دائن": round(float(cr_mv), 2),
            "رصيد ختامي مدين": round(close_dr, 2),
            "رصيد ختامي دائن": round(close_cr, 2),
        })
    return pd.DataFrame(rows)


def build_ledger(conn: sqlite3.Connection, code: str, bal_type: str, opening_bal: float) -> pd.DataFrame:
    jvs = conn.execute(
        """SELECT j_date, jv_no, description, debit_code, credit_code, amount
           FROM journal_entries
           WHERE status='Posted' AND (debit_code=? OR credit_code=?)
           ORDER BY j_date ASC, id ASC""",
        (code, code),
    ).fetchall()
    running = float(opening_bal)
    rows = [{
        "التاريخ": "—",
        "رقم القيد": "افتتاحي",
        "البيان": "رصيد افتتاحي",
        "مدين": 0.0,
        "دائن": 0.0,
        "الرصيد التراكمي": round(running, 2),
    }]
    for j in jvs:
        dr = float(j["amount"]) if j["debit_code"] == code else 0.0
        cr = float(j["amount"]) if j["credit_code"] == code else 0.0
        running += (dr - cr) if bal_type == "مدين" else (cr - dr)
        rows.append({
            "التاريخ": j["j_date"],
            "رقم القيد": j["jv_no"],
            "البيان": j["description"],
            "مدين": round(dr, 2),
            "دائن": round(cr, 2),
            "الرصيد التراكمي": round(running, 2),
        })
    return pd.DataFrame(rows)


def calc_eligibility(
    customer_name: str,
    sector: str,
    simah: str,
    salary: float,
    obligations: float,
    req_amt: float,
    months: int,
    p: sqlite3.Row,
) -> dict:
    dbr_cap = float(p["gov_dbr"]) if sector in ("حكومي", "متقاعد") else float(p["priv_dbr"])
    avail_inst = max(0.0, float(salary) * dbr_cap - float(obligations))
    dbr_pct = (float(obligations) / float(salary) * 100.0) if salary > 0 else 0.0
    eff_m = max(1, min(int(months), int(p["max_months"])))
    r = (float(p["apr"]) / 100.0) / 12.0
    factor = ((1.0 - (1.0 + r) ** (-eff_m)) / r) if r > 0 else float(eff_m)
    max_elig = avail_inst * factor

    reasons = []
    if float(salary) < float(p["min_salary"]):
        reasons.append(f"الراتب أقل من الحد الأدنى ({p['min_salary']:,.0f} {CURRENCY})")
    if simah == "متعثر":
        reasons.append("حالة سمة متعثر")
    if avail_inst <= 0:
        reasons.append(f"تجاوز حد التحمل ({dbr_cap*100:.2f}%)")
    if float(req_amt) > float(p["max_amount"]):
        reasons.append(f"تجاوز سقف الجهة ({p['max_amount']:,.0f} {CURRENCY})")

    ok = len(reasons) == 0
    used_auto_cap = False
    if ok:
        if float(req_amt) > 0:
            est_amt = min(float(req_amt), max_elig, float(p["max_amount"]))
        else:
            est_amt = min(max_elig, float(p["max_amount"]))
            used_auto_cap = True
    else:
        est_amt = 0.0

    m_inst = (est_amt / factor) if (factor > 0 and est_amt > 0) else 0.0
    fee = min(est_amt * float(p["fee_pct"]) / 100.0, float(p["fee_cap"]))
    total_repay = m_inst * eff_m
    profit = max(0.0, total_repay - est_amt)
    net_recv = max(0.0, est_amt - fee)

    if not ok:
        reason_text = " | ".join(reasons)
    elif used_auto_cap:
        reason_text = "مستوفٍ للمعايير — تم التقدير تلقائياً على الحد الأقصى حسب القدرة لعدم إدخال مبلغ مطلوب"
    else:
        reason_text = "مستوفٍ للمعايير المسجلة (تقدير أولي)"

    return {
        "created_at": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "customer_name": customer_name,
        "sector": sector,
        "simah": simah,
        "salary": round(float(salary), 2),
        "obligations": round(float(obligations), 2),
        "dbr_pct": round(dbr_pct, 2),
        "dbr_cap_pct": round(dbr_cap * 100.0, 2),
        "available_installment": round(avail_inst, 2),
        "provider_kind": "بنك" if p["kind"] == "bank" else "شركة تمويل",
        "provider_name": p["name"],
        "product": p["product"],
        "requested_amount": round(float(req_amt), 2),
        "max_eligible_amount": round(max_elig, 2),
        "estimated_amount": round(est_amt, 2),
        "months": eff_m,
        "apr": float(p["apr"]),
        "monthly_installment": round(m_inst, 2),
        "admin_fee": round(fee, 2),
        "total_profit": round(profit, 2),
        "total_repayment": round(total_repay, 2),
        "net_received": round(net_recv, 2),
        "eligible": 1 if ok else 0,
        "status_text": "مؤهل" if ok else "غير مؤهل",
        "reason": reason_text,
    }


def apply_style() -> None:
    st.markdown(
        """
        <style>
            @import url('https://fonts.googleapis.com/css2?family=Cairo:wght@600;700;800;900&family=IBM+Plex+Sans+Arabic:wght@500;600;700&display=swap');
            html, body, [class*="css"] {
                font-family: 'Cairo', 'IBM Plex Sans Arabic', 'Tahoma', sans-serif;
                font-weight: 700;
                direction: rtl;
                text-align: right;
                font-variant-numeric: tabular-nums;
                -webkit-font-smoothing: antialiased;
                -moz-osx-font-smoothing: grayscale;
            }
            h1, h2, h3, h4, .kpi-val, .hdr h3, .panel-title {
                font-family: 'Cairo', 'IBM Plex Sans Arabic', sans-serif;
                font-weight: 900;
                letter-spacing: -0.01em;
            }
            .stApp {
                background: #ECF2F8;
                color: #0B1F33;
            }
            .block-container {
                padding-top: 2.35rem !important;
                padding-bottom: 2.0rem !important;
                max-width: 1440px !important;
            }
            header[data-testid="stHeader"] {
                background: transparent !important;
                height: 2.3rem !important;
            }
            /* القائمة الجانبية: أزرق فاتح + تمييز بنفسجي أغمق */
            [data-testid="stSidebar"] {
                background: linear-gradient(180deg, #E8F1FA 0%, #D9E8F7 100%);
                border-left: 1px solid #B8CFE6;
            }
            [data-testid="stSidebar"] * {
                color: #0F2942 !important;
                font-weight: 800 !important;
            }
            [data-testid="stSidebar"] .stRadio > div {
                gap: 5px;
            }
            [data-testid="stSidebar"] .stRadio > div > label {
                background: rgba(255, 255, 255, 0.78);
                border: 1px solid #C2D7EC;
                border-radius: 8px;
                padding: 8px 12px;
                margin-bottom: 2px;
                font-size: 13.5px;
                font-weight: 800;
                transition: all 0.14s ease;
            }
            [data-testid="stSidebar"] .stRadio > div > label:hover {
                background: #F3E8FF;
                border-color: #6D28D9;
            }
            [data-testid="stSidebar"] .stRadio > div > label:has(input:checked) {
                background: linear-gradient(135deg, #5B21B6 0%, #4C1D95 100%) !important;
                border-color: #4C1D95 !important;
                box-shadow: 0 3px 8px rgba(76, 29, 149, 0.28);
            }
            [data-testid="stSidebar"] .stRadio > div > label:has(input:checked) * {
                color: #FFFFFF !important;
            }
            .hdr {
                background: #FFFFFF;
                color: #0B1F33;
                padding: 14px 20px;
                border-radius: 10px;
                border: 1px solid #CBD5E1;
                border-right: 5px solid #5B21B6;
                box-shadow: 0 2px 6px rgba(15, 41, 66, 0.06);
                margin-top: 4px;
                margin-bottom: 14px;
                display: flex;
                justify-content: space-between;
                align-items: center;
                gap: 12px;
            }
            .kpi-row {
                display: grid;
                grid-template-columns: repeat(4, minmax(170px, 1fr));
                gap: 12px;
                margin: 8px 0 14px;
            }
            .kpi-card {
                border-radius: 12px;
                padding: 16px 18px;
                color: #FFFFFF;
                box-shadow: 0 4px 12px rgba(15, 41, 66, 0.14);
                display: flex;
                justify-content: space-between;
                align-items: center;
                gap: 10px;
            }
            .kpi-teal { background: linear-gradient(135deg, #0D9488 0%, #0F766E 100%); }
            .kpi-blue { background: linear-gradient(135deg, #0284C7 0%, #0369A1 100%); }
            .kpi-navy { background: linear-gradient(135deg, #1E3A8A 0%, #172554 100%); }
            .kpi-indigo { background: linear-gradient(135deg, #5B21B6 0%, #4C1D95 100%); }
            .kpi-label { font-size: 13.5px; opacity: 0.98; font-weight: 800; }
            .kpi-val { font-size: 22px; font-weight: 900; margin-top: 3px; }
            .kpi-ico { font-size: 30px; opacity: 0.95; }
            .panel-card {
                background: #FFFFFF;
                border: 1px solid #CBD5E1;
                border-radius: 12px;
                padding: 14px 16px;
                box-shadow: 0 2px 6px rgba(15, 41, 66, 0.05);
                margin-bottom: 12px;
            }
            .panel-title {
                font-family: 'Cairo', sans-serif;
                font-size: 15.5px;
                font-weight: 900;
                color: #0B1F33;
                margin: 0 0 10px 0;
                padding-bottom: 8px;
                border-bottom: 1.5px solid #E2E8F0;
            }
            .report-sheet {
                background: #FFFFFF;
                border: 1px solid #D5DEE8;
                border-radius: 12px;
                padding: 18px 20px;
                margin: 10px 0 14px;
                box-shadow: 0 2px 8px rgba(15, 41, 66, 0.05);
            }
            .report-table {
                width: 100%;
                border-collapse: collapse;
                font-size: 13.5px;
                direction: rtl;
            }
            .report-table thead th {
                background: #F4F7FB;
                color: #0F2942;
                font-weight: 900;
                padding: 11px 12px;
                border-bottom: 2px solid #CBD5E1;
                text-align: right;
                white-space: nowrap;
            }
            .report-table tbody td {
                padding: 10px 12px;
                border-bottom: 1px solid #EDF2F7;
                color: #1E293B;
                font-weight: 700;
                text-align: right;
                vertical-align: middle;
            }
            .report-table tbody tr:hover {
                background: #F8FAFC;
            }
            .report-table tbody tr.total-row td {
                background: #F1F5F9;
                color: #0F2942;
                font-weight: 900;
                border-top: 2px solid #94A3B8;
                border-bottom: 2px solid #94A3B8;
            }
            .box {
                background: #FFFFFF;
                color: #0B1F33;
                border: 1px solid #CBD5E1;
                border-top: 4px solid #5B21B6;
                border-radius: 10px;
                padding: 16px 18px;
                margin-top: 10px;
                box-shadow: 0 2px 6px rgba(15, 41, 66, 0.06);
            }
            .kpi-grid {
                display: grid;
                grid-template-columns: repeat(4, minmax(160px, 1fr));
                gap: 10px;
                margin: 10px 0 14px;
            }
            .kpi {
                background: #F8FAFC;
                border: 1px solid #CBD5E1;
                border-right: 4px solid #5B21B6;
                border-radius: 8px;
                padding: 10px 12px;
            }
            .empty-box {
                background: #FFFFFF;
                border: 1.5px dashed #94A3B8;
                border-radius: 10px;
                padding: 18px;
                text-align: center;
                color: #475569;
                font-weight: 800;
            }
            [data-testid="stMetric"] {
                background: #FFFFFF;
                border: 1px solid #CBD5E1;
                border-top: 3px solid #5B21B6;
                border-radius: 10px;
                padding: 12px 14px;
                box-shadow: 0 1px 4px rgba(15, 41, 66, 0.06);
            }
            [data-testid="stMetricValue"] {
                font-weight: 900 !important;
                color: #0B1F33 !important;
            }
            [data-testid="stForm"] {
                background: #FFFFFF;
                border: 1px solid #CBD5E1;
                border-radius: 10px;
                padding: 16px 18px;
                box-shadow: 0 1px 4px rgba(15, 41, 66, 0.06);
            }
            .stTabs [data-baseweb="tab-list"] {
                gap: 6px;
                background: #FFFFFF;
                padding: 6px;
                border-radius: 10px;
                border: 1px solid #CBD5E1;
            }
            .stTabs [data-baseweb="tab"] {
                border-radius: 7px;
                font-weight: 900;
                padding: 8px 14px;
                font-size: 14px;
            }
            .stTabs [aria-selected="true"] {
                background: #5B21B6 !important;
                color: #FFFFFF !important;
            }
            .stButton > button, .stDownloadButton > button {
                border-radius: 8px;
                font-weight: 900;
                font-size: 14px;
            }
            @media (max-width: 900px) {
                .kpi-row, .kpi-grid { grid-template-columns: repeat(2, minmax(140px, 1fr)); }
            }
            @media print {
                [data-testid="stSidebar"], .stButton, .stDownloadButton, header, footer { display: none !important; }
                .stApp { background: #FFFFFF !important; }
            }
        </style>
        """,
        unsafe_allow_html=True,
    )


def render_table_ar(df: pd.DataFrame, empty_msg: str = "لا توجد سجلات لعرضها") -> None:
    if df.empty:
        st.markdown(f'<div class="empty-box">{html.escape(empty_msg)}</div>', unsafe_allow_html=True)
    else:
        st.dataframe(df, use_container_width=True, hide_index=True)


def render_classic_report_table(df: pd.DataFrame, empty_msg: str = "لا توجد بيانات للتقرير", show_total_nums: bool = False) -> None:
    if df.empty:
        st.markdown(f'<div class="empty-box">{html.escape(empty_msg)}</div>', unsafe_allow_html=True)
        return
    ths = "".join(f"<th>{html.escape(str(c))}</th>" for c in df.columns)
    trs = []
    for _, r in df.iterrows():
        tds = []
        for c, v in zip(df.columns, r):
            if isinstance(v, float):
                txt = f"{v:,.2f}"
            else:
                txt = str(v)
            tds.append(f"<td>{html.escape(txt)}</td>")
        trs.append(f"<tr>{''.join(tds)}</tr>")

    total_row_html = ""
    if show_total_nums:
        tot_tds = []
        for idx, c in enumerate(df.columns):
            if idx == 0:
                tot_tds.append("<td>الإجمالي</td>")
            elif pd.api.types.is_numeric_dtype(df[c]) and "نسبة" not in str(c) and "%" not in str(c):
                tot_tds.append(f"<td>{float(df[c].sum()):,.2f}</td>")
            else:
                tot_tds.append("<td>—</td>")
        total_row_html = f"<tr class='total-row'>{''.join(tot_tds)}</tr>"

    st.markdown(
        f"""
        <div class="report-sheet">
            <table class="report-table">
                <thead><tr>{ths}</tr></thead>
                <tbody>{''.join(trs)}{total_row_html}</tbody>
            </table>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_printable_sheet(
    title: str,
    org_row: sqlite3.Row,
    body_html: str,
    page2_html: str = "",
) -> str:
    logo_uri = get_logo_data_uri(org_row)
    logo_img = (
        f'<img src="{html.escape(logo_uri)}" alt="شعار المنشأة" '
        f'style="max-height:58px;max-width:115px;object-fit:contain;margin-left:12px;" />'
        if logo_uri else ""
    )
    header_html = f"""
        <div class="top">
            <div class="brand">
                {logo_img}
                <div>
                    <h2 style="margin:0;color:#0F2942;font-size:19px;font-weight:900;">{html.escape(org_row['name'])}</h2>
                    <div style="font-size:11.5px;color:#334155;font-weight:800;">
                        سجل تجاري: {html.escape(org_row['cr_number'])} |
                        هاتف: {html.escape(org_row['phone'])} |
                        {html.escape(org_row['address'])}
                    </div>
                </div>
            </div>
            <div class="badge">{html.escape(title)}</div>
        </div>
    """
    sigs_html = """
        <div class="sigs">
            <div class="sig-box">توقيع المحاسب<br/><br/>_________________</div>
            <div class="sig-box">توقيع المدير<br/><br/>_________________</div>
            <div class="sig-box">اعتماد الشركاء<br/><br/>_________________</div>
        </div>
    """
    if page2_html.strip():
        page1_footer = ""
        page2_block = f"""
            <div class="page-break"></div>
            <div class="sheet page2">
                {header_html}
                {page2_html}
                {sigs_html}
            </div>
        """
    else:
        page1_footer = sigs_html
        page2_block = ""

    return f"""
    <!DOCTYPE html>
    <html lang="ar" dir="rtl">
    <head>
        <meta charset="utf-8" />
        <style>
            @import url('https://fonts.googleapis.com/css2?family=Cairo:wght@700;800;900&display=swap');
            * {{ box-sizing: border-box; }}
            body {{
                font-family: 'Cairo', sans-serif;
                font-weight: 800;
                background: #FFFFFF;
                color: #0B1F33;
                margin: 0;
                padding: 12px;
                direction: rtl;
            }}
            .sheet {{
                background: #FFFFFF;
                border: 2px solid #0F2942;
                border-radius: 8px;
                padding: 18px 20px;
                width: 100%;
                max-width: 1120px;
                margin: 0 auto 16px;
            }}
            .top {{
                display: flex;
                justify-content: space-between;
                align-items: center;
                gap: 12px;
                border-bottom: 3px solid #B68D2C;
                padding-bottom: 10px;
                margin-bottom: 14px;
            }}
            .brand {{ display: flex; align-items: center; min-width: 0; }}
            .badge {{
                background: #0F2942;
                color: #FFFFFF;
                padding: 7px 14px;
                border-radius: 6px;
                font-weight: 900;
                white-space: nowrap;
                font-size: 13.5px;
            }}
            table {{
                width: 100%;
                border-collapse: collapse;
                margin-bottom: 14px;
                font-size: 11.5px;
                overflow-wrap: anywhere;
            }}
            th, td {{
                border: 1px solid #CBD5E1;
                padding: 5px 6px;
                text-align: right;
                vertical-align: middle;
                font-weight: 800;
            }}
            th {{ background: #F1F5F9; color: #0B1F33; font-weight: 900; }}
            tr {{ break-inside: avoid; page-break-inside: avoid; }}
            .sigs {{
                display: flex;
                justify-content: space-between;
                gap: 16px;
                margin-top: 22px;
                text-align: center;
                break-inside: avoid;
                page-break-inside: avoid;
            }}
            .sig-box {{
                flex: 1;
                border-top: 1.5px dashed #475569;
                padding-top: 6px;
                font-size: 12.5px;
                font-weight: 900;
            }}
            .pbtn {{
                background: #0F2942;
                color: #FFFFFF;
                border: none;
                padding: 8px 16px;
                border-radius: 6px;
                cursor: pointer;
                font-family: inherit;
                font-weight: 900;
                margin-bottom: 10px;
            }}
            .page-break {{ display: none; }}
            @page {{ size: A4 landscape; margin: 10mm; }}
            @media print {{
                .pbtn {{ display: none; }}
                body {{ padding: 0; margin: 0; }}
                .sheet {{
                    border: 2px solid #000;
                    border-radius: 0;
                    margin: 0;
                    max-width: 100%;
                }}
                .page-break {{
                    display: block;
                    page-break-before: always;
                    break-before: page;
                }}
                table {{ font-size: 10px; }}
                th, td {{ padding: 4px 5px; }}
            }}
        </style>
    </head>
    <body>
        <button class="pbtn" onclick="window.print()">🖨️ طباعة التقرير</button>
        <div class="sheet page1">
            {header_html}
            {body_html}
            {page1_footer}
        </div>
        {page2_block}
    </body>
    </html>
    """


def df_to_html_table(df: pd.DataFrame) -> str:
    if df.empty:
        return "<p style='text-align:center;color:#64748B;'>لا توجد بيانات</p>"
    ths = "".join(f"<th>{html.escape(str(c))}</th>" for c in df.columns)
    trs = []
    for _, r in df.iterrows():
        tds = "".join(f"<td>{html.escape(f'{v:,.2f}' if isinstance(v, float) else str(v))}</td>" for v in r)
        trs.append(f"<tr>{tds}</tr>")
    return f"<table><thead><tr>{ths}</tr></thead><tbody>{''.join(trs)}</tbody></table>"


def render_printable_voucher(vrow: pd.Series, org_row: sqlite3.Row, acc_names: dict[str, str]) -> str:
    v_title = KIND_AR.get(str(vrow["kind"]), str(vrow["kind"]))
    status_ar = STATUS_AR.get(str(vrow["status"]), str(vrow["status"]))
    acc_label = f"{vrow['acc_code']} - {acc_names.get(str(vrow['acc_code']), '')}"
    off_label = f"{vrow['offset_code']} - {acc_names.get(str(vrow['offset_code']), '')}"
    body = f"""
    <table>
        <tr><th>رقم السند</th><td><strong>{html.escape(str(vrow['voucher_no']))}</strong></td><th>التاريخ</th><td>{html.escape(str(vrow['v_date']))}</td></tr>
        <tr><th>العميل / المستفيد</th><td><strong>{html.escape(str(vrow['party']))}</strong></td><th>الحالة</th><td>{html.escape(status_ar)}</td></tr>
        <tr><th>المبلغ</th><td><strong>{float(vrow['amount']):,.2f} {CURRENCY}</strong></td><th>الطريقة</th><td>{html.escape(str(vrow['method']))}</td></tr>
        <tr><th>الصندوق / البنك / الشبكة</th><td>{html.escape(acc_label)}</td><th>الحساب المقابل</th><td>{html.escape(off_label)}</td></tr>
        <tr><th>البيان</th><td colspan="3">{html.escape(str(vrow['description'] or '—'))}</td></tr>
    </table>
    """
    return render_printable_sheet(v_title, org_row, body)


conn = get_conn(DB_PATH)
init_db(conn)
apply_style()
org = conn.execute("SELECT * FROM org_settings WHERE id = 1").fetchone()

qp_token = st.query_params.get("report_token", "")
if qp_token and hmac.compare_digest(str(qp_token), org["mgmt_report_token"]):
    bals = compute_balances(conn)
    logo_uri = get_logo_data_uri(org)
    if logo_uri:
        st.image(logo_uri, width=120)
    st.markdown(f'<div class="hdr"><h3 style="margin:0;">{html.escape(org["name"])} — تقارير الإدارة (قراءة فقط)</h3></div>', unsafe_allow_html=True)
    c1, c2, c3 = st.columns(3)
    c1.metric("الصندوق (1101)", f"{bals.get('1101', 0):,.2f} {CURRENCY}")
    c2.metric("البنك (1102)", f"{bals.get('1102', 0):,.2f} {CURRENCY}")
    c3.metric("الشبكة / نقاط البيع (1103)", f"{bals.get('1103', 0):,.2f} {CURRENCY}")
    render_classic_report_table(build_trial_balance(conn, bals), "لا توجد حسابات", show_total_nums=True)
    st.stop()

st.session_state.setdefault("user", None)
st.session_state.setdefault("nav_key", "dashboard")
st.session_state.setdefault("pending_nav", None)
st.session_state.setdefault("reports_tab", "tb")
st.session_state.setdefault("pending_reports_tab", None)

if st.session_state.user is None:
    logo_uri = get_logo_data_uri(org)
    if logo_uri:
        st.image(logo_uri, width=110)
    st.markdown(f'<div class="hdr"><h3 style="margin:0;">🏛️ {html.escape(org["name"])}</h3><small>قاعدة البيانات: {html.escape(DB_PATH)}</small></div>', unsafe_allow_html=True)
    st.info("الدخول: `admin` / `Admin@12345` أو `accountant` / `Accountant@12345`")
    with st.form("login"):
        u = st.text_input("اسم المستخدم", value="admin")
        p = st.text_input("كلمة المرور", value="Admin@12345", type="password")
        if st.form_submit_button("دخول", use_container_width=True):
            row = conn.execute("SELECT * FROM users WHERE username = ? AND active = 1", (u.strip(),)).fetchone()
            if row and verify_pw(p, row["password_hash"]):
                st.session_state.user = dict(row)
                st.rerun()
            else:
                st.error("بيانات الدخول غير صحيحة.")
    st.stop()

user = st.session_state.user

# تطبيق أي انتقال برمجي قبل إنشاء عناصر Radio لتجنب تعارض session_state
nav_keys = [k for k, _ in NAV]
if st.session_state.pending_nav in nav_keys:
    st.session_state.nav_key = st.session_state.pending_nav
    st.session_state.sidebar_nav_radio = st.session_state.pending_nav
    st.session_state.pending_nav = None

rep_keys = ["tb", "led", "inc", "bs"]
if st.session_state.pending_reports_tab in rep_keys:
    st.session_state.reports_tab = st.session_state.pending_reports_tab
    st.session_state.reports_selector_radio = st.session_state.pending_reports_tab
    st.session_state.pending_reports_tab = None

with st.sidebar:
    logo_uri = get_logo_data_uri(org)
    if logo_uri:
        st.image(logo_uri, width=112)
    st.markdown(f"### 🏛️ {org['name']}")
    current_idx = nav_keys.index(st.session_state.nav_key) if st.session_state.nav_key in nav_keys else 0
    nav = st.radio(
        "القائمة",
        nav_keys,
        index=current_idx,
        format_func=lambda k: NAV_LABELS[k],
        key="sidebar_nav_radio",
    )
    st.session_state.nav_key = nav
    if st.button("🚪 تسجيل الخروج", use_container_width=True):
        st.session_state.user = None
        st.rerun()

bals = compute_balances(conn)
st.markdown(
    f'<div class="hdr"><h3 style="margin:0;">{html.escape(NAV_LABELS[nav])}</h3><span style="font-size:13px;color:#334155;font-weight:900;">{html.escape(org["name"])}</span></div>',
    unsafe_allow_html=True,
)

if nav == "dashboard":
    rev = sum(b for k, b in bals.items() if k.startswith("4"))
    exp = sum(b for k, b in bals.items() if k.startswith("5"))
    assets_tot = sum(b for k, b in bals.items() if k.startswith("1"))

    top_f1, top_f2, top_f3 = st.columns([3.2, 1.2, 1.2])
    dash_q = top_f1.text_input("بحث سريع في الحركات والعملاء", placeholder="البحث في الحسابات والعملاء والقيود...", key="dash_search")
    d_from = top_f2.date_input("من تاريخ", value=date(date.today().year, 1, 1), key="dash_from")
    d_to = top_f3.date_input("إلى تاريخ", value=date.today(), key="dash_to")

    st.markdown(
        f"""
        <div class="kpi-row">
            <div class="kpi-card kpi-teal">
                <div><div class="kpi-label">الصندوق (1101)</div><div class="kpi-val">{bals.get('1101', 0):,.2f} {CURRENCY}</div></div>
                <div class="kpi-ico">👛</div>
            </div>
            <div class="kpi-card kpi-blue">
                <div><div class="kpi-label">البنك (1102)</div><div class="kpi-val">{bals.get('1102', 0):,.2f} {CURRENCY}</div></div>
                <div class="kpi-ico">🏦</div>
            </div>
            <div class="kpi-card kpi-navy">
                <div><div class="kpi-label">الشبكة / نقاط البيع (1103)</div><div class="kpi-val">{bals.get('1103', 0):,.2f} {CURRENCY}</div></div>
                <div class="kpi-ico">💳</div>
            </div>
            <div class="kpi-card kpi-indigo">
                <div><div class="kpi-label">صافي الربح</div><div class="kpi-val">{rev - exp:,.2f} {CURRENCY}</div></div>
                <div class="kpi-ico">📈</div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    ch1, ch2 = st.columns([1.35, 1])
    with ch1:
        st.markdown('<div class="panel-card"><div class="panel-title">📊 الأرباح والخسائر (الإيرادات مقابل المصروفات)</div>', unsafe_allow_html=True)
        df_jv_m = pd.read_sql_query(
            "SELECT j_date, debit_code, credit_code, amount FROM journal_entries WHERE status='Posted' AND j_date BETWEEN ? AND ?",
            conn,
            params=(d_from.isoformat(), d_to.isoformat()),
        )
        if df_jv_m.empty:
            st.caption("لا توجد حركات مرحلة في الفترة المحددة — عرض ملخص الفترة الحالي.")
            df_bar = pd.DataFrame({"الإيرادات": [rev], "المصروفات": [exp]}, index=["الفترة"])
        else:
            df_jv_m["month"] = df_jv_m["j_date"].astype(str).str.slice(0, 7)
            months_sorted = sorted(df_jv_m["month"].unique())
            bar_rows = []
            for m in months_sorted:
                sub = df_jv_m[df_jv_m["month"] == m]
                m_rev = float(sub[sub["credit_code"].astype(str).str.startswith("4")]["amount"].sum())
                m_exp = float(sub[sub["debit_code"].astype(str).str.startswith("5")]["amount"].sum())
                bar_rows.append({"الشهر": m, "الإيرادات": m_rev, "المصروفات": m_exp})
            df_bar = pd.DataFrame(bar_rows).set_index("الشهر")
        st.bar_chart(df_bar, height=225)
        st.markdown("</div>", unsafe_allow_html=True)

    with ch2:
        st.markdown('<div class="panel-card"><div class="panel-title">⚖️ الميزانية العمومية وتوزيع الأصول</div>', unsafe_allow_html=True)
        cash_pos = max(0.0, bals.get("1101", 0.0))
        bank_pos = max(0.0, bals.get("1102", 0.0))
        pos_pos = max(0.0, bals.get("1103", 0.0))
        rec_pos = max(0.0, bals.get("1201", 0.0))
        parts_sum = cash_pos + bank_pos + pos_pos + rec_pos
        if parts_sum > 0:
            p1 = cash_pos / parts_sum * 100.0
            p2 = p1 + bank_pos / parts_sum * 100.0
            p3 = p2 + pos_pos / parts_sum * 100.0
            grad = f"conic-gradient(#0D9488 0% {p1:.1f}%,#0284C7 {p1:.1f}% {p2:.1f}%,#F59E0B {p2:.1f}% {p3:.1f}%,#6366F1 {p3:.1f}% 100%)"
        else:
            grad = "conic-gradient(#CBD5E1 0% 100%)"
        donut_html = f"""
        <div style="display:flex;align-items:center;justify-content:space-around;gap:14px;padding:8px 0;font-family:'Cairo',sans-serif;font-weight:800;" dir="rtl">
            <div style="position:relative;width:164px;height:164px;border-radius:50%;background:{grad};display:flex;align-items:center;justify-content:center;flex-shrink:0;">
                <div style="width:110px;height:110px;border-radius:50%;background:#FFFFFF;display:flex;flex-direction:column;align-items:center;justify-content:center;text-align:center;">
                    <span style="font-size:11px;color:#475569;font-weight:800;">إجمالي الأصول</span>
                    <strong style="font-size:14.5px;color:#0B1F33;font-weight:900;">{assets_tot:,.0f}</strong>
                    <span style="font-size:10.5px;color:#475569;font-weight:800;">{CURRENCY}</span>
                </div>
            </div>
            <div style="font-size:13.5px;line-height:2.05;color:#0B1F33;font-weight:800;">
                <div><span style="color:#0D9488;">●</span> الصندوق: <strong>{cash_pos:,.2f}</strong></div>
                <div><span style="color:#0284C7;">●</span> البنك: <strong>{bank_pos:,.2f}</strong></div>
                <div><span style="color:#F59E0B;">●</span> الشبكة: <strong>{pos_pos:,.2f}</strong></div>
                <div><span style="color:#6366F1;">●</span> ذمم العملاء: <strong>{rec_pos:,.2f}</strong></div>
            </div>
        </div>
        """
        components.html(donut_html, height=225)
        st.markdown("</div>", unsafe_allow_html=True)

    bot1, bot2 = st.columns([1.25, 1])
    with bot1:
        st.markdown('<div class="panel-card"><div class="panel-title">🕒 أحدث الحركات</div>', unsafe_allow_html=True)
        q_sql = ""
        params_q: list[object] = []
        if dash_q.strip():
            q_sql = " AND (jv_no LIKE ? OR description LIKE ?)"
            like_q = f"%{dash_q.strip()}%"
            params_q = [like_q, like_q]
        df_recent = pd.read_sql_query(
            f"""SELECT j_date AS "التاريخ", description AS "البيان", source_type AS "النوع", amount AS "المبلغ"
                FROM journal_entries WHERE status='Posted'{q_sql} ORDER BY id DESC LIMIT 6""",
            conn,
            params=params_q,
        )
        if not df_recent.empty:
            src_map = {"voucher": "سند", "partner_capital": "رأس مال", "partner_draw": "مسحوبات", "manual": "قيد عام"}
            df_recent["النوع"] = df_recent["النوع"].map(lambda s: src_map.get(s, s))
        render_classic_report_table(df_recent, "لا توجد حركات حديثة")
        st.markdown("</div>", unsafe_allow_html=True)

    with bot2:
        st.markdown('<div class="panel-card"><div class="panel-title">📑 التقارير المتاحة</div>', unsafe_allow_html=True)
        r_c1, r_c2 = st.columns(2)
        if r_c1.button("ميزان المراجعة", use_container_width=True, key="qr_tb"):
            st.session_state.pending_nav = "reports"
            st.session_state.pending_reports_tab = "tb"
            st.rerun()
        if r_c2.button("الأرباح والخسائر", use_container_width=True, key="qr_inc"):
            st.session_state.pending_nav = "reports"
            st.session_state.pending_reports_tab = "inc"
            st.rerun()
        r_c3, r_c4 = st.columns(2)
        if r_c3.button("المركز المالي", use_container_width=True, key="qr_bs"):
            st.session_state.pending_nav = "reports"
            st.session_state.pending_reports_tab = "bs"
            st.rerun()
        if r_c4.button("تقرير الشركاء", use_container_width=True, key="qr_pt"):
            st.session_state.pending_nav = "partners"
            st.rerun()
        st.markdown("</div>", unsafe_allow_html=True)

    st.divider()
    st.subheader("📊 تقرير الربح من المدفوع موزع على الشركاء")
    dash_pct = st.number_input("نسبة الربح التقديري من المدفوع (عند عدم تسجيل ربح صريح %)", min_value=0.0, max_value=100.0, value=100.0, step=1.0, key="dash_profit_pct")
    df_cust_d, df_pt_sum_d, _ = build_customer_profit_reports(conn, fallback_profit_pct=float(dash_pct))
    if dash_q.strip() and not df_cust_d.empty:
        q = dash_q.strip()
        df_cust_d = df_cust_d[
            df_cust_d["العميل"].astype(str).str.contains(q, case=False, na=False)
            | df_cust_d["الرمز"].astype(str).str.contains(q, case=False, na=False)
        ]
    render_classic_report_table(df_cust_d, "لا توجد بيانات ربح للعملاء", show_total_nums=True)
    if not df_pt_sum_d.empty:
        st.markdown("**ملخص وإجمالي مجموع حصص كل شريك**")
        render_classic_report_table(df_pt_sum_d, "لا يوجد شركاء", show_total_nums=True)
    if not df_cust_d.empty:
        st.download_button("⬇️ تصدير تقرير الربح من المدفوع (CSV)", df_cust_d.to_csv(index=False).encode("utf-8-sig"), "تقرير_التحكم_الربح_من_المدفوع.csv", "text/csv")
        tot_shares_all = float(df_pt_sum_d["إجمالي الحصص"].sum()) if not df_pt_sum_d.empty else 0.0
        tot_profit_due = float(df_pt_sum_d["صافي مستحق الأرباح"].sum()) if not df_pt_sum_d.empty else 0.0
        tot_equity_due = float(df_pt_sum_d["إجمالي الحقوق (رأس المال + أرباح - مسحوبات)"].sum()) if not df_pt_sum_d.empty else 0.0
        dash_p1 = (
            f"<p><strong>إجمالي الحصص الموزعة: {tot_shares_all:,.2f} {CURRENCY} | صافي مستحق الأرباح: {tot_profit_due:,.2f} {CURRENCY} | إجمالي الحقوق: {tot_equity_due:,.2f} {CURRENCY}</strong></p>"
            "<h4>ملخص وإجمالي مجموع حصص كل شريك</h4>" + df_to_html_table(df_pt_sum_d)
        )
        dash_p2 = "<h4>الربح من المدفوع لكل عميل (مع تواريخ العمليات)</h4>" + df_to_html_table(df_cust_d)
        components.html(render_printable_sheet("تقرير الربح من المدفوع موزع على الشركاء", org, dash_p1, page2_html=dash_p2), height=440, scrolling=True)

    st.divider()
    st.subheader("آخر كشوف الأهلية")
    df_a = pd.read_sql_query(
        """SELECT id AS "م", created_at AS "التاريخ والوقت", customer_name AS "العميل",
                  provider_kind AS "نوع الجهة", provider_name AS "الجهة", status_text AS "الحالة",
                  estimated_amount AS "المبلغ التقديري", monthly_installment AS "القسط الشهري",
                  total_profit AS "ربح التمويل"
           FROM assessments ORDER BY id DESC LIMIT 15""",
        conn,
    )
    render_classic_report_table(df_a, "لا توجد كشوف أهلية مسجلة")

elif nav == "customers":
    df_c = pd.read_sql_query("SELECT * FROM customers ORDER BY id DESC", conn)
    df_c_view = df_c.rename(columns={
        "id": "م", "code": "الرمز", "name": "الاسم", "phone": "الجوال", "sector": "القطاع",
        "salary": "ال
