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

KINGDOM_TOWER_BANNER_SVG = """<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 1400 220' preserveAspectRatio='xMidYMax slice'>
  <defs>
    <linearGradient id='bgSky' x1='0' y1='0' x2='1' y2='0'>
      <stop offset='0%' stop-color='#2E1065'/>
      <stop offset='50%' stop-color='#4C1D95'/>
      <stop offset='100%' stop-color='#6D28D9'/>
    </linearGradient>
    <linearGradient id='towerFill' x1='0' y1='0' x2='0' y2='1'>
      <stop offset='0%' stop-color='#F5F3FF' stop-opacity='0.95'/>
      <stop offset='55%' stop-color='#DDD6FE' stop-opacity='0.82'/>
      <stop offset='100%' stop-color='#A78BFA' stop-opacity='0.55'/>
    </linearGradient>
    <linearGradient id='goldRim' x1='0' y1='0' x2='1' y2='0'>
      <stop offset='0%' stop-color='#EAB308' stop-opacity='0.15'/>
      <stop offset='50%' stop-color='#FDE047' stop-opacity='0.95'/>
      <stop offset='100%' stop-color='#EAB308' stop-opacity='0.15'/>
    </linearGradient>
  </defs>
  <rect width='1400' height='220' fill='url(#bgSky)'/>
  <circle cx='700' cy='115' r='165' fill='#A78BFA' fill-opacity='0.16'/>
  <g fill='#DDD6FE' fill-opacity='0.18'>
    <rect x='110' y='138' width='56' height='82' rx='3'/>
    <rect x='180' y='115' width='68' height='105' rx='3'/>
    <rect x='262' y='152' width='54' height='68' rx='3'/>
    <rect x='330' y='128' width='62' height='92' rx='3'/>
    <rect x='1008' y='132' width='60' height='88' rx='3'/>
    <rect x='1082' y='108' width='72' height='112' rx='3'/>
    <rect x='1168' y='145' width='58' height='75' rx='3'/>
    <rect x='1240' y='122' width='54' height='98' rx='3'/>
  </g>
  <g fill='url(#towerFill)' stroke='url(#goldRim)' stroke-width='2'>
    <path d='M632 220 L656 155 L678 92 L693 34 L699 10 L700 4 L701 10 L707 34 L722 92 L744 155 L768 220 Z'/>
    <path d='M668 106 Q700 48 732 106 Q700 76 668 106 Z' fill='#3B0764' fill-opacity='0.55'/>
  </g>
  <line x1='0' y1='218' x2='1400' y2='218' stroke='url(#goldRim)' stroke-width='2.5'/>
</svg>"""
KINGDOM_TOWER_BANNER_URI = "data:image/svg+xml;base64," + base64.b64encode(
    KINGDOM_TOWER_BANNER_SVG.encode("utf-8")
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

    jeby_products = [
        ("جيبي للتمويل (Jeby) - كاش", "تمويل كاش فوري", 0.45, 0.3333, 4000.0, 18.00, 36, 1.0, 500.0, 50000.0),
        ("جيبي للتمويل (Jeby) - شخصي", "تمويل شخصي", 0.45, 0.3333, 4000.0, 14.20, 60, 1.0, 3000.0, 300000.0),
    ]
    for jp in jeby_products:
        exists = cur.execute("SELECT id FROM providers WHERE name = ? LIMIT 1", (jp[0],)).fetchone()
        if not exists:
            cur.execute(
                "INSERT INTO providers (kind, name, product, gov_dbr, priv_dbr, min_salary, apr, max_months, fee_pct, fee_cap, max_amount, active) VALUES ('finance', ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1)",
                jp,
            )
        else:
            cur.execute(
                "UPDATE providers SET kind='finance', active=1 WHERE id=?",
                (int(exists["id"]),),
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
    shares = [round(amount * (float(pt["share_pct"] or 0.0) / total_pct), 2) for p
