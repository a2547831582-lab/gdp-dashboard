import base64
import hashlib
import hmac
import os
import re
import secrets
import shutil
import sqlite3
import urllib.parse
from datetime import date, datetime
from pathlib import Path

import pandas as pd
import streamlit as st

st.set_page_config(
    page_title="مكتب ضمان السداد لتحصيل الديون",
    page_icon="🏛️",
    layout="wide",
    initial_sidebar_state="expanded",
)

BASE_DIR = Path(__file__).resolve().parent
DEFAULT_DB_PATH = str(BASE_DIR / "data" / "sadad_guarantee.db")
DB_PATH = os.environ.get("SADAD_DB_PATH", DEFAULT_DB_PATH)
BACKUP_DIR = Path(os.environ.get("SADAD_BACKUP_DIR", str(Path(DB_PATH).parent / "backups")))
BACKUP_RETENTION_DAYS = int(os.environ.get("SADAD_BACKUP_RETENTION_DAYS", "30"))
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
    ("البنك العربي الوطني", "التمويل الشخصي", 0.45, 0.3333, 5000.0, 4.70, 60, 1.0, 5000.0, 2500000.0),
    ("بنك الجزيرة", "التمويل الشخصي", 0.45, 0.3333, 4500.0, 4.55, 60, 1.0, 5000.0, 1500000.0),
]

FINANCE_SEED = [
    ("إمكان (Emkan)", "التمويل الشخصي الفوري", 0.45, 0.3333, 4000.0, 7.90, 60, 1.0, 5000.0, 2500000.0),
    ("جيني (Jeeny)", "تمويل شخصي مرن", 0.45, 0.3333, 4000.0, 8.40, 48, 1.0, 5000.0, 1500000.0),
    ("جيبي للتمويل (Jeby) - كاش", "تمويل كاش فوري", 0.45, 0.3333, 4000.0, 18.00, 36, 1.0, 500.0, 50000.0),
    ("جيبي للتمويل (Jeby) - شخصي", "تمويل شخصي", 0.45, 0.3333, 4000.0, 14.20, 60, 1.0, 3000.0, 300000.0),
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
    return f"https://wa.me/{clean}?text={encoded_text}" if clean else f"https://wa.me/?text={encoded_text}"


def migrate_legacy_tmp_db(target_db: Path) -> None:
    legacy_db = Path("/tmp/sadad_guarantee_zero.db")
    if not target_db.exists() and legacy_db.exists() and legacy_db.stat().st_size > 0:
        target_db.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(legacy_db, target_db)


@st.cache_resource
def get_conn(db_path: str) -> sqlite3.Connection:
    target = Path(db_path)
    target.parent.mkdir(parents=True, exist_ok=True)
    migrate_legacy_tmp_db(target)

    conn = sqlite3.connect(str(target), timeout=30.0, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("PRAGMA synchronous=NORMAL;")
    conn.execute("PRAGMA busy_timeout=30000;")
    conn.execute("PRAGMA foreign_keys=ON;")
    return conn


def run_daily_backup(conn: sqlite3.Connection, force: bool = False) -> Path | None:
    BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    today_str = date.today().strftime("%Y-%m-%d")
    backup_file = BACKUP_DIR / f"sadad_backup_{today_str}.db"
    if backup_file.exists() and not force:
        return backup_file

    tmp_file = BACKUP_DIR / f".tmp_{today_str}_{os.getpid()}.db"
    dst = sqlite3.connect(str(tmp_file))
    try:
        conn.backup(dst)
    finally:
        dst.close()
    os.replace(tmp_file, backup_file)

    cutoff_ts = datetime.now().timestamp() - (BACKUP_RETENTION_DAYS * 86400)
    for f in BACKUP_DIR.glob("sadad_backup_*.db"):
        if f.stat().st_mtime < cutoff_ts:
            f.unlink(missing_ok=True)
    return backup_file


def list_backups() -> list[dict]:
    if not BACKUP_DIR.exists():
        return []
    files = sorted(BACKUP_DIR.glob("sadad_backup_*.db"), key=lambda p: p.stat().st_mtime, reverse=True)
    return [
        {
            "name": p.name,
            "path": p,
            "size_kb": round(p.stat().st_size / 1024, 1),
            "modified": datetime.fromtimestamp(p.stat().st_mtime).strftime("%Y-%m-%d %H:%M"),
        }
        for p in files
    ]


def verify_sqlite_integrity(db_file: Path) -> tuple[bool, str]:
    if not db_file.exists() or db_file.stat().st_size == 0:
        return False, "الملف غير موجود أو فارغ."
    conn = sqlite3.connect(str(db_file), timeout=15.0)
    try:
        row = conn.execute("PRAGMA integrity_check;").fetchone()
        msg = str(row[0]) if row else "unknown"
        return (msg.lower() == "ok"), msg
    except sqlite3.Error as exc:
        return False, str(exc)
    finally:
        conn.close()


def record_restore_audit(conn: sqlite3.Connection, actor: str, backup_name: str, status: str, details: str) -> None:
    conn.execute(
        """INSERT INTO restore_audit_log (restored_at, actor, backup_name, status, details)
           VALUES (?, ?, ?, ?, ?)""",
        (datetime.now().strftime("%Y-%m-%d %H:%M:%S"), actor, backup_name, status, details),
    )
    conn.commit()


def restore_backup_safely(backup_file: Path, active_conn: sqlite3.Connection, actor: str) -> tuple[bool, str]:
    ok, msg = verify_sqlite_integrity(backup_file)
    if not ok:
        record_restore_audit(active_conn, actor, backup_file.name, "FAILED", f"فحص السلامة: {msg}")
        return False, f"فشل فحص سلامة النسخة: {msg}"

    BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    safety_name = f"sadad_backup_pre_restore_{datetime.now().strftime('%Y%m%d_%H%M%S')}.db"
    safety_path = BACKUP_DIR / safety_name
    dst_safety = sqlite3.connect(str(safety_path))
    try:
        active_conn.backup(dst_safety)
    finally:
        dst_safety.close()

    target_db = Path(DB_PATH)
    target_db.parent.mkdir(parents=True, exist_ok=True)
    src = sqlite3.connect(str(backup_file))
    dst = sqlite3.connect(str(target_db))
    try:
        src.backup(dst)
    finally:
        src.close()
        dst.close()

    for suffix in ("-wal", "-shm"):
        sidecar = Path(f"{target_db}{suffix}")
        if sidecar.exists():
            sidecar.unlink(missing_ok=True)

    active_conn.close()
    st.cache_resource.clear()

    new_conn = get_conn(DB_PATH)
    record_restore_audit(new_conn, actor, backup_file.name, "SUCCESS", f"نسخة أمان: {safety_name}")
    return True, f"تمت الاستعادة بنجاح. حُفظت نسخة أمان سابقة باسم: {safety_name}"


def init_db(conn: sqlite3.Connection) -> None:
    cur = conn.cursor()
    cur.executescript(
        """
        CREATE TABLE IF NOT EXISTS org_settings (
            id INTEGER PRIMARY KEY CHECK (id = 1),
            name TEXT NOT NULL, cr_number TEXT NOT NULL, phone TEXT NOT NULL,
            address TEXT NOT NULL, mgmt_report_token TEXT NOT NULL, logo_base64 TEXT DEFAULT ''
        );
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL, password_hash TEXT NOT NULL,
            role TEXT NOT NULL, active INTEGER NOT NULL DEFAULT 1, must_change_pw INTEGER NOT NULL DEFAULT 0
        );
        CREATE TABLE IF NOT EXISTS accounts (
            code TEXT PRIMARY KEY, name TEXT NOT NULL, acc_type TEXT NOT NULL,
            bal_type TEXT NOT NULL, opening_bal REAL NOT NULL DEFAULT 0.0
        );
        CREATE TABLE IF NOT EXISTS providers (
            id INTEGER PRIMARY KEY AUTOINCREMENT, kind TEXT NOT NULL, name TEXT UNIQUE NOT NULL,
            product TEXT NOT NULL, gov_dbr REAL NOT NULL DEFAULT 0.45, priv_dbr REAL NOT NULL DEFAULT 0.3333,
            min_salary REAL NOT NULL DEFAULT 4000.0, apr REAL NOT NULL DEFAULT 5.0,
            max_months INTEGER NOT NULL DEFAULT 60, fee_pct REAL NOT NULL DEFAULT 1.0,
            fee_cap REAL NOT NULL DEFAULT 5000.0, max_amount REAL NOT NULL DEFAULT 1000000.0,
            active INTEGER NOT NULL DEFAULT 1
        );
        CREATE TABLE IF NOT EXISTS customers (
            id INTEGER PRIMARY KEY AUTOINCREMENT, code TEXT UNIQUE NOT NULL, name TEXT NOT NULL,
            phone TEXT NOT NULL, sector TEXT NOT NULL, salary REAL NOT NULL DEFAULT 0.0,
            installments REAL NOT NULL DEFAULT 0.0, obligations REAL NOT NULL DEFAULT 0.0,
            simah TEXT NOT NULL DEFAULT 'منتظم', total_debt REAL NOT NULL DEFAULT 0.0,
            paid_amount REAL NOT NULL DEFAULT 0.0, entry_date TEXT DEFAULT '', notes TEXT DEFAULT ''
        );
        CREATE TABLE IF NOT EXISTS vouchers (
            id INTEGER PRIMARY KEY AUTOINCREMENT, voucher_no TEXT UNIQUE NOT NULL, kind TEXT NOT NULL,
            v_date TEXT NOT NULL, party TEXT NOT NULL, amount REAL NOT NULL, method TEXT NOT NULL,
            acc_code TEXT NOT NULL, offset_code TEXT NOT NULL, description TEXT DEFAULT '',
            status TEXT NOT NULL DEFAULT 'Draft', created_by TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS journal_entries (
            id INTEGER PRIMARY KEY AUTOINCREMENT, jv_no TEXT UNIQUE NOT NULL, j_date TEXT NOT NULL,
            debit_code TEXT NOT NULL, credit_code TEXT NOT NULL, amount REAL NOT NULL,
            description TEXT DEFAULT '', source_type TEXT NOT NULL DEFAULT 'manual',
            source_voucher_id INTEGER, source_partner_id INTEGER,
            status TEXT NOT NULL DEFAULT 'Posted', created_by TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS partners (
            id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL, phone TEXT NOT NULL,
            share_pct REAL NOT NULL, capital REAL NOT NULL DEFAULT 0.0, withdrawn REAL NOT NULL DEFAULT 0.0,
            capital_acc_code TEXT NOT NULL DEFAULT '3100', draw_acc_code TEXT NOT NULL DEFAULT '3200'
        );
        CREATE TABLE IF NOT EXISTS restore_audit_log (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            restored_at TEXT NOT NULL, actor TEXT NOT NULL, backup_name TEXT NOT NULL,
            status TEXT NOT NULL, details TEXT DEFAULT ''
        );
        """
    )

    if cur.execute("SELECT COUNT(*) FROM org_settings").fetchone()[0] == 0:
        cur.execute(
            "INSERT INTO org_settings (id, name, cr_number, phone, address, mgmt_report_token, logo_base64) VALUES (1, ?, ?, ?, ?, ?, '')",
            ("مكتب ضمان السداد لتحصيل الديون", "1010887766", "0500000000", "الرياض", secrets.token_urlsafe(12)),
        )
    if cur.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 0:
        cur.executemany(
            "INSERT INTO users (username, password_hash, role, active, must_change_pw) VALUES (?, ?, ?, 1, 0)",
            [("admin", hash_pw("Admin@12345"), "مدير النظام"), ("accountant", hash_pw("Accountant@12345"), "محاسب")],
        )
    if cur.execute("SELECT COUNT(*) FROM accounts").fetchone()[0] == 0:
        cur.executemany("INSERT INTO accounts (code, name, acc_type, bal_type, opening_bal) VALUES (?, ?, ?, ?, ?)", COA_SEED)
    if cur.execute("SELECT COUNT(*) FROM providers").fetchone()[0] == 0:
        for row in BANKS_SEED:
            cur.execute("INSERT INTO providers (kind, name, product, gov_dbr, priv_dbr, min_salary, apr, max_months, fee_pct, fee_cap, max_amount, active) VALUES ('bank', ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1)", row)
        for row in FINANCE_SEED:
            cur.execute("INSERT INTO providers (kind, name, product, gov_dbr, priv_dbr, min_salary, apr, max_months, fee_pct, fee_cap, max_amount, active) VALUES ('finance', ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1)", row)
    if cur.execute("SELECT COUNT(*) FROM partners").fetchone()[0] == 0:
        for name, phone, share_pct, capital, withdrawn in DEFAULT_PARTNERS_SEED:
            cur.execute("INSERT INTO partners (name, phone, share_pct, capital, withdrawn) VALUES (?,?,?,?,?)", (name, phone, share_pct, capital, withdrawn))
    conn.commit()


def _allocate_partner_shares(amount: float, partner_rows: list[sqlite3.Row]) -> list[float]:
    if not partner_rows or amount == 0.0:
        return [0.0 for _ in partner_rows]
    total_pct = sum(float(pt["share_pct"] or 0.0) for pt in partner_rows)
    if total_pct <= 0:
        return [0.0 for _ in partner_rows]
    shares = [round(amount * (float(pt["share_pct"] or 0.0) / total_pct), 2) for pt in partner_rows]
    diff = round(amount - sum(shares), 2)
    if diff != 0.0:
        max_idx = max(range(len(partner_rows)), key=lambda i: float(partner_rows[i]["share_pct"] or 0.0))
        shares[max_idx] = round(shares[max_idx] + diff, 2)
    return shares


def render_backup_settings_section(conn: sqlite3.Connection, current_user: dict) -> None:
    st.subheader("النسخ الاحتياطي واستعادة قاعدة البيانات")
    is_admin = current_user.get("role") == "مدير النظام"

    if st.button("أخذ نسخة احتياطية الآن", type="primary"):
        saved = run_daily_backup(conn, force=True)
        st.success(f"تم إنشاء النسخة: {saved.name}" if saved else "تعذر إنشاء النسخة.")
        st.rerun()

    backups = list_backups()
    if not backups:
        st.info("لا توجد نسخ احتياطية يومية محفوظة حتى الآن.")
        return

    st.dataframe(
        pd.DataFrame([{"الملف": b["name"], "تاريخ التعديل": b["modified"], "الحجم (KB)": b["size_kb"]} for b in backups]),
        use_container_width=True,
        hide_index=True,
    )

    selected_name = st.selectbox("اختر نسخة للتنزيل أو الاستعادة", [b["name"] for b in backups])
    selected = next(b for b in backups if b["name"] == selected_name)

    st.download_button(
        label="تنزيل النسخة المحددة",
        data=selected["path"].read_bytes(),
        file_name=selected["name"],
        mime="application/octet-stream",
    )

    if not is_admin:
        st.warning("استعادة قاعدة البيانات متاحة لدور مدير النظام فقط.")
    else:
        confirm = st.checkbox("أؤكد استبدال البيانات الحالية بهذه النسخة (سيتم حفظ نسخة أمان تلقائية أولًا)")
        if st.button("استعادة آمنة لقاعدة البيانات", disabled=not confirm):
            ok, msg = restore_backup_safely(selected["path"], conn, current_user.get("username", "admin"))
            (st.success if ok else st.error)(msg)
            if ok:
                st.rerun()

    audit_rows = conn.execute(
        "SELECT restored_at, actor, backup_name, status, details FROM restore_audit_log ORDER BY id DESC LIMIT 20"
    ).fetchall()
    if audit_rows:
        st.caption("سجل عمليات الاستعادة")
        st.dataframe(pd.DataFrame([dict(r) for r in audit_rows]), use_container_width=True, hide_index=True)
