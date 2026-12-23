import hashlib
import hmac
import os
import secrets
import shutil
import sqlite3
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

KIND_AR = {"receipt": "سند قبض", "payment": "سند صرف"}
STATUS_AR = {"Draft": "مسودة", "Posted": "مرحّل", "Cancelled": "ملغي"}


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


def init_db(conn: sqlite3.Connection) -> None:
    cur = conn.cursor()
    cur.executescript(
        """
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            role TEXT NOT NULL,
            active INTEGER NOT NULL DEFAULT 1
        );
        CREATE TABLE IF NOT EXISTS accounts (
            code TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            acc_type TEXT NOT NULL,
            bal_type TEXT NOT NULL,
            opening_bal REAL NOT NULL DEFAULT 0.0
        );
        CREATE TABLE IF NOT EXISTS partners (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            share_pct REAL NOT NULL,
            capital REAL NOT NULL DEFAULT 0.0,
            withdrawn REAL NOT NULL DEFAULT 0.0
        );
        CREATE TABLE IF NOT EXISTS journal_entries (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            jv_no TEXT UNIQUE NOT NULL,
            j_date TEXT NOT NULL,
            debit_code TEXT NOT NULL,
            credit_code TEXT NOT NULL,
            amount REAL NOT NULL,
            description TEXT DEFAULT '',
            status TEXT NOT NULL DEFAULT 'Posted'
        );
        CREATE TABLE IF NOT EXISTS restore_audit_log (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            restored_at TEXT NOT NULL,
            actor TEXT NOT NULL,
            backup_name TEXT NOT NULL,
            status TEXT NOT NULL,
            details TEXT DEFAULT ''
        );
        """
    )
    if cur.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 0:
        cur.executemany(
            "INSERT INTO users (username, password_hash, role, active) VALUES (?, ?, ?, 1)",
            [
                ("admin", hash_pw("Admin@12345"), "مدير النظام"),
                ("accountant", hash_pw("Accountant@12345"), "محاسب"),
            ],
        )
    if cur.execute("SELECT COUNT(*) FROM accounts").fetchone()[0] == 0:
        cur.executemany(
            "INSERT INTO accounts (code, name, acc_type, bal_type, opening_bal) VALUES (?, ?, ?, ?, ?)",
            [
                ("1101", "الصندوق الرئيسي", "أصول", "مدين", 0.0),
                ("1102", "البنك الرئيسي", "أصول", "مدين", 0.0),
                ("3100", "رأس المال", "حقوق ملكية", "دائن", 0.0),
                ("3200", "مسحوبات الشركاء", "حقوق ملكية", "مدين", 0.0),
            ],
        )
    conn.commit()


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

    st.cache_resource.clear()
    new_conn = get_conn(DB_PATH)
    init_db(new_conn)
    record_restore_audit(new_conn, actor, backup_file.name, "SUCCESS", f"نسخة أمان: {safety_name}")
    return True, f"تمت الاستعادة بنجاح. حُفظت نسخة أمان سابقة باسم: {safety_name}"


def login_box(conn: sqlite3.Connection) -> dict | None:
    if "user" in st.session_state:
        return st.session_state["user"]

    st.title("تسجيل الدخول — مكتب ضمان السداد")
    with st.form("login_form"):
        username = st.text_input("اسم المستخدم").strip()
        password = st.text_input("كلمة المرور", type="password")
        submitted = st.form_submit_button("دخول")

    if submitted:
        row = conn.execute(
            "SELECT username, password_hash, role, active FROM users WHERE username = ?",
            (username,),
        ).fetchone()
        if row and int(row["active"]) == 1 and verify_pw(password, row["password_hash"]):
            st.session_state["user"] = {"username": row["username"], "role": row["role"]}
            st.rerun()
        else:
            st.error("بيانات الدخول غير صحيحة.")
    return None


def render_backup_settings_section(conn: sqlite3.Connection, current_user: dict) -> None:
    st.subheader("النسخ الاحتياطي واستعادة قاعدة البيانات")
    st.caption(f"مسار قاعدة البيانات الحالي: `{DB_PATH}`")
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
                st.session_state["restore_done"] = True
                st.rerun()

    audit_rows = conn.execute(
        "SELECT restored_at, actor, backup_name, status, details FROM restore_audit_log ORDER BY id DESC LIMIT 20"
    ).fetchall()
    if audit_rows:
        st.caption("سجل عمليات الاستعادة")
        st.dataframe(pd.DataFrame([dict(r) for r in audit_rows]), use_container_width=True, hide_index=True)


def main() -> None:
    conn = get_conn(DB_PATH)
    init_db(conn)

    if not st.session_state.get("daily_backup_checked"):
        run_daily_backup(conn, force=False)
        st.session_state["daily_backup_checked"] = True

    user = login_box(conn)
    if not user:
        return

    with st.sidebar:
        st.write(f"المستخدم: **{user['username']}** ({user['role']})")
        page = st.radio("القائمة", ["الإعدادات والنسخ الاحتياطي", "الحسابات"])
        if st.button("تسجيل الخروج"):
            st.session_state.pop("user", None)
            st.rerun()

    if page == "الإعدادات والنسخ الاحتياطي":
        render_backup_settings_section(conn, user)
    else:
        st.subheader("شجرة الحسابات")
        rows = conn.execute("SELECT code, name, acc_type, bal_type, opening_bal FROM accounts ORDER BY code").fetchall()
        st.dataframe(pd.DataFrame([dict(r) for r in rows]), use_container_width=True, hide_index=True)


if __name__ == "__main__":
    main()
