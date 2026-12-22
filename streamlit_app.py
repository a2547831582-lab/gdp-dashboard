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
    ("البنك العربي الوطني", "التمويل الشخصي", 0.45, 0.3333, 5000.0, 4.70, 60, 1.0, 5000.0, 2500000.0),
    ("بنك الجزيرة", "التمويل الشخصي", 0.45, 0.3333, 4500.0, 4.55, 60, 1.0, 5000.0, 1500000.0),
]

FINANCE_SEED = [
    ("إمكان (Emkan)", "التمويل الشخصي الفوري", 0.45, 0.3333, 4000.0, 7.90, 60, 1.0, 5000.0, 2500000.0),
    ("جيني (Jeeny)", "تمويل شخصي مرن", 0.45, 0.3333, 4000.0, 8.40, 48, 1.0, 5000.0, 1500000.0),
    ("جيبي للتمويل (Jeby)", "تمويل شخصي رقمي", 0.45, 0.3333, 4000.0, 7.75, 60, 1.0, 5000.0, 1500000.0),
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

CLASSIC_ICONS: dict[str, str] = {
    "dashboard": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="3" y="3" width="8" height="8" rx="1.5"/><rect x="13" y="3" width="8" height="5" rx="1.5"/><rect x="13" y="10" width="8" height="11" rx="1.5"/><rect x="3" y="13" width="8" height="8" rx="1.5"/></svg>',
    "customers": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/><path d="M22 21v-2a4 4 0 0 0-3-3.87"/><path d="M16 3.13a4 4 0 0 1 0 7.75"/></svg>',
    "eligibility": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="4" y="2" width="16" height="20" rx="2"/><line x1="8" y1="6" x2="16" y2="6"/><line x1="8" y1="10" x2="16" y2="10"/><line x1="8" y1="14" x2="12" y2="14"/><line x1="8" y1="18" x2="12" y2="18"/></svg>',
    "providers": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M3 10h18"/><path d="M5 10v10"/><path d="M9 10v10"/><path d="M15 10v10"/><path d="M19 10v10"/><path d="M2 20h20"/><path d="M12 3 2 10h20L12 3z"/></svg>',
    "vouchers": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8"/><line x1="8" y1="13" x2="16" y2="13"/><line x1="8" y1="17" x2="13" y2="17"/></svg>',
    "treasury": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="2" y="5" width="20" height="14" rx="2"/><line x1="2" y1="10" x2="22" y2="10"/></svg>',
    "journals": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M4 19.5A2.5 2.5 0 0 1 6.5 17H20"/><path d="M6.5 2H20v20H6.5A2.5 2.5 0 0 1 4 19.5v-15A2.5 2.5 0 0 1 6.5 2z"/><line x1="8" y1="7" x2="16" y2="7"/></svg>',
    "accounts": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="5" r="2.5"/><circle cx="6" cy="18" r="2.5"/><circle cx="18" cy="18" r="2.5"/><path d="M12 7.5V12l-6 3.5"/><path d="M12 12l6 3.5"/></svg>',
    "reports": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M3 3v18h18"/><path d="M7 15l4-4 3 3 5-6"/></svg>',
    "partners": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M11 17l-2.5 2.5a2.12 2.12 0 0 1-3-3L9 13"/><path d="M13 7l2.5-2.5a2.12 2.12 0 0 1 3 3L15 11"/><path d="M8.5 12.5 15.5 5.5"/><path d="m14 14 5 5"/><path d="m5 5 4 4"/></svg>',
    "settings": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 1 1-2.83 2.83l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 0 1-4 0v-.09A1.65 1.65 0 0 0 9 19.4a1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 1 1-2.83-2.83l.06-.06a1.65 1.65 0 0 0 .33-1.82 1.65 1.65 0 0 0-1.51-1H3a2 2 0 0 1 0-4h.09A1.65 1.65 0 0 0 4.6 9a1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 1 1 2.83-2.83l.06.06a1.65 1.65 0 0 0 1.82.33H9a1.65 1.65 0 0 0 1-1.51V3a2 2 0 0 1 4 0v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 1 1 2.83 2.83l.06.06a1.65 1.65 0 0 0-.33 1.82V9a1.65 1.65 0 0 0 1.51 1H21a2 2 0 0 1 0 4h-.09a1.65 1.65 0 0 0-1.51 1z"/></svg>',
}

KINGDOM_TOWER_BG_SVG = """<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 1200 650' preserveAspectRatio='xMidYMax slice'>
  <defs>
    <linearGradient id='skyG' x1='0' y1='0' x2='0' y2='1'>
      <stop offset='0%' stop-color='#F5F3FF' stop-opacity='0.96'/>
      <stop offset='60%' stop-color='#EDE9FE' stop-opacity='0.90'/>
      <stop offset='100%' stop-color='#DDD6FE' stop-opacity='0.82'/>
    </linearGradient>
    <linearGradient id='towerG' x1='0' y1='0' x2='1' y2='0'>
      <stop offset='0%' stop-color='#4C1D95' stop-opacity='0.44'/>
      <stop offset='50%' stop-color='#6D28D9' stop-opacity='0.34'/>
      <stop offset='100%' stop-color='#3B0764' stop-opacity='0.46'/>
    </linearGradient>
  </defs>
  <rect width='1200' height='650' fill='url(#skyG)'/>
  <g stroke='#6D28D9' stroke-opacity='0.16' fill='none'>
    <line x1='0' y1='130' x2='1200' y2='130'/>
    <line x1='0' y1='260' x2='1200' y2='260'/>
    <line x1='0' y1='390' x2='1200' y2='390'/>
    <line x1='0' y1='520' x2='1200' y2='520'/>
  </g>
  <g fill='url(#towerG)' stroke='#4C1D95' stroke-opacity='0.48' stroke-width='2'>
    <path d='M515 650 L540 465 L565 285 L586 135 L596 58 L600 28 L604 58 L614 135 L635 285 L660 465 L685 650 Z'/>
    <path d='M555 298 Q600 222 645 298 Q600 264 555 298 Z' fill='#FAF5FF' fill-opacity='0.92'/>
    <rect x='575' y='342' width='50' height='12' rx='3' fill='#EDE9FE' fill-opacity='0.75'/>
    <rect x='564' y='418' width='72' height='14' rx='3' fill='#EDE9FE' fill-opacity='0.75'/>
    <rect x='550' y='502' width='100' height='16' rx='3' fill='#EDE9FE' fill-opacity='0.75'/>
  </g>
  <g fill='#5B21B6' fill-opacity='0.18'>
    <rect x='95' y='460' width='70' height='190' rx='4'/>
    <rect x='180' y='405' width='86' height='245' rx='4'/>
    <rect x='282' y='500' width='74' height='150' rx='4'/>
    <rect x='844' y='480' width='78' height='170' rx='4'/>
    <rect x='938' y='420' width='88' height='230' rx='4'/>
    <rect x='1040' y='495' width='74' height='155' rx='4'/>
  </g>
</svg>"""
KINGDOM_TOWER_BG_URI = "data:image/svg+xml;base64," + base64.b64encode(
    KINGDOM_TOWER_BG_SVG.encode("utf-8")
).decode("ascii")


def icon_svg(key: str, size: int = 17) -> str:
    raw = CLASSIC_ICONS.get(key, CLASSIC_ICONS["reports"])
    return f'<span class="c-ico" style="width:{size}px;height:{size}px;">{raw}</span>'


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


def ensure_default_providers(conn: sqlite3.Connection) -> None:
    cur = conn.cursor()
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
        return

    exists_jeby = cur.execute(
        "SELECT id FROM providers WHERE name LIKE '%جيبي%' OR name LIKE '%Jeby%' LIMIT 1"
    ).fetchone()
    if not exists_jeby:
        cur.execute(
            "INSERT INTO providers (kind, name, product, gov_dbr, priv_dbr, min_salary, apr, max_months, fee_pct, fee_cap, max_amount, active) VALUES ('finance', ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1)",
            ("جيبي للتمويل (Jeby)", "تمويل شخصي رقمي", 0.45, 0.3333, 4000.0, 7.75, 60, 1.0, 5000.0, 1500000.0),
        )
    else:
        cur.execute(
            "UPDATE providers SET kind='finance', active=1 WHERE id=?",
            (int(exists_jeby["id"]),),
        )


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

    ensure_default_providers(conn)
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


def audit_customer_profile(
    salary: float,
    installments: float,
    obligations: float,
    simah: str,
    sector: str,
    total_debt: float,
    paid_amount: float,
) -> list[str]:
    notes: list[str] = []
    sal = float(salary or 0.0)
    tot_obl = float(installments or 0.0) + float(obligations or 0.0)
    dbr_cap = 0.45 if sector in ("حكومي", "متقاعد") else 0.3333
    if sal > 0:
        dbr = tot_obl / sal
        if dbr > dbr_cap:
            notes.append(f"تحذير: نسبة التحمل ({dbr*100:.1f}%) تتجاوز الحد المسموح للقطاع ({dbr_cap*100:.1f}%).")
        else:
            notes.append(f"نسبة التحمل ضمن الحد ({dbr*100:.1f}% من {dbr_cap*100:.1f}%).")
    else:
        notes.append("تنبيه: الراتب المدخل 0 — يلزم إدخال الراتب لتدقيق الأهلية.")
    if simah == "متعثر":
        notes.append("تحذير: حالة سمة متعثر قد تمنع القبول الفوري.")
    if float(paid_amount or 0.0) > float(total_debt or 0.0) and float(total_debt or 0.0) > 0:
        notes.append("تنبيه: المدفوع أكبر من إجمالي الدين — راجع الدقة المحاسبية.")
    return notes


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
    if int(months) > int(p["max_months"]):
        reasons.append(f"تجاوز المدة القصوى للجهة ({p['max_months']} شهر — تم ضبطها)")

    ok = (float(salary) >= float(p["min_salary"])) and (simah != "متعثر") and (avail_inst > 0) and (float(req_amt) <= float(p["max_amount"]))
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
        reason_text = " | ".join([x for x in reasons if "تم ضبطها" not in x])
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
            }}
            .stApp::before {{
                content: "";
                position: fixed;
                inset: 0;
                background:
                    linear-gradient(180deg, rgba(245, 243, 255, 0.56) 0%, rgba(237, 233, 254, 0.64) 65%, rgba(221, 214, 254, 0.72) 100%),
                    url("{KINGDOM_TOWER_BG_URI}") center bottom / cover no-repeat;
                pointer-events: none;
                z-index: -1;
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
                    linear-gradient(180deg, rgba(255, 255, 255, 0.42) 0%, rgba(237, 233, 254, 0.52) 100%),
                    url("{KINGDOM_TOWER_BG_URI}") center bottom / cover no-repeat;
                border: 1.5px solid #A78BFA;
                border-radius: 16px;
                padding: 16px 16px 36px;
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
                background: rgba(255, 255, 255, 0.92);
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
                background: linear-gradient(90deg, rgba(255,255,255,0.96) 0%, rgba(245,243,255,0.94) 100%);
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
                background: rgba(255, 255, 255, 0.86);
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
                background: rgba(255, 255, 255, 0.94);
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
                background: rgba(255, 255, 255, 0.92);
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
                background: rgba(255, 255, 255, 0.94);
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
    printed_at = datetime.now().strftime("%Y-%m-%d %H:%M")
    header_html = f"""
        <div class="top">
            <div class="brand">
                {logo_img}
                <div>
                    <h2 style="margin:0;color:#2E1065;font-size:19px;font-weight:900;">{html.escape(org_row['name'])}</h2>
                    <div style="font-size:11.5px;color:#334155;font-weight:800;">
                        سجل تجاري: {html.escape(org_row['cr_number'])} |
                        هاتف: {html.escape(org_row['phone'])} |
                        {html.escape(org_row['address'])} |
                        تاريخ الطباعة: {html.escape(printed_at)}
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
                border: 2px solid #4C1D95;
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
                background: #4C1D95;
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
            th {{ background: #F5F3FF; color: #2E1065; font-weight: 900; }}
            tr {{ break-inside: avoid; page-break-inside: avoid; }}
            .sigs {{
                display: flex;
                justify-content: space-between;
                gap: 32px;
                margin-top: 24px;
                text-align: center;
                break-inside: avoid;
                page-break-inside: avoid;
            }}
            .sig-box {{
                flex: 1;
                border-top: 1.5px dashed #475569;
                padding-top: 8px;
                font-size: 13px;
                font-weight: 900;
            }}
            .pbtn {{
                background: #4C1D95;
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


def render_print_toolbar(
    title: str,
    org_row: sqlite3.Row,
    body_html: str,
    filename_prefix: str,
    page2_html: str = "",
    height: int = 380,
    show_preview: bool = True,
) -> None:
    sheet_html = render_printable_sheet(title, org_row, body_html, page2_html=page2_html)
    b64_html = base64.b64encode(sheet_html.encode("utf-8")).decode("ascii")
    safe_key = re.sub(r"[^A-Za-z0-9_]+", "_", filename_prefix)

    col_btn, col_dl = st.columns([1.4, 1.4])
    with col_btn:
        components.html(
            f"""
            <div dir="rtl" style="font-family:'Cairo',sans-serif;">
                <button
                    onclick="var w=window.open('','_blank');if(w){{w.document.open();w.document.write(decodeURIComponent(escape(atob('{b64_html}'))));w.document.close();w.focus();setTimeout(function(){{w.print();}},350);}}"
                    style="width:100%;background:linear-gradient(135deg,#6D28D9 0%,#4C1D95 100%);color:#FFFFFF;border:none;border-radius:8px;padding:9px 14px;font-weight:900;font-size:14px;cursor:pointer;font-family:inherit;">
                    🖨️ طباعة الشاشة / التقرير (توقيع المحاسب والمدير)
                </button>
            </div>
            """,
            height=48,
        )
    with col_dl:
        st.download_button(
            "⬇️ تحميل للطباعة (HTML)",
            sheet_html.encode("utf-8"),
            f"{safe_key}.html",
            "text/html",
            use_container_width=True,
            key=f"dl_print_{safe_key}",
        )
    if show_preview:
        with st.expander("معاينة ورقة الطباعة والتواقيع", expanded=False):
            components.html(sheet_html, height=height, scrolling=True)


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
    st.markdown(f'<div class="hdr"><h3 class="hdr-title">{html.escape(org["name"])} — تقارير الإدارة (قراءة فقط)</h3></div>', unsafe_allow_html=True)
    c1, c2, c3 = st.columns(3)
    c1.metric("الصندوق (1101)", f"{bals.get('1101', 0):,.2f} {CURRENCY}")
    c2.metric("البنك (1102)", f"{bals.get('1102', 0):,.2f} {CURRENCY}")
    c3.metric("الشبكة / نقاط البيع (1103)", f"{bals.get('1103', 0):,.2f} {CURRENCY}")
    df_tb_q = build_trial_balance(conn, bals)
    render_classic_report_table(df_tb_q, "لا توجد حسابات", show_total_nums=True)
    render_print_toolbar("تقارير الإدارة — ميزان المراجعة", org, df_to_html_table(df_tb_q), "تقرير_الإدارة", height=360)
    st.stop()

st.session_state.setdefault("user", None)
st.session_state.setdefault("nav_key", "dashboard")
st.session_state.setdefault("reports_tab", "tb")

if st.session_state.user is None:
    logo_uri = get_logo_data_uri(org)
    if logo_uri:
        st.image(logo_uri, width=110)
    st.markdown(f'<div class="hdr"><h3 class="hdr-title">{icon_svg("providers", 22)} {html.escape(org["name"])}</h3><small>قاعدة البيانات: {html.escape(DB_PATH)}</small></div>', unsafe_allow_html=True)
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

NAV = [
    ("dashboard", "لوحة التحكم"),
    ("customers", "العملاء"),
    ("eligibility", "كشف أهلية التمويل"),
    ("providers", "البنوك وشركات التمويل"),
    ("vouchers", "السندات ومراجعتها"),
    ("treasury", "الصندوق والبنك والشبكة"),
    ("journals", "القيود اليومية"),
    ("accounts", "شجرة الحسابات"),
    ("reports", "التقارير المالية"),
    ("partners", "الشركاء وتقرير الأرباح"),
    ("settings", "الإعدادات ورابط الإدارة"),
]

with st.sidebar:
    logo_uri = get_logo_data_uri(org)
    if logo_uri:
        st.image(logo_uri, width=112)
    st.markdown(
        f'<div class="sb-brand">{icon_svg("providers", 19)}<span>{html.escape(org["name"])}</span></div>',
        unsafe_allow_html=True,
    )
    for k, lbl in NAV:
        prefix = "▸ " if st.session_state.nav_key == k else ""
        if st.button(f"{prefix}{lbl}", key=f"nav_btn_{k}", use_container_width=True):
            st.session_state.nav_key = k
            st.rerun()
    st.markdown("<div style='height:10px;'></div>", unsafe_allow_html=True)
    if st.button("تسجيل الخروج", use_container_width=True):
        st.session_state.user = None
        st.rerun()

nav = st.session_state.nav_key
bals = compute_balances(conn)
hdr_extra_cls = " dash-drop" if nav == "dashboard" else ""
st.markdown(
    f'<div class="hdr{hdr_extra_cls}"><h3 class="hdr-title">{icon_svg(nav, 22)}<span>{html.escape(dict(NAV)[nav])}</span></h3><span style="font-size:13px;color:#4C1D95;font-weight:900;">{html.escape(org["name"])}</span></div>',
    unsafe_allow_html=True,
)

if nav == "dashboard":
    rev = sum(b for k, b in bals.items() if k.startswith("4"))
    exp = sum(b for k, b in bals.items() if k.startswith("5"))
    assets_tot = sum(b for k, b in bals.items() if k.startswith("1"))

    st.markdown('<div class="kingdom-stage">', unsafe_allow_html=True)

    top_f1, top_f2, top_f3 = st.columns([3.2, 1.2, 1.2])
    dash_q = top_f1.text_input("بحث سريع في الحركات والعملاء", placeholder="البحث في الحسابات والعملاء والقيود...", key="dash_search")
    d_from = top_f2.date_input("من تاريخ", value=date(date.today().year, 1, 1), key="dash_from")
    d_to = top_f3.date_input("إلى تاريخ", value=date.today(), key="dash_to")

    st.markdown(
        f"""
        <div class="kpi-row">
            <div class="kpi-card kpi-teal">
                <div><div class="kpi-label">الصندوق (1101)</div><div class="kpi-val">{bals.get('1101', 0):,.2f} {CURRENCY}</div></div>
                <div class="kpi-ico">{icon_svg("treasury", 30)}</div>
            </div>
            <div class="kpi-card kpi-blue">
                <div><div class="kpi-label">البنك (1102)</div><div class="kpi-val">{bals.get('1102', 0):,.2f} {CURRENCY}</div></div>
                <div class="kpi-ico">{icon_svg("providers", 30)}</div>
            </div>
            <div class="kpi-card kpi-navy">
                <div><div class="kpi-label">الشبكة / نقاط البيع (1103)</div><div class="kpi-val">{bals.get('1103', 0):,.2f} {CURRENCY}</div></div>
                <div class="kpi-ico">{icon_svg("vouchers", 30)}</div>
            </div>
            <div class="kpi-card kpi-indigo">
                <div><div class="kpi-label">صافي الربح</div><div class="kpi-val">{rev - exp:,.2f} {CURRENCY}</div></div>
                <div class="kpi-ico">{icon_svg("reports", 30)}</div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    ch1, ch2 = st.columns([1.35, 1])
    with ch1:
        st.markdown(f'<div class="panel-card"><div class="panel-title">{icon_svg("reports", 18)}<span>الأرباح والخسائر (الإيرادات مقابل المصروفات)</span></div>', unsafe_allow_html=True)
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
        st.markdown(f'<div class="panel-card"><div class="panel-title">{icon_svg("accounts", 18)}<span>الميزانية العمومية وتوزيع الأصول</span></div>', unsafe_allow_html=True)
        cash_pos = max(0.0, bals.get("1101", 0.0))
        bank_pos = max(0.0, bals.get("1102", 0.0))
        pos_pos = max(0.0, bals.get("1103", 0.0))
        rec_pos = max(0.0, bals.get("1201", 0.0))
        parts_sum = cash_pos + bank_pos + pos_pos + rec_pos
        if parts_sum > 0:
            p1 = cash_pos / parts_sum * 100.0
            p2 = p1 + bank_pos / parts_sum * 100.0
            p3 = p2 + pos_pos / parts_sum * 100.0
            grad = f"conic-gradient(#0D9488 0% {p1:.1f}%,#0284C7 {p1:.1f}% {p2:.1f}%,#7C3AED {p2:.1f}% {p3:.1f}%,#6366F1 {p3:.1f}% 100%)"
        else:
            grad = "conic-gradient(#CBD5E1 0% 100%)"
        donut_html = f"""
        <div style="display:flex;align-items:center;justify-content:space-around;gap:14px;padding:8px 0;font-family:'Cairo',sans-serif;font-weight:800;" dir="rtl">
            <div style="position:relative;width:164px;height:164px;border-radius:50%;background:{grad};display:flex;align-items:center;justify-content:center;flex-shrink:0;">
                <div style="width:110px;height:110px;border-radius:50%;background:#FFFFFF;display:flex;flex-direction:column;align-items:center;justify-content:center;text-align:center;">
                    <span style="font-size:11px;color:#475569;font-weight:800;">إجمالي الأصول</span>
                    <strong style="font-size:14.5px;color:#2E1065;font-weight:900;">{assets_tot:,.0f}</strong>
                    <span style="font-size:10.5px;color:#475569;font-weight:800;">{CURRENCY}</span>
                </div>
            </div>
            <div style="font-size:13.5px;line-height:2.05;color:#0B1F33;font-weight:800;">
                <div><span style="color:#0D9488;">●</span> الصندوق: <strong>{cash_pos:,.2f}</strong></div>
                <div><span style="color:#0284C7;">●</span> البنك: <strong>{bank_pos:,.2f}</strong></div>
                <div><span style="color:#7C3AED;">●</span> الشبكة: <strong>{pos_pos:,.2f}</strong></div>
                <div><span style="color:#6366F1;">●</span> ذمم العملاء: <strong>{rec_pos:,.2f}</strong></div>
            </div>
        </div>
        """
        components.html(donut_html, height=225)
        st.markdown("</div>", unsafe_allow_html=True)

    bot1, bot2 = st.columns([1.25, 1])
    with bot1:
        st.markdown(f'<div class="panel-card"><div class="panel-title">{icon_svg("journals", 18)}<span>أحدث الحركات</span></div>', unsafe_allow_html=True)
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
        st.markdown(f'<div class="panel-card"><div class="panel-title">{icon_svg("reports", 18)}<span>التقارير المتاحة</span></div>', unsafe_allow_html=True)
        r_c1, r_c2 = st.columns(2)
        if r_c1.button("ميزان المراجعة", use_container_width=True, key="qr_tb"):
            st.session_state.nav_key = "reports"
            st.session_state.reports_tab = "tb"
            st.rerun()
        if r_c2.button("الأرباح والخسائر", use_container_width=True, key="qr_inc"):
            st.session_state.nav_key = "reports"
            st.session_state.reports_tab = "inc"
            st.rerun()
        r_c3, r_c4 = st.columns(2)
        if r_c3.button("المركز المالي", use_container_width=True, key="qr_bs"):
            st.session_state.nav_key = "reports"
            st.session_state.reports_tab = "bs"
            st.rerun()
        if r_c4.button("تقرير الشركاء", use_container_width=True, key="qr_pt"):
            st.session_state.nav_key = "partners"
            st.rerun()
        st.markdown("</div>", unsafe_allow_html=True)

    st.markdown("</div>", unsafe_allow_html=True)

    st.divider()
    st.subheader("تقرير الربح من المدفوع موزع على الشركاء")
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
        st.download_button("تصدير تقرير الربح من المدفوع (CSV)", df_cust_d.to_csv(index=False).encode("utf-8-sig"), "تقرير_التحكم_الربح_من_المدفوع.csv", "text/csv")
        tot_shares_all = float(df_pt_sum_d["إجمالي الحصص"].sum()) if not df_pt_sum_d.empty else 0.0
        tot_profit_due = float(df_pt_sum_d["صافي مستحق الأرباح"].sum()) if not df_pt_sum_d.empty else 0.0
        tot_equity_due = float(df_pt_sum_d["إجمالي الحقوق (رأس المال + أرباح - مسحوبات)"].sum()) if not df_pt_sum_d.empty else 0.0
        dash_p1 = (
            f"<p><strong>إجمالي الحصص الموزعة: {tot_shares_all:,.2f} {CURRENCY} | صافي مستحق الأرباح: {tot_profit_due:,.2f} {CURRENCY} | إجمالي الحقوق: {tot_equity_due:,.2f} {CURRENCY}</strong></p>"
            "<h4>ملخص وإجمالي مجموع حصص كل شريك</h4>" + df_to_html_table(df_pt_sum_d)
        )
        dash_p2 = "<h4>الربح من المدفوع لكل عميل (مع تواريخ العمليات)</h4>" + df_to_html_table(df_cust_d)
        render_print_toolbar("تقرير الربح من المدفوع موزع على الشركاء", org, dash_p1, "تقرير_لوحة_التحكم", page2_html=dash_p2)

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
    render_print_toolbar("لوحة التحكم — ملخص الأرصدة وكشوف الأهلية", org, df_to_html_table(df_a), "لوحة_التحكم_ملخص", show_preview=False)

elif nav == "customers":
    df_c = pd.read_sql_query("SELECT * FROM customers ORDER BY id DESC", conn)
    df_c_view = df_c.rename(columns={
        "id": "م", "code": "الرمز", "name": "الاسم", "phone": "الجوال", "sector": "القطاع",
        "salary": "الراتب", "installments": "الأقساط", "obligations": "التزامات أخرى",
        "simah": "سمة", "total_debt": "إجمالي الدين", "paid_amount": "المدفوع",
        "entry_date": "التاريخ", "notes": "ملاحظات",
    })

    t_list, t1, t2, t3, t4, t5 = st.tabs([
        "قائمة العملاء", "إضافة عميل", "تعديل عميل", "حذف عميل", "تسجيل دفعة وربح", "تقرير الربح من المدفوع للشركاء",
    ])

    with t_list:
        c_search = st.text_input("بحث في قائمة العملاء (الرمز، الاسم، الجوال، القطاع)", key="cust_list_search")
        df_c_f = df_c_view
        if c_search.strip() and not df_c_view.empty:
            q = c_search.strip()
            df_c_f = df_c_view[
                df_c_view["الرمز"].astype(str).str.contains(q, case=False, na=False)
                | df_c_view["الاسم"].astype(str).str.contains(q, case=False, na=False)
                | df_c_view["الجوال"].astype(str).str.contains(q, case=False, na=False)
                | df_c_view["القطاع"].astype(str).str.contains(q, case=False, na=False)
            ]
        render_table_ar(df_c_f, "لا يوجد عملاء مسجلون")
        render_print_toolbar("قائمة العملاء", org, df_to_html_table(df_c_f), "قائمة_العملاء", show_preview=False)

    with t1:
        with st.form("c_add", clear_on_submit=True):
            c1, c2, c3, c4, c5 = st.columns(5)
            code = c1.text_input("الرمز", value=f"CL-{conn.execute('SELECT COUNT(*) FROM customers').fetchone()[0]+1:03d}")
            name = c2.text_input("الاسم")
            phone = c3.text_input("الجوال")
            sector = c4.selectbox("القطاع", ["حكومي", "خاص", "متقاعد"])
            entry_dt = c5.date_input("تاريخ العملية / الإضافة", value=date.today())
            c6, c7, c8, c9, c10 = st.columns(5)
            sal = c6.number_input("الراتب", min_value=0.0, step=500.0)
            inst = c7.number_input("الأقساط", min_value=0.0, step=200.0)
            obl = c8.number_input("التزامات أخرى", min_value=0.0, step=200.0)
            debt = c9.number_input("إجمالي الدين", min_value=0.0, step=1000.0)
            paid = c10.number_input("المدفوع", min_value=0.0, step=500.0)
            c11, c12 = st.columns([1, 3])
            simah = c11.selectbox("سمة", ["منتظم", "متأخر بسيط", "متعثر"])
            notes = c12.text_input("ملاحظات")
            if st.form_submit_button("حفظ العميل وتدقيق الحسابات") and name.strip():
                audit_notes = audit_customer_profile(sal, inst, obl, simah, sector, debt, paid)
                try:
                    dt_iso = entry_dt.isoformat()
                    conn.execute(
                        "INSERT INTO customers (code, name, phone, sector, salary, installments, obligations, simah, total_debt, paid_amount, entry_date, notes) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
                        (code.strip(), name.strip(), phone.strip(), sector, sal, inst, obl, simah, debt, paid, dt_iso, notes.strip()),
                    )
                    if paid > 0:
                        conn.execute(
                            """INSERT INTO customer_profits
                               (customer_code, customer_name, tx_ref, realized_date, profit_amount, collected_amount, notes, created_by)
                               VALUES (?,?,?,?,?,?,?,?)""",
                            (code.strip(), name.strip(), f"INIT-{code.strip()}", dt_iso, round(float(paid), 2), float(paid), "رصيد مدفوع عند إضافة العميل", user["username"]),
                        )
                    conn.commit()
                    st.success("تم حفظ العميل بنجاح.")
                    for an in audit_notes:
                        if "تحذير" in an or "تنبيه" in an:
                            st.warning(an)
                        else:
                            st.info(an)
                    st.rerun()
                except sqlite3.IntegrityError as e:
                    conn.rollback()
                    st.error(f"تعذر حفظ العميل: {e}")

    with t2:
        if df_c.empty:
            st.info("لا يوجد عملاء مسجلون.")
        else:
            cid = st.selectbox(
                "اختر عميلاً للتعديل", df_c["id"].tolist(),
                format_func=lambda i: f"{df_c.loc[df_c['id'] == i, 'code'].iloc[0]} — {df_c.loc[df_c['id'] == i, 'name'].iloc[0]}",
                key="c_edit_sel",
            )
            row = df_c[df_c["id"] == cid].iloc[0]
            sectors = ["حكومي", "خاص", "متقاعد"]
            simahs = ["منتظم", "متأخر بسيط", "متعثر"]
            try:
                ed_default = date.fromisoformat(str(row["entry_date"])) if row["entry_date"] else date.today()
            except ValueError:
                ed_default = date.today()
            with st.form("c_upd"):
                c1, c2, c3, c4, c5 = st.columns(5)
                code_e = c1.text_input("الرمز", value=str(row["code"]))
                name_e = c2.text_input("الاسم", value=str(row["name"]))
                phone_e = c3.text_input("الجوال", value=str(row["phone"]))
                sector_e = c4.selectbox("القطاع", sectors, index=sectors.index(str(row["sector"])) if str(row["sector"]) in sectors else 0)
                entry_dt_e = c5.date_input("التاريخ", value=ed_default)
                c6, c7, c8, c9, c10 = st.columns(5)
                sal_e = c6.number_input("الراتب", min_value=0.0, value=float(row["salary"]), step=500.0)
                inst_e = c7.number_input("الأقساط", min_value=0.0, value=float(row["installments"]), step=200.0)
                obl_e = c8.number_input("التزامات أخرى", min_value=0.0, value=float(row["obligations"]), step=200.0)
                debt_e = c9.number_input("إجمالي الدين", min_value=0.0, value=float(row["total_debt"]), step=1000.0)
                paid_e = c10.number_input("المدفوع", min_value=0.0, value=float(row["paid_amount"]), step=500.0)
                c11, c12 = st.columns([1, 3])
                simah_e = c11.selectbox("سمة", simahs, index=simahs.index(str(row["simah"])) if str(row["simah"]) in simahs else 0)
                notes_e = c12.text_input("ملاحظات", value=str(row["notes"] or ""))
                if st.form_submit_button("تحديث بيانات العميل") and name_e.strip():
                    try:
                        conn.execute(
                            """UPDATE customers
                               SET code=?, name=?, phone=?, sector=?, salary=?, installments=?, obligations=?, simah=?, total_debt=?, paid_amount=?, entry_date=?, notes=?
                               WHERE id=?""",
                            (code_e.strip(), name_e.strip(), phone_e.strip(), sector_e, sal_e, inst_e, obl_e, simah_e, debt_e, paid_e, entry_dt_e.isoformat(), notes_e.strip(), int(cid)),
                        )
                        conn.commit()
                        st.rerun()
                    except sqlite3.IntegrityError as e:
                        conn.rollback()
                        st.error(f"تعذر تحديث العميل: {e}")

    with t3:
        if df_c.empty:
            st.info("لا يوجد عملاء للحذف.")
        else:
            cid = st.selectbox(
                "اختر عميلاً للحذف", df_c["id"].tolist(),
                format_func=lambda i: f"{df_c.loc[df_c['id'] == i, 'code'].iloc[0]} — {df_c.loc[df_c['id'] == i, 'name'].iloc[0]}",
                key="c_del_sel",
            )
            del_profits = st.checkbox("حذف سجلات الأرباح والدفعات المرتبطة بهذا العميل أيضاً", value=True, key="c_del_profits")
            if st.button("تأكيد حذف العميل", type="primary"):
                crow_del = df_c[df_c["id"] == cid].iloc[0]
                if del_profits:
                    conn.execute("DELETE FROM customer_profits WHERE customer_code=? OR customer_name=?", (str(crow_del["code"]), str(crow_del["name"])))
                conn.execute("DELETE FROM customers WHERE id=?", (int(cid),))
                conn.commit()
                st.rerun()

    with t4:
        if df_c.empty:
            st.info("أضف عميلاً أولاً لتسجيل دفعة أو ربح.")
        else:
            cid_p = st.selectbox(
                "اختر العميل", df_c["id"].tolist(),
                format_func=lambda i: f"{df_c.loc[df_c['id'] == i, 'code'].iloc[0]} — {df_c.loc[df_c['id'] == i, 'name'].iloc[0]} (المدفوع: {float(df_c.loc[df_c['id'] == i, 'paid_amount'].iloc[0]):,.2f})",
                key="c_pay_sel",
            )
            crow = df_c[df_c["id"] == cid_p].iloc[0]
            with st.form("c_pay_form", clear_on_submit=True):
                c1, c2, c3, c4, c5 = st.columns(5)
                tx_ref = c1.text_input("رقم العملية / المرجع", value=f"دفعة-{int(cid_p):03d}-{conn.execute('SELECT COUNT(*) FROM customer_profits').fetchone()[0]+1:03d}")
                tx_date = c2.date_input("تاريخ العملية", value=date.today())
                paid_add = c3.number_input("المبلغ المدفوع الجديد", min_value=0.0, value=0.0, step=500.0)
                profit_pct = c4.number_input("نسبة الربح من المدفوع %", min_value=0.0, max_value=100.0, value=100.0, step=1.0)
                profit_override = c5.number_input("ربح مباشر (0 = تلقائي)", min_value=0.0, value=0.0, step=100.0)
                notes_p = st.text_input("ملاحظات الدفعة / الربح")
                if st.form_submit_button("حفظ الدفعة وترحيل الربح للشركاء", use_container_width=True) and paid_add > 0:
                    calc_profit = round(float(profit_override), 2) if profit_override > 0 else round(float(paid_add) * (float(profit_pct) / 100.0), 2)
                    new_paid_total = float(crow["paid_amount"]) + float(paid_add)
                    conn.execute("UPDATE customers SET paid_amount = ? WHERE id = ?", (new_paid_total, int(cid_p)))
                    conn.execute(
                        """INSERT INTO customer_profits
                           (customer_code, customer_name, tx_ref, realized_date, profit_amount, collected_amount, notes, created_by)
                           VALUES (?,?,?,?,?,?,?,?)""",
                        (str(crow["code"]), str(crow["name"]), tx_ref.strip(), tx_date.isoformat(), calc_profit, float(paid_add), notes_p.strip(), user["username"]),
                    )
                    conn.commit()
                    st.success(f"تم تسجيل الدفعة ({paid_add:,.2f} {CURRENCY}) والربح ({calc_profit:,.2f} {CURRENCY}) وتحديث توزيع الشركاء.")
                    st.rerun()

    with t5:
        fb_pct = st.number_input("نسبة الربح التقديري من المدفوع (عند عدم تسجيل ربح صريح %)", min_value=0.0, max_value=100.0, value=100.0, step=1.0, key="cust_fb_pct")
        df_cust_profit, df_pt_sum, df_cust_partner_dist = build_customer_profit_reports(conn, fallback_profit_pct=float(fb_pct))
        tot_paid_all = float(df_cust_profit["المدفوع"].sum()) if not df_cust_profit.empty else 0.0
        tot_prof_all = float(df_cust_profit["الربح من المدفوع"].sum()) if not df_cust_profit.empty else 0.0
        tot_shares_all = float(df_pt_sum["إجمالي الحصص"].sum()) if not df_pt_sum.empty else 0.0
        tot_profit_due = float(df_pt_sum["صافي مستحق الأرباح"].sum()) if not df_pt_sum.empty else 0.0
        m1, m2, m3, m4 = st.columns(4)
        m1.metric("إجمالي المدفوع من العملاء", f"{tot_paid_all:,.2f} {CURRENCY}")
        m2.metric("إجمالي الربح من المدفوع", f"{tot_prof_all:,.2f} {CURRENCY}")
        m3.metric("إجمالي الحصص الموزعة", f"{tot_shares_all:,.2f} {CURRENCY}")
        m4.metric("صافي مستحق الأرباح", f"{tot_profit_due:,.2f} {CURRENCY}")
        render_classic_report_table(df_cust_profit, "لا توجد بيانات ربح للعملاء", show_total_nums=True)
        render_classic_report_table(df_pt_sum, "لا يوجد شركاء مسجلون", show_total_nums=True)
        with st.expander("عرض تفصيل التوزيع حسب العميل والشريك"):
            render_classic_report_table(df_cust_partner_dist, "لا توجد تفاصيل")
        if not df_cust_profit.empty:
            st.download_button("تصدير تقرير الربح من المدفوع (CSV)", df_cust_profit.to_csv(index=False).encode("utf-8-sig"), "تقرير_الربح_من_المدفوع_للعملاء.csv", "text/csv")
        page1_body = (
            f"<p><strong>إجمالي المدفوع: {tot_paid_all:,.2f} {CURRENCY} | إجمالي الربح: {tot_prof_all:,.2f} {CURRENCY} | إجمالي الحصص: {tot_shares_all:,.2f} {CURRENCY}</strong></p>"
            "<h4>ملخص وإجمالي مجموع حصص كل شريك</h4>" + df_to_html_table(df_pt_sum)
        )
        page2_body = "<h4>الربح من المدفوع لكل عميل وحصص الشركاء</h4>" + df_to_html_table(df_cust_profit)
        render_print_toolbar("تقرير الربح من المدفوع موزع على الشركاء", org, page1_body, "تقرير_الربح_من_المدفوع_للشركاء", page2_html=page2_body, height=460)

elif nav == "eligibility":
    banks = conn.execute("SELECT * FROM providers WHERE kind='bank' AND active=1 ORDER BY name").fetchall()
    fins = conn.execute("SELECT * FROM providers WHERE kind='finance' AND active=1 ORDER BY name").fetchall()
    custs = conn.execute("SELECT * FROM customers ORDER BY name").fetchall()
    cust_map = {f"{c['code']} - {c['name']}": c for c in custs}

    col_b, col_f = st.columns(2)
    bank_opts = {f"{r['name']} — {r['product']} (نسبة {r['apr']}%)": r for r in banks}
    fin_opts = {f"{r['name']} — {r['product']} (نسبة {r['apr']}%)": r for r in fins}
    b_pick = col_b.selectbox("قائمة البنوك", ["— عدم الاختيار —"] + list(bank_opts.keys()))
    f_pick = col_f.selectbox("قائمة شركات التمويل", ["— عدم الاختيار —"] + list(fin_opts.keys()))

    with st.form("elig_form"):
        c1, c2, c3 = st.columns(3)
        c_pick = c1.selectbox("اختيار عميل (اختياري)", ["إدخال يدوي"] + list(cust_map.keys()))
        base_c = cust_map.get(c_pick)
        cname = c2.text_input("اسم العميل", value=base_c["name"] if base_c else "")
        sector = c3.selectbox("القطاع", ["حكومي", "خاص", "متقاعد"], index=["حكومي", "خاص", "متقاعد"].index(base_c["sector"]) if base_c else 0)
        c4, c5, c6, c7 = st.columns(4)
        salary = c4.number_input("الراتب", min_value=0.0, value=float(base_c["salary"]) if base_c else 0.0, step=500.0)
        obl = c5.number_input("الالتزامات", min_value=0.0, value=float(base_c["installments"] + base_c["obligations"]) if base_c else 0.0, step=200.0)
        simah = c6.selectbox("سمة", ["منتظم", "متأخر بسيط", "متعثر"])
        req_amt = c7.number_input("المبلغ المطلوب (0 = تقدير تلقائي حسب القدرة)", min_value=0.0, value=0.0, step=5000.0)
        months = st.slider("المدة (أشهر)", 12, 60, 48, 6)
        if st.form_submit_button("احتساب كشف الأهلية", use_container_width=True):
            chosen = []
            if b_pick != "— عدم الاختيار —":
                chosen.append(bank_opts[b_pick])
            if f_pick != "— عدم الاختيار —":
                chosen.append(fin_opts[f_pick])
            if not chosen:
                st.error("اختر بنكاً أو شركة تمويل واحدة على الأقل.")
            else:
                reports = []
                for p in chosen:
                    r = calc_eligibility(cname.strip() or "عميل", sector, simah, salary, obl, req_amt, months, p)
                    try:
                        conn.execute(
                            """INSERT INTO assessments (created_at, customer_name, sector, simah, salary, obligations, dbr_pct, dbr_cap_pct,
                               available_installment, provider_kind, provider_name, product, requested_amount, max_eligible_amount, estimated_amount,
                               months, apr, monthly_installment, admin_fee, total_profit, total_repayment, net_received, eligible, status_text, reason)
                               VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                            (
                                r["created_at"], r["customer_name"], r["sector"], r["simah"], r["salary"], r["obligations"],
                                r["dbr_pct"], r["dbr_cap_pct"], r["available_installment"], r["provider_kind"], r["provider_name"],
                                r["product"], r["requested_amount"], r["max_eligible_amount"], r["estimated_amount"], r["months"],
                                r["apr"], r["monthly_installment"], r["admin_fee"], r["total_profit"], r["total_repayment"],
                                r["net_received"], r["eligible"], r["status_text"], r["reason"],
                            ),
                        )
                        reports.append(r)
                    except sqlite3.IntegrityError as e:
                        conn.rollback()
                        st.error(f"تعذر حفظ كشف الأهلية لـ {p['name']}: {e}")
                conn.commit()
                st.session_state["last_reports"] = reports

    for idx, r in enumerate(st.session_state.get("last_reports", [])):
        badge = "مؤهل" if r["eligible"] else "غير مؤهل"
        office_pct = st.number_input("نسبة ربح/أتعاب المكتب من المبلغ التقديري (%)", min_value=0.0, max_value=100.0, value=10.0, step=0.5, key=f"office_pct_{idx}")
        office_profit = round(float(r["estimated_amount"]) * (office_pct / 100.0), 2)
        box_html = f"""<div class="box">
            <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px;">
                <h4 style="margin:0;">{html.escape(r['provider_kind'])}: {html.escape(r['provider_name'])} — {html.escape(r['product'])}</h4>
                <strong>{badge} | معدل {r['apr']}% | {r['months']} شهر</strong>
            </div>
            <hr/>
            <div class="kpi-grid">
                <div class="kpi"><small>المبلغ التقديري</small><div style="font-size:1.25rem;font-weight:900;">{r['estimated_amount']:,.2f} {CURRENCY}</div></div>
                <div class="kpi"><small>القسط الشهري</small><div style="font-size:1.25rem;font-weight:900;">{r['monthly_installment']:,.2f} {CURRENCY}</div></div>
                <div class="kpi"><small>ربح التمويل (الجهة)</small><div style="font-size:1.25rem;font-weight:900;">{r['total_profit']:,.2f} {CURRENCY}</div></div>
                <div class="kpi"><small>صافي النازل</small><div style="font-size:1.25rem;font-weight:900;">{r['net_received']:,.2f} {CURRENCY}</div></div>
            </div>
            <p>العميل: <strong>{html.escape(r['customer_name'])}</strong> | القطاع: <strong>{r['sector']}</strong> | سمة: <strong>{r['simah']}</strong></p>
            <p>الراتب: <strong>{r['salary']:,.2f}</strong> | الالتزامات: <strong>{r['obligations']:,.2f}</strong> | نسبة التحمل: <strong>{r['dbr_pct']}%</strong> (الحد: {r['dbr_cap_pct']}%) | القسط المتاح: <strong>{r['available_installment']:,.2f} {CURRENCY}</strong></p>
            <p>المطلوب: <strong>{r['requested_amount']:,.2f}</strong> | الحد الأقصى حسب القدرة: <strong>{r['max_eligible_amount']:,.2f} {CURRENCY}</strong> | إجمالي السداد: <strong>{r['total_repayment']:,.2f} {CURRENCY}</strong> | الرسوم: <strong>{r['admin_fee']:,.2f} {CURRENCY}</strong></p>
            <p>أتعاب/ربح المكتب التقديري ({office_pct}%): <strong>{office_profit:,.2f} {CURRENCY}</strong></p>
            <p>النتيجة: {html.escape(r['reason'])}</p>
            </div>"""
        st.markdown(box_html, unsafe_allow_html=True)
        render_print_toolbar(f"كشف أهلية التمويل — {r['customer_name']}", org, box_html, f"كشف_أهلية_{idx}", show_preview=False)
        if r["eligible"] and r["estimated_amount"] > 0:
            if st.button(f"ترحيل ربح المكتب ({office_profit:,.2f} {CURRENCY}) إلى تقرير الشركاء", key=f"push_profit_{idx}"):
                conn.execute(
                    "INSERT INTO customer_profits (customer_code, customer_name, tx_ref, realized_date, profit_amount, collected_amount, notes, created_by) VALUES (?,?,?,?,?,?,?,?)",
                    ("ELIG", r["customer_name"], f"ELG-{r['provider_name'][:12]}", date.today().isoformat(), office_profit, 0.0, f"من كشف أهلية ({r['provider_name']}) - قسط {r['monthly_installment']:,.2f}", user["username"]),
                )
                conn.commit()
                st.success("تمت إضافة ربح المكتب إلى تقرير الشركاء.")

    st.subheader("سجل كشوف الأهلية")
    df_elig_hist = pd.read_sql_query(
        """SELECT id AS "م", created_at AS "التاريخ والوقت", customer_name AS "العميل",
                  provider_kind AS "نوع الجهة", provider_name AS "الجهة", status_text AS "الحالة",
                  estimated_amount AS "المبلغ التقديري", monthly_installment AS "القسط الشهري",
                  total_profit AS "ربح التمويل", dbr_pct AS "نسبة التحمل %"
           FROM assessments ORDER BY id DESC""",
        conn,
    )
    render_classic_report_table(df_elig_hist, "لا توجد كشوف أهلية مسجلة")
    render_print_toolbar("سجل كشوف الأهلية", org, df_to_html_table(df_elig_hist), "سجل_كشوف_الأهلية", show_preview=False)

elif nav == "providers":
    df_p = pd.read_sql_query(
        "SELECT id, kind, name, product, gov_dbr, priv_dbr, min_salary, apr, max_months, fee_pct, fee_cap, max_amount, active FROM providers ORDER BY kind, name",
        conn,
    )
    df_p_view = df_p.copy()
    df_p_view["kind"] = df_p_view["kind"].map(lambda k: PROVIDER_KIND_AR.get(k, k))
    df_p_view["active"] = df_p_view["active"].map(lambda v: "نشط" if int(v) == 1 else "موقوف")
    df_p_view = df_p_view.rename(columns={
        "id": "م", "kind": "النوع", "name": "الاسم", "product": "المنتج",
        "gov_dbr": "حد التحمل حكومي", "priv_dbr": "حد التحمل خاص", "min_salary": "الحد الأدنى للراتب",
        "apr": "النسبة %", "max_months": "أقصى مدة (أشهر)", "fee_pct": "الرسوم %",
        "fee_cap": "سقف الرسوم", "max_amount": "أقصى مبلغ", "active": "الحالة",
    })
    render_table_ar(df_p_view, "لا توجد جهات تمويلية مسجلة")
    render_print_toolbar("البنوك وشركات التمويل", org, df_to_html_table(df_p_view), "البنوك_وشركات_التمويل", show_preview=False)
    p_add, p_edit, p_del = st.tabs(["إضافة جهة", "تعديل جهة", "حذف جهة"])
    with p_add:
        with st.form("p_add_form", clear_on_submit=True):
            c1, c2, c3, c4 = st.columns(4)
            kind = c1.selectbox("النوع", ["bank", "finance"], format_func=lambda k: PROVIDER_KIND_AR.get(k, k))
            name = c2.text_input("الاسم")
            prod = c3.text_input("المنتج", value="التمويل الشخصي")
            apr = c4.number_input("النسبة السنوية %", min_value=0.0, value=5.0, step=0.1)
            c5, c6, c7, c8 = st.columns(4)
            gov_dbr = c5.number_input("حد التحمل حكومي", min_value=0.0, max_value=1.0, value=0.45, step=0.01, format="%.4f")
            priv_dbr = c6.number_input("حد التحمل خاص", min_value=0.0, max_value=1.0, value=0.3333, step=0.01, format="%.4f")
            min_sal = c7.number_input("الحد الأدنى للراتب", min_value=0.0, value=4000.0, step=500.0)
            max_m = c8.number_input("أقصى مدة (أشهر)", min_value=6, max_value=360, value=60, step=6)
            c9, c10, c11, c12 = st.columns(4)
            fee_pct = c9.number_input("الرسوم الإدارية %", min_value=0.0, value=1.0, step=0.1)
            fee_cap = c10.number_input("سقف الرسوم", min_value=0.0, value=5000.0, step=500.0)
            max_amt = c11.number_input("أقصى مبلغ للتمويل", min_value=0.0, value=1000000.0, step=50000.0)
            active = c12.selectbox("الحالة", [1, 0], format_func=lambda v: "نشط" if v == 1 else "موقوف")
            if st.form_submit_button("إضافة جهة") and name.strip():
                try:
                    conn.execute(
                        """INSERT INTO providers (kind, name, product, gov_dbr, priv_dbr, min_salary, apr, max_months, fee_pct, fee_cap, max_amount, active)
                           VALUES (?,?,?,?,?,?,?,?,?,?,?,?)""",
                        (kind, name.strip(), prod.strip(), float(gov_dbr), float(priv_dbr), float(min_sal), float(apr), int(max_m), float(fee_pct), float(fee_cap), float(max_amt), int(active)),
                    )
                    conn.commit()
                    st.rerun()
                except sqlite3.IntegrityError as e:
                    conn.rollback()
                    st.error(f"تعذر إضافة الجهة: {e}")
    with p_edit:
        if df_p.empty:
            st.info("لا توجد جهات للتعديل.")
        else:
            pid = st.selectbox("اختر جهة للتعديل", df_p["id"].tolist(), format_func=lambda i: f"{df_p.loc[df_p['id']==i,'name'].iloc[0]} — {df_p.loc[df_p['id']==i,'product'].iloc[0]}", key="p_edit_sel")
            prow = df_p[df_p["id"] == pid].iloc[0]
            with st.form("p_edit_form"):
                c1, c2, c3, c4 = st.columns(4)
                kind = c1.selectbox("النوع", ["bank", "finance"], index=0 if prow["kind"] == "bank" else 1, format_func=lambda k: PROVIDER_KIND_AR.get(k, k))
                name = c2.text_input("الاسم", value=str(prow["name"]))
                prod = c3.text_input("المنتج", value=str(prow["product"]))
                apr = c4.number_input("النسبة السنوية %", min_value=0.0, value=float(prow["apr"]), step=0.1)
                c5, c6, c7, c8 = st.columns(4)
                gov_dbr = c5.number_input("حد التحمل حكومي", min_value=0.0, max_value=1.0, value=float(prow["gov_dbr"]), step=0.01, format="%.4f")
                priv_dbr = c6.number_input("حد التحمل خاص", min_value=0.0, max_value=1.0, value=float(prow["priv_dbr"]), step=0.01, format="%.4f")
                min_sal = c7.number_input("الحد الأدنى للراتب", min_value=0.0, value=float(prow["min_salary"]), step=500.0)
                max_m = c8.number_input("أقصى مدة (أشهر)", min_value=6, max_value=360, value=int(prow["max_months"]), step=6)
                c9, c10, c11, c12 = st.columns(4)
                fee_pct = c9.number_input("الرسوم الإدارية %", min_value=0.0, value=float(prow["fee_pct"]), step=0.1)
                fee_cap = c10.number_input("سقف الرسوم", min_value=0.0, value=float(prow["fee_cap"]), step=500.0)
                max_amt = c11.number_input("أقصى مبلغ للتمويل", min_value=0.0, value=float(prow["max_amount"]), step=50000.0)
                active = c12.selectbox("الحالة", [1, 0], index=0 if int(prow["active"]) == 1 else 1, format_func=lambda v: "نشط" if v == 1 else "موقوف")
                if st.form_submit_button("تحديث الجهة") and name.strip():
                    conn.execute(
                        """UPDATE providers SET kind=?, name=?, product=?, gov_dbr=?, priv_dbr=?, min_salary=?, apr=?, max_months=?, fee_pct=?, fee_cap=?, max_amount=?, active=? WHERE id=?""",
                        (kind, name.strip(), prod.strip(), float(gov_dbr), float(priv_dbr), float(min_sal), float(apr), int(max_m), float(fee_pct), float(fee_cap), float(max_amt), int(active), int(pid)),
                    )
                    conn.commit()
                    st.rerun()
    with p_del:
        if df_p.empty:
            st.info("لا توجد جهات للحذف.")
        else:
            pid = st.selectbox("اختر جهة للحذف", df_p["id"].tolist(), format_func=lambda i: f"{df_p.loc[df_p['id']==i,'name'].iloc[0]} — {df_p.loc[df_p['id']==i,'product'].iloc[0]}", key="p_del_sel")
            if st.button("تأكيد حذف الجهة", type="primary"):
                conn.execute("DELETE FROM providers WHERE id=?", (int(pid),))
                conn.commit()
                st.rerun()

elif nav == "vouchers":
    accs = conn.execute("SELECT code, name FROM accounts ORDER BY code").fetchall()
    acc_opts = {f"{a['code']} - {a['name']}": a["code"] for a in accs}
    acc_keys = list(acc_opts.keys())
    acc_names = {a["code"]: a["name"] for a in accs}
    df_v = pd.read_sql_query("SELECT * FROM vouchers ORDER BY id DESC", conn)
    df_v_view = df_v.copy()
    if not df_v_view.empty:
        df_v_view["kind"] = df_v_view["kind"].map(lambda k: KIND_AR.get(k, k))
        df_v_view["status"] = df_v_view["status"].map(lambda s: STATUS_AR.get(s, s))
        df_v_view = df_v_view.rename(columns={
            "id": "م", "voucher_no": "رقم السند", "kind": "النوع", "v_date": "التاريخ",
            "party": "العميل / المستفيد", "amount": "المبلغ", "method": "الطريقة",
            "acc_code": "الحساب", "offset_code": "الحساب المقابل", "description": "البيان",
            "status": "الحالة", "created_by": "المستخدم",
        })

    t_add, t_edit, t_del, t_rev = st.tabs(["إضافة سند", "تعديل سند", "حذف سند", "قائمة السندات والطباعة"])

    with t_add:
        with st.form("v_add", clear_on_submit=True):
            c1, c2, c3, c4 = st.columns(4)
            kind = c1.selectbox("النوع", ["receipt", "payment"], format_func=lambda k: KIND_AR.get(k, k))
            next_num = conn.execute("SELECT COALESCE(MAX(id), 0) + 1 FROM vouchers").fetchone()[0]
            v_no = c2.text_input("رقم السند", value=f"{'قبض' if kind=='receipt' else 'صرف'}-{next_num:04d}")
            party = c3.text_input("العميل / المستفيد")
            amt = c4.number_input("المبلغ", min_value=0.0, step=100.0)
            c5, c6, c7, c8 = st.columns(4)
            v_date = c5.date_input("التاريخ", value=date.today())
            method = c6.selectbox("الطريقة", ["نقداً", "تحويل بنكي", "شبكة / نقاط البيع"])
            acc_c = acc_opts[c7.selectbox("الصندوق / البنك / الشبكة", acc_keys)]
            off_c = acc_opts[c8.selectbox("الحساب المقابل", acc_keys, index=min(6, len(acc_keys) - 1))]
            desc = st.text_input("البيان")
            status = st.selectbox("الحالة", ["Posted", "Draft"], format_func=lambda s: STATUS_AR.get(s, s))
            if st.form_submit_button("حفظ السند") and amt > 0 and party.strip():
                try:
                    cur = conn.execute(
                        "INSERT INTO vouchers (voucher_no, kind, v_date, party, amount, method, acc_code, offset_code, description, status, created_by) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                        (v_no.strip(), kind, v_date.isoformat(), party.strip(), float(amt), method, acc_c, off_c, desc.strip(), status, user["username"]),
                    )
                    sync_voucher_journal(conn, int(cur.lastrowid), user["username"])
                    conn.commit()
                    st.rerun()
                except sqlite3.IntegrityError as e:
                    conn.rollback()
                    st.error(f"تعذر حفظ السند: {e}")

    with t_edit:
        if df_v.empty:
            st.info("لا توجد سندات للتعديل.")
        else:
            vid_e = st.selectbox("اختر سنداً للتعديل", df_v["id"].tolist(), format_func=lambda i: f"{df_v.loc[df_v['id']==i,'voucher_no'].iloc[0]} — {df_v.loc[df_v['id']==i,'party'].iloc[0]}", key="v_edit_sel")
            vrow = df_v[df_v["id"] == vid_e].iloc[0]
            methods = ["نقداً", "تحويل بنكي", "شبكة / نقاط البيع"]
            statuses = ["Draft", "Posted", "Cancelled"]
            acc_codes = list(acc_opts.values())
            acc_idx = acc_codes.index(str(vrow["acc_code"])) if str(vrow["acc_code"]) in acc_codes else 0
            off_idx = acc_codes.index(str(vrow["offset_code"])) if str(vrow["offset_code"]) in acc_codes else 0
            try:
                default_d = date.fromisoformat(str(vrow["v_date"]))
            except ValueError:
                default_d = date.today()
            with st.form("v_edit_form"):
                c1, c2, c3, c4 = st.columns(4)
                kind = c1.selectbox("النوع", ["receipt", "payment"], index=0 if vrow["kind"] == "receipt" else 1, format_func=lambda k: KIND_AR.get(k, k))
                v_no = c2.text_input("رقم السند", value=str(vrow["voucher_no"]))
                party = c3.text_input("العميل / المستفيد", value=str(vrow["party"]))
                amt = c4.number_input("المبلغ", min_value=0.0, value=float(vrow["amount"]), step=100.0)
                c5, c6, c7, c8 = st.columns(4)
                v_date = c5.date_input("التاريخ", value=default_d)
                method = c6.selectbox("الطريقة", methods, index=methods.index(str(vrow["method"])) if str(vrow["method"]) in methods else 0)
                acc_c = acc_opts[c7.selectbox("الصندوق / البنك / الشبكة", acc_keys, index=acc_idx)]
                off_c = acc_opts[c8.selectbox("الحساب المقابل", acc_keys, index=off_idx)]
                desc = st.text_input("البيان", value=str(vrow["description"] or ""))
                status = st.selectbox("الحالة", statuses, index=statuses.index(str(vrow["status"])) if str(vrow["status"]) in statuses else 0, format_func=lambda s: STATUS_AR.get(s, s))
                if st.form_submit_button("تحديث السند") and amt > 0 and party.strip():
                    conn.execute(
                        """UPDATE vouchers SET voucher_no=?, kind=?, v_date=?, party=?, amount=?, method=?, acc_code=?, offset_code=?, description=?, status=? WHERE id=?""",
                        (v_no.strip(), kind, v_date.isoformat(), party.strip(), float(amt), method, acc_c, off_c, desc.strip(), status, int(vid_e)),
                    )
                    sync_voucher_journal(conn, int(vid_e), user["username"])
                    conn.commit()
                    st.rerun()

    with t_del:
        if df_v.empty:
            st.info("لا توجد سندات للحذف.")
        else:
            vid_d = st.selectbox("اختر سنداً للحذف", df_v["id"].tolist(), format_func=lambda i: f"{df_v.loc[df_v['id']==i,'voucher_no'].iloc[0]} — {df_v.loc[df_v['id']==i,'party'].iloc[0]}", key="v_del_sel")
            if st.button("تأكيد حذف السند نهائياً", type="primary"):
                conn.execute("DELETE FROM journal_entries WHERE source_voucher_id=?", (int(vid_d),))
                conn.execute("DELETE FROM vouchers WHERE id=?", (int(vid_d),))
                conn.commit()
                st.rerun()

    with t_rev:
        render_classic_report_table(df_v_view, "لا توجد سندات مسجلة")
        render_print_toolbar("قائمة السندات", org, df_to_html_table(df_v_view), "قائمة_السندات", show_preview=False)
        if not df_v.empty:
            vid_p = st.selectbox("اختر سنداً للمراجعة أو الطباعة", df_v["id"].tolist(), format_func=lambda i: f"{df_v.loc[df_v['id']==i,'voucher_no'].iloc[0]} — {df_v.loc[df_v['id']==i,'party'].iloc[0]}", key="v_rev_sel")
            c1, c2, c3 = st.columns(3)
            if c1.button("ترحيل السند"):
                conn.execute("UPDATE vouchers SET status='Posted' WHERE id=?", (int(vid_p),))
                sync_voucher_journal(conn, int(vid_p), user["username"])
                conn.commit()
                st.rerun()
            if c2.button("إلغاء السند"):
                conn.execute("UPDATE vouchers SET status='Cancelled' WHERE id=?", (int(vid_p),))
                sync_voucher_journal(conn, int(vid_p), user["username"])
                conn.commit()
                st.rerun()
            if c3.button("حذف السند"):
                conn.execute("DELETE FROM journal_entries WHERE source_voucher_id=?", (int(vid_p),))
                conn.execute("DELETE FROM vouchers WHERE id=?", (int(vid_p),))
                conn.commit()
                st.rerun()
            vrow_p = df_v[df_v["id"] == vid_p].iloc[0]
            voucher_html = render_printable_voucher(vrow_p, org, acc_names)
            st.download_button("تحميل السند", voucher_html.encode("utf-8"), f"سند_{vrow_p['voucher_no']}.html", "text/html")
            components.html(voucher_html, height=420, scrolling=True)

elif nav == "treasury":
    tb1, tb2, tb3 = st.tabs(["الصندوق (1101)", "البنك (1102)", "الشبكة / نقاط البيع (1103)"])
    for tab, code, title in [(tb1, "1101", "الصندوق الرئيسي"), (tb2, "1102", "البنك الرئيسي"), (tb3, "1103", "الشبكة / نقاط البيع")]:
        with tab:
            st.metric(title, f"{bals.get(code, 0):,.2f} {CURRENCY}")
            df_t = pd.read_sql_query(
                """SELECT jv_no AS "رقم القيد", j_date AS "التاريخ", debit_code AS "مدين",
                          credit_code AS "دائن", amount AS "المبلغ", description AS "البيان"
                   FROM journal_entries WHERE status='Posted' AND (debit_code=? OR credit_code=?) ORDER BY id DESC""",
                conn,
                params=(code, code),
            )
            render_classic_report_table(df_t, "لا توجد حركات مسجلة لهذا الحساب", show_total_nums=True)
            render_print_toolbar(f"كشف حركة {title}", org, df_to_html_table(df_t), f"حركة_{code}", show_preview=False)

elif nav == "journals":
    df_j = pd.read_sql_query(
        """SELECT id AS "م", jv_no AS "رقم القيد", j_date AS "التاريخ", debit_code AS "مدين",
                  credit_code AS "دائن", amount AS "المبلغ", description AS "البيان",
                  source_type AS "المصدر", created_by AS "المستخدم"
           FROM journal_entries WHERE status='Posted' ORDER BY id DESC""",
        conn,
    )
    if not df_j.empty:
        src_map = {"voucher": "سند", "partner_capital": "رأس مال شريك", "partner_draw": "مسحوبات شريك", "manual": "يدوي"}
        df_j["المصدر"] = df_j["المصدر"].map(lambda s: src_map.get(s, s))
    render_classic_report_table(df_j, "لا توجد قيود يومية مسجلة", show_total_nums=True)
    render_print_toolbar("القيود اليومية", org, df_to_html_table(df_j), "القيود_اليومية", show_preview=False)
    accs = conn.execute("SELECT code, name FROM accounts ORDER BY code").fetchall()
    acc_opts = {f"{a['code']} - {a['name']}": a["code"] for a in accs}
    with st.form("j_add", clear_on_submit=True):
        c1, c2, c3, c4 = st.columns(4)
        jv_no = c1.text_input("رقم القيد", value=f"قيد-{conn.execute('SELECT COALESCE(MAX(id),0)+1 FROM journal_entries').fetchone()[0]:04d}")
        dr = acc_opts[c2.selectbox("مدين", list(acc_opts.keys()))]
        cr = acc_opts[c3.selectbox("دائن", list(acc_opts.keys()), index=min(1, len(acc_opts) - 1))]
        amt = c4.number_input("المبلغ", min_value=0.0, step=100.0)
        desc = st.text_input("البيان")
        if st.form_submit_button("ترحيل قيد") and amt > 0:
            try:
                conn.execute(
                    "INSERT INTO journal_entries (jv_no, j_date, debit_code, credit_code, amount, description, source_type, status, created_by) VALUES (?,?,?,?,?,?,'manual','Posted',?)",
                    (jv_no.strip(), date.today().isoformat(), dr, cr, amt, desc.strip(), user["username"]),
                )
                conn.commit()
                st.rerun()
            except sqlite3.IntegrityError as e:
                conn.rollback()
                st.error(f"تعذر ترحيل القيد: {e}")

elif nav == "accounts":
    df_a = pd.read_sql_query("SELECT * FROM accounts ORDER BY code", conn)
    df_a["current_balance"] = df_a["code"].map(lambda c: round(bals.get(c, 0.0), 2))
    df_a_view = df_a.rename(columns={
        "code": "رقم الحساب", "name": "اسم الحساب", "acc_type": "النوع",
        "bal_type": "طبيعة الرصيد", "opening_bal": "الرصيد الافتتاحي", "current_balance": "الرصيد الحالي",
    })
    search_acc = st.text_input("بحث في شجرة الحسابات (برقم الحساب أو الاسم أو النوع)", key="acc_search")
    df_a_filtered = df_a_view
    if search_acc.strip() and not df_a_view.empty:
        q = search_acc.strip()
        mask = (
            df_a_view["رقم الحساب"].astype(str).str.contains(q, case=False, na=False)
            | df_a_view["اسم الحساب"].astype(str).str.contains(q, case=False, na=False)
            | df_a_view["النوع"].astype(str).str.contains(q, case=False, na=False)
        )
        df_a_filtered = df_a_view[mask]
    render_classic_report_table(df_a_filtered, "لا توجد حسابات مسجلة")
    st.download_button("تصدير شجرة الحسابات (CSV)", df_a_view.to_csv(index=False).encode("utf-8-sig"), "شجرة_الحسابات.csv", "text/csv")
    render_print_toolbar("شجرة الحسابات", org, df_to_html_table(df_a_filtered), "شجرة_الحسابات", show_preview=False)

    acc_types = ["أصول", "خصوم", "حقوق ملكية", "إيرادات", "مصروفات"]
    bal_types = ["مدين", "دائن"]
    acc_add, acc_edit, acc_del = st.tabs(["إضافة حساب", "تعديل حساب", "حذف حساب"])

    with acc_add:
        with st.form("acc_add_form", clear_on_submit=True):
            c1, c2, c3, c4, c5 = st.columns(5)
            code_new = c1.text_input("رقم الحساب", placeholder="مثال: 1104")
            name_new = c2.text_input("اسم الحساب", placeholder="مثال: عهد وسلف")
            type_new = c3.selectbox("النوع", acc_types)
            bal_new = c4.selectbox("طبيعة الرصيد", bal_types, index=0 if type_new in ("أصول", "مصروفات") else 1)
            open_new = c5.number_input("الرصيد الافتتاحي", min_value=0.0, value=0.0, step=100.0)
            if st.form_submit_button("حفظ الحساب"):
                clean_code, clean_name = code_new.strip(), name_new.strip()
                if not clean_code or not clean_name:
                    st.error("يرجى إدخال رقم الحساب واسم الحساب.")
                else:
                    try:
                        conn.execute(
                            "INSERT INTO accounts (code, name, acc_type, bal_type, opening_bal) VALUES (?,?,?,?,?)",
                            (clean_code, clean_name, type_new, bal_new, float(open_new)),
                        )
                        conn.commit()
                        st.success(f"تمت إضافة الحساب {clean_code} - {clean_name}.")
                        st.rerun()
                    except sqlite3.IntegrityError:
                        conn.rollback()
                        st.error(f"رقم الحساب ({clean_code}) موجود مسبقاً.")

    with acc_edit:
        if df_a.empty:
            st.info("لا توجد حسابات للتعديل.")
        else:
            acc_codes_list = df_a["code"].tolist()
            sel_code_e = st.selectbox("اختر حساباً للتعديل", acc_codes_list, format_func=lambda c: f"{c} — {df_a.loc[df_a['code']==c, 'name'].iloc[0]}", key="acc_edit_sel")
            arow = df_a[df_a["code"] == sel_code_e].iloc[0]
            with st.form("acc_edit_form"):
                c1, c2, c3, c4, c5 = st.columns(5)
                c1.text_input("رقم الحساب", value=str(arow["code"]), disabled=True)
                name_e = c2.text_input("اسم الحساب", value=str(arow["name"]))
                type_e = c3.selectbox("النوع", acc_types, index=acc_types.index(str(arow["acc_type"])) if str(arow["acc_type"]) in acc_types else 0)
                bal_e = c4.selectbox("طبيعة الرصيد", bal_types, index=bal_types.index(str(arow["bal_type"])) if str(arow["bal_type"]) in bal_types else 0)
                open_e = c5.number_input("الرصيد الافتتاحي", min_value=0.0, value=float(arow["opening_bal"]), step=100.0)
                if st.form_submit_button("تحديث الحساب") and name_e.strip():
                    conn.execute("UPDATE accounts SET name=?, acc_type=?, bal_type=?, opening_bal=? WHERE code=?", (name_e.strip(), type_e, bal_e, float(open_e), str(sel_code_e)))
                    conn.commit()
                    st.success(f"تم تحديث الحساب {sel_code_e}.")
                    st.rerun()

    with acc_del:
        if df_a.empty:
            st.info("لا توجد حسابات للحذف.")
        else:
            acc_codes_list = df_a["code"].tolist()
            sel_code_d = st.selectbox("اختر حساباً للحذف", acc_codes_list, format_func=lambda c: f"{c} — {df_a.loc[df_a['code']==c, 'name'].iloc[0]}", key="acc_del_sel")
            arow_d = df_a[df_a["code"] == sel_code_d].iloc[0]
            jv_cnt = conn.execute("SELECT COUNT(*) FROM journal_entries WHERE debit_code=? OR credit_code=?", (str(sel_code_d), str(sel_code_d))).fetchone()[0]
            v_cnt = conn.execute("SELECT COUNT(*) FROM vouchers WHERE acc_code=? OR offset_code=?", (str(sel_code_d), str(sel_code_d))).fetchone()[0]
            pt_cnt = conn.execute("SELECT COUNT(*) FROM partners WHERE capital_acc_code=? OR draw_acc_code=?", (str(sel_code_d), str(sel_code_d))).fetchone()[0]
            if str(sel_code_d) in CORE_ACCOUNT_CODES:
                st.warning("هذا الحساب أساسي في النظام ولا يمكن حذفه.")
            elif jv_cnt > 0 or v_cnt > 0 or pt_cnt > 0:
                st.warning(f"لا يمكن حذف الحساب لارتباطه بـ: {jv_cnt} قيد، {v_cnt} سند، {pt_cnt} شريك.")
            elif float(arow_d["opening_bal"] or 0.0) != 0.0:
                st.warning("صفّر الرصيد الافتتاحي للحساب أولاً قبل حذفه.")
            else:
                if st.button("تأكيد حذف الحساب", type="primary", key="acc_del_btn"):
                    conn.execute("DELETE FROM accounts WHERE code=?", (str(sel_code_d),))
                    conn.commit()
                    st.success(f"تم حذف الحساب {sel_code_d}.")
                    st.rerun()

elif nav == "reports":
    rep_keys = ["tb", "led", "inc", "bs"]
    rep_labels = {"tb": "ميزان المراجعة", "led": "دفتر الأستاذ", "inc": "الأرباح والخسائر", "bs": "المركز المالي"}
    picked_rep = st.radio(
        "اختر التقرير", rep_keys,
        index=rep_keys.index(st.session_state.reports_tab) if st.session_state.reports_tab in rep_keys else 0,
        format_func=lambda k: rep_labels[k], horizontal=True, key="reports_selector_radio",
    )
    st.session_state.reports_tab = picked_rep
    df_tb = build_trial_balance(conn, bals)

    if picked_rep == "tb":
        tot_dr = float(df_tb["رصيد ختامي مدين"].sum()) if not df_tb.empty else 0.0
        tot_cr = float(df_tb["رصيد ختامي دائن"].sum()) if not df_tb.empty else 0.0
        c1, c2, c3 = st.columns(3)
        c1.metric("إجمالي مدين", f"{tot_dr:,.2f} {CURRENCY}")
        c2.metric("إجمالي دائن", f"{tot_cr:,.2f} {CURRENCY}")
        c3.metric("الفرق", f"{tot_dr - tot_cr:,.2f} {CURRENCY}")
        render_classic_report_table(df_tb, "لا توجد حسابات", show_total_nums=True)
        st.download_button("تصدير ميزان المراجعة", df_tb.to_csv(index=False).encode("utf-8-sig"), "ميزان_المراجعة.csv", "text/csv")
        render_print_toolbar("ميزان المراجعة", org, df_to_html_table(df_tb), "ميزان_المراجعة", height=420)
    elif picked_rep == "led":
        accs = conn.execute("SELECT code, name, bal_type, opening_bal FROM accounts ORDER BY code").fetchall()
        acc_map = {f"{a['code']} - {a['name']}": a for a in accs}
        pick = st.selectbox("اختر الحساب", list(acc_map.keys()))
        ar = acc_map[pick]
        df_led = build_ledger(conn, ar["code"], ar["bal_type"], float(ar["opening_bal"]))
        render_classic_report_table(df_led, "لا توجد حركات", show_total_nums=True)
        st.download_button("تصدير دفتر الأستاذ", df_led.to_csv(index=False).encode("utf-8-sig"), f"دفتر_أستاذ_{ar['code']}.csv", "text/csv")
        render_print_toolbar(f"دفتر الأستاذ — {pick}", org, df_to_html_table(df_led), f"دفتر_أستاذ_{ar['code']}", height=400)
    elif picked_rep == "inc":
        accs = conn.execute("SELECT code, name, acc_type FROM accounts ORDER BY code").fetchall()
        rev_rows = [{"الحساب": f"{a['code']} - {a['name']}", "المبلغ": round(bals.get(a["code"], 0.0), 2)} for a in accs if a["acc_type"] == "إيرادات"]
        exp_rows = [{"الحساب": f"{a['code']} - {a['name']}", "المبلغ": round(bals.get(a["code"], 0.0), 2)} for a in accs if a["acc_type"] == "مصروفات"]
        tot_rev = sum(r["المبلغ"] for r in rev_rows)
        tot_exp = sum(r["المبلغ"] for r in exp_rows)
        net_inc = tot_rev - tot_exp
        c1, c2, c3 = st.columns(3)
        c1.metric("إجمالي الإيرادات", f"{tot_rev:,.2f} {CURRENCY}")
        c2.metric("إجمالي المصروفات", f"{tot_exp:,.2f} {CURRENCY}")
        c3.metric("صافي الربح / الخسارة", f"{net_inc:,.2f} {CURRENCY}")
        st.markdown("**الإيرادات**")
        render_classic_report_table(pd.DataFrame(rev_rows), "لا توجد إيرادات", show_total_nums=True)
        st.markdown("**المصروفات**")
        render_classic_report_table(pd.DataFrame(exp_rows), "لا توجد مصروفات", show_total_nums=True)
        inc_html = (
            "<h4>الإيرادات</h4>" + df_to_html_table(pd.DataFrame(rev_rows))
            + "<h4>المصروفات</h4>" + df_to_html_table(pd.DataFrame(exp_rows))
            + f"<p><strong>صافي الربح / الخسارة: {net_inc:,.2f} {CURRENCY}</strong></p>"
        )
        render_print_toolbar("قائمة الدخل (الأرباح والخسائر)", org, inc_html, "قائمة_الدخل", height=420)
    else:
        accs = conn.execute("SELECT code, name, acc_type FROM accounts ORDER BY code").fetchall()
        rev_tot = sum(bals.get(a["code"], 0.0) for a in accs if a["acc_type"] == "إيرادات")
        exp_tot = sum(bals.get(a["code"], 0.0) for a in accs if a["acc_type"] == "مصروفات")
        net_inc = rev_tot - exp_tot
        assets = [{"الحساب": f"{a['code']} - {a['name']}", "الرصيد": round(bals.get(a["code"], 0.0), 2)} for a in accs if a["acc_type"] == "أصول"]
        liab = [{"الحساب": f"{a['code']} - {a['name']}", "الرصيد": round(bals.get(a["code"], 0.0), 2)} for a in accs if a["acc_type"] == "خصوم"]
        eq = [{"الحساب": f"{a['code']} - {a['name']}", "الرصيد": round(bals.get(a["code"], 0.0), 2)} for a in accs if a["acc_type"] == "حقوق ملكية"]
        eq.append({"الحساب": "صافي ربح/خسارة الفترة", "الرصيد": round(net_inc, 2)})
        tot_assets = sum(r["الرصيد"] for r in assets)
        tot_liab_eq = sum(r["الرصيد"] for r in liab) + sum(r["الرصيد"] for r in eq)
        c1, c2, c3 = st.columns(3)
        c1.metric("إجمالي الأصول", f"{tot_assets:,.2f} {CURRENCY}")
        c2.metric("إجمالي الخصوم وحقوق الملكية", f"{tot_liab_eq:,.2f} {CURRENCY}")
        c3.metric("الفرق", f"{tot_assets - tot_liab_eq:,.2f} {CURRENCY}")
        col_a, col_l = st.columns(2)
        with col_a:
            st.markdown("**الأصول**")
            render_classic_report_table(pd.DataFrame(assets), "لا توجد أصول", show_total_nums=True)
        with col_l:
            st.markdown("**الخصوم وحقوق الملكية**")
            render_classic_report_table(pd.DataFrame(liab + eq), "لا توجد خصوم أو حقوق ملكية", show_total_nums=True)
        bs_html = (
            "<h4>الأصول</h4>" + df_to_html_table(pd.DataFrame(assets))
            + "<h4>الخصوم وحقوق الملكية</h4>" + df_to_html_table(pd.DataFrame(liab + eq))
            + f"<p><strong>إجمالي الأصول: {tot_assets:,.2f} {CURRENCY} | إجمالي الخصوم وحقوق الملكية: {tot_liab_eq:,.2f} {CURRENCY}</strong></p>"
        )
        render_print_toolbar("قائمة المركز المالي", org, bs_html, "المركز_المالي", height=440)

elif nav == "partners":
    df_pt = pd.read_sql_query("SELECT * FROM partners ORDER BY id", conn)
    total_share = float(df_pt["share_pct"].sum()) if not df_pt.empty else 0.0
    total_capital = float(df_pt["capital"].sum()) if not df_pt.empty else 0.0
    accs_cash = conn.execute("SELECT code, name FROM accounts WHERE code IN ('1101','1102','1103') ORDER BY code").fetchall()
    cash_opts = {f"{a['code']} - {a['name']}": a["code"] for a in accs_cash} or {"1102 - البنك الرئيسي": "1102"}

    col_sync1, col_sync2, col_sync3, col_sync4 = st.columns([2, 1.5, 1.3, 1.2])
    sync_dr = cash_opts[col_sync1.selectbox("حساب إيداع/مزامنة رأس المال", list(cash_opts.keys()), index=min(1, len(cash_opts) - 1), key="sync_cap_dr")]
    col_sync2.metric("إجمالي رؤوس أموال الشركاء", f"{total_capital:,.2f} {CURRENCY}")
    if col_sync3.button("مزامنة وترحيل", use_container_width=True):
        cnt = sync_all_partners_capital(conn, debit_acc_code=str(sync_dr), username=str(user["username"]), force_update=True)
        conn.commit()
        st.success(f"تمت مزامنة وترحيل {cnt} قيد رأس مال.")
        st.rerun()
    if col_sync4.button("استعادة الشركاء", use_container_width=True, disabled=not df_pt.empty):
        added = seed_default_partners(conn, debit_acc_code=str(sync_dr), username=str(user["username"]))
        conn.commit()
        st.success(f"تمت استعادة {added} شركاء مع حساباتهم.")
        st.rerun()

    df_pt_view = df_pt.rename(columns={
        "id": "م", "name": "اسم الشريك", "phone": "الجوال", "share_pct": "النسبة %",
        "capital": "رأس المال", "withdrawn": "المسحوبات",
        "capital_acc_code": "حساب رأس المال", "draw_acc_code": "حساب المسحوبات",
    })
    if not df_pt.empty and abs(total_share - 100.0) > 0.01:
        st.warning(f"مجموع نسب الشركاء الحالي {total_share:.2f}% (يفضل أن يساوي 100%).")

    pt_list, pt_add, pt_edit, pt_del = st.tabs(["قائمة الشركاء", "إضافة شريك", "تعديل شريك", "حذف شريك"])
    with pt_list:
        search_pt = st.text_input("بحث في قائمة الشركاء (بالاسم أو رقم الحساب)", key="pt_search")
        df_pt_filtered = df_pt_view
        if search_pt.strip() and not df_pt_view.empty:
            q = search_pt.strip()
            mask = (
                df_pt_view["اسم الشريك"].astype(str).str.contains(q, case=False, na=False)
                | df_pt_view["حساب رأس المال"].astype(str).str.contains(q, case=False, na=False)
                | df_pt_view["حساب المسحوبات"].astype(str).str.contains(q, case=False, na=False)
            )
            df_pt_filtered = df_pt_view[mask]
        render_classic_report_table(df_pt_filtered, "لا يوجد شركاء مسجلون.")

    with pt_add:
        with st.form("pt_add_form", clear_on_submit=True):
            c1, c2, c3, c4, c5, c6 = st.columns(6)
            pname = c1.text_input("اسم الشريك")
            pphone = c2.text_input("الجوال")
            pshare = c3.number_input("النسبة %", min_value=0.0, max_value=100.0, value=0.0, step=0.01)
            pcap = c4.number_input("رأس المال", min_value=0.0, value=0.0, step=1000.0)
            pwith = c5.number_input("المسحوبات", min_value=0.0, value=0.0, step=500.0)
            cash_dr = cash_opts[c6.selectbox("حساب إيداع رأس المال", list(cash_opts.keys()))]
            if st.form_submit_button("حفظ الشريك وإنشاء حساباته") and pname.strip():
                cur = conn.execute("INSERT INTO partners (name, phone, share_pct, capital, withdrawn) VALUES (?,?,?,?,?)", (pname.strip(), pphone.strip(), float(pshare), float(pcap), float(pwith)))
                pid = int(cur.lastrowid)
                ensure_partner_accounts(conn, pid, pname.strip())
                sync_partner_capital_journal(conn, pid, str(cash_dr), str(user["username"]))
                sync_partner_withdrawal_journal(conn, pid, str(cash_dr), str(user["username"]))
                conn.commit()
                st.rerun()

    with pt_edit:
        if df_pt.empty:
            st.info("لا يوجد شركاء للتعديل.")
        else:
            pid = st.selectbox("اختر شريكاً للتعديل", df_pt["id"].tolist(), format_func=lambda i: f"{df_pt.loc[df_pt['id']==i,'name'].iloc[0]}", key="pt_edit_sel")
            prow = df_pt[df_pt["id"] == pid].iloc[0]
            with st.form("pt_edit_form"):
                c1, c2, c3, c4, c5, c6 = st.columns(6)
                pname = c1.text_input("اسم الشريك", value=str(prow["name"]))
                pphone = c2.text_input("الجوال", value=str(prow["phone"]))
                pshare = c3.number_input("النسبة %", min_value=0.0, max_value=100.0, value=float(prow["share_pct"]), step=0.01)
                pcap = c4.number_input("رأس المال", min_value=0.0, value=float(prow["capital"]), step=1000.0)
                pwith = c5.number_input("المسحوبات", min_value=0.0, value=float(prow["withdrawn"]), step=500.0)
                cash_dr = cash_opts[c6.selectbox("حساب إيداع/صرف التسوية", list(cash_opts.keys()), index=min(1, len(cash_opts) - 1))]
                if st.form_submit_button("تحديث بيانات الشريك وحساباته") and pname.strip():
                    conn.execute("UPDATE partners SET name=?, phone=?, share_pct=?, capital=?, withdrawn=? WHERE id=?", (pname.strip(), pphone.strip(), float(pshare), float(pcap), float(pwith), int(pid)))
                    ensure_partner_accounts(conn, int(pid), pname.strip())
                    sync_partner_capital_journal(conn, int(pid), str(cash_dr), str(user["username"]))
                    sync_partner_withdrawal_journal(conn, int(pid), str(cash_dr), str(user["username"]))
                    conn.commit()
                    st.rerun()

    with pt_del:
        if df_pt.empty:
            st.info("لا يوجد شركاء للحذف.")
        else:
            pid = st.selectbox("اختر شريكاً للحذف", df_pt["id"].tolist(), format_func=lambda i: f"{df_pt.loc[df_pt['id']==i,'name'].iloc[0]}", key="pt_del_sel")
            del_accs = st.checkbox("حذف حسابات رأس المال والمسحوبات الخاصة بالشريك من شجرة الحسابات", value=True, key="pt_del_accs")
            if st.button("تأكيد حذف الشريك", type="primary"):
                prow_del = df_pt[df_pt["id"] == pid].iloc[0]
                cap_code, draw_code = str(prow_del["capital_acc_code"] or ""), str(prow_del["draw_acc_code"] or "")
                conn.execute("DELETE FROM journal_entries WHERE source_partner_id=?", (int(pid),))
                conn.execute("DELETE FROM partners WHERE id=?", (int(pid),))
                if del_accs:
                    if cap_code and cap_code != "3100":
                        conn.execute("DELETE FROM accounts WHERE code=?", (cap_code,))
                    if draw_code and draw_code != "3200":
                        conn.execute("DELETE FROM accounts WHERE code=?", (draw_code,))
                conn.commit()
                st.rerun()

    st.subheader("تسجيل ربح من عميل")
    custs = conn.execute("SELECT code, name FROM customers ORDER BY name").fetchall()
    cmap = {f"{c['code']} - {c['name']}": (c["code"], c["name"]) for c in custs}
    with st.form("cp_add", clear_on_submit=True):
        c1, c2, c3, c4, c5 = st.columns(5)
        cpick = c1.selectbox("العميل", list(cmap.keys()) if cmap else ["— لا يوجد عميل —"])
        tx_ref = c2.text_input("رقم العملية", value="عملية-101")
        tx_dt = c3.date_input("التاريخ", value=date.today())
        p_amt = c4.number_input("الربح المحقق", min_value=0.0, step=500.0)
        c_amt = c5.number_input("المبلغ المحصل", min_value=0.0, step=500.0)
        notes = st.text_input("ملاحظات")
        if st.form_submit_button("حفظ ربح العميل") and cmap and p_amt > 0:
            ccode, cname = cmap[cpick]
            conn.execute(
                "INSERT INTO customer_profits (customer_code, customer_name, tx_ref, realized_date, profit_amount, collected_amount, notes, created_by) VALUES (?,?,?,?,?,?,?,?)",
                (ccode, cname, tx_ref.strip(), tx_dt.isoformat(), float(p_amt), float(c_amt), notes.strip(), user["username"]),
            )
            conn.commit()
            st.rerun()

    st.subheader("تقرير الأرباح والمستحقات للشركاء")
    fb_pct_pt = st.number_input("نسبة الربح التقديري من المدفوع (عند عدم تسجيل ربح صريح %)", min_value=0.0, max_value=100.0, value=100.0, step=1.0, key="pt_fb_pct")
    df_cust_pt, df_pt_sum, df_dist = build_customer_profit_reports(conn, fallback_profit_pct=float(fb_pct_pt))
    render_classic_report_table(df_pt_sum, "لا يوجد شركاء مسجلون", show_total_nums=True)
    render_classic_report_table(df_dist, "لا توجد أرباح موزعة", show_total_nums=True)
    pt_body = (
        "<h4>ملخص أرباح ومستحقات الشركاء</h4>" + df_to_html_table(df_pt_sum)
        + "<h4>توزيع الأرباح حسب العميل والشريك</h4>" + df_to_html_table(df_dist)
    )
    render_print_toolbar("تقرير الشركاء والأرباح والمستحقات", org, pt_body, "تقرير_الشركاء_والأرباح", height=440)
    if not df_pt.empty:
        st.subheader("إرسال رابط تقرير الإدارة عبر واتساب")
        base_url = st.text_input("رابط التطبيق الأساسي", value="http://localhost:8501")
        report_link = f"{base_url.rstrip('/')}/?report_token={org['mgmt_report_token']}"
        for _, pt in df_pt.iterrows():
            sh_tot = float(df_pt_sum.loc[df_pt_sum["الشريك"] == pt["name"], "إجمالي الحصص"].iloc[0]) if not df_pt_sum.empty and (df_pt_sum["الشريك"] == pt["name"]).any() else 0.0
            msg = f"مرحباً {pt['name']}، إجمالي حصتك من الأرباح {sh_tot:,.2f} {CURRENCY}. رابط التقرير: {report_link}"
            wa_url = build_whatsapp_url(str(pt["phone"] or ""), msg)
            st.markdown(f"- **{pt['name']}** ({pt['phone'] or 'بدون جوال'}): [إرسال عبر واتساب]({wa_url})")

elif nav == "settings":
    with st.form("org_form"):
        c1, c2 = st.columns(2)
        oname = c1.text_input("اسم المنشأة", value=org["name"])
        ocr = c2.text_input("السجل التجاري", value=org["cr_number"])
        c3, c4 = st.columns(2)
        ophone = c3.text_input("الهاتف", value=org["phone"])
        oaddr = c4.text_input("العنوان", value=org["address"])
        logo_file = st.file_uploader("شعار المنشأة (PNG/JPG)", type=["png", "jpg", "jpeg"])
        if st.form_submit_button("حفظ إعدادات المنشأة"):
            logo_b64 = org["logo_base64"] or ""
            if logo_file is not None:
                mime = logo_file.type or "image/png"
                logo_b64 = f"data:{mime};base64,{base64.b64encode(logo_file.getvalue()).decode('ascii')}"
            conn.execute("UPDATE org_settings SET name=?, cr_number=?, phone=?, address=?, logo_base64=? WHERE id=1", (oname.strip(), ocr.strip(), ophone.strip(), oaddr.strip(), logo_b64))
            conn.commit()
            st.success("تم حفظ الإعدادات.")
            st.rerun()

    org_info_html = (
        f"<table><tr><th>اسم المنشأة</th><td>{html.escape(org['name'])}</td><th>السجل التجاري</th><td>{html.escape(org['cr_number'])}</td></tr>"
        f"<tr><th>الهاتف</th><td>{html.escape(org['phone'])}</td><th>العنوان</th><td>{html.escape(org['address'])}</td></tr></table>"
    )
    render_print_toolbar("بيانات المنشأة الرسمية", org, org_info_html, "بيانات_المنشأة", show_preview=False)

    st.subheader("رابط تقارير الإدارة (قراءة فقط)")
    st.code(f"?report_token={org['mgmt_report_token']}")
    if st.button("توليد رمز رابط جديد"):
        conn.execute("UPDATE org_settings SET mgmt_report_token=? WHERE id=1", (secrets.token_urlsafe(12),))
        conn.commit()
        st.rerun()

    if user["role"] == "مدير النظام":
        st.divider()
        st.subheader("تصفير البيانات التشغيلية (البدء من الصفر)")
        confirm_zero = st.checkbox("أؤكد حذف جميع القيود والسندات والعملاء والشركاء وكشوف الأهلية وتصفير الأرصدة الافتتاحية")
        if st.button("تصفير البيانات الآن", type="primary", disabled=not confirm_zero):
            zero_operational_data(conn)
            st.success("تم تصفير البيانات التشغيلية بنجاح.")
            st.rerun()
