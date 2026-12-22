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
    page_title="منظومة إدارة المكاتب المحاسبية",
    page_icon="🏛️",
    layout="wide",
    initial_sidebar_state="expanded",
)

OFFICES: dict[str, dict[str, str]] = {
    "debt": {
        "key": "debt",
        "label": "مكتب ضمان السداد لتحصيل الديون",
        "cr": "1010887766",
        "phone": "0500000000",
        "address": "الرياض",
        "db_env": "SADAD_DB_PATH",
        "default_db": "/tmp/sadad_guarantee_zero.db",
        "has_partners": "1",
    },
    "services": {
        "key": "services",
        "label": "مكتب وسام نظم التميز للخدمات العامة",
        "cr": "1010998877",
        "phone": "0500000001",
        "address": "الرياض",
        "db_env": "WISSAM_DB_PATH",
        "default_db": "/tmp/wissam_services_zero.db",
        "has_partners": "0",
    },
}

CURRENCY = "ر.س"
KIND_AR = {"receipt": "سند قبض", "payment": "سند صرف"}
STATUS_AR = {"Draft": "مسودة", "Posted": "مرحّل", "Cancelled": "ملغي"}
PROVIDER_KIND_AR = {"bank": "بنك", "finance": "شركة تمويل"}
PAYMENT_TYPE_AR = {"cash": "كاش", "credit": "آجل", "pos": "شبكة", "transfer": "تحويل بنكي"}

CORE_ACCOUNT_CODES = {
    "1101", "1102", "1103", "1201",
    "2101", "2102", "3100", "3200", "4101",
    "5101", "5102", "5103",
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

SERVICES_CATALOG_SEED = [
    ("أُجور / أذر", "أُجور / أذر", 350.0, "إصدار وتحديث أُجور / أذر"),
    ("إقامة عامل", "جوازات", 650.0, "تجديد أو إصدار إقامة"),
    ("نقل كفالة", "قوى / عمالة", 1200.0, "نقل خدمات منشأة"),
    ("سجل تجاري", "تجارة", 500.0, "إصدار أو تجديد سجل"),
    ("تعقيب بلدي", "بلديات", 800.0, "متابعة رخص وموافقات"),
]

COA_SEED = [
    ("1101", "الصندوق الرئيسي", "أصول", "مدين", 0.0),
    ("1102", "البنك الرئيسي", "أصول", "مدين", 0.0),
    ("1103", "الشبكة / نقاط البيع", "أصول", "مدين", 0.0),
    ("1201", "ذمم العملاء", "أصول", "مدين", 0.0),
    ("2101", "التزامات وجهات تمويلية", "خصوم", "دائن", 0.0),
    ("2102", "مستحقات المعقبين", "خصوم", "دائن", 0.0),
    ("3100", "رأس المال", "حقوق ملكية", "دائن", 0.0),
    ("3200", "مسحوبات الشركاء", "حقوق ملكية", "مدين", 0.0),
    ("4101", "إيرادات الخدمات والتحصيل", "إيرادات", "دائن", 0.0),
    ("5101", "مصروفات رواتب وعمولات", "مصروفات", "مدين", 0.0),
    ("5102", "مصروفات تشغيل وإيجار", "مصروفات", "مدين", 0.0),
    ("5103", "خصم / مصروف التعقيب", "مصروفات", "مدين", 0.0),
]

CLASSIC_ICONS: dict[str, str] = {
    "dashboard": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="3" y="3" width="8" height="8" rx="1.5"/><rect x="13" y="3" width="8" height="5" rx="1.5"/><rect x="13" y="10" width="8" height="11" rx="1.5"/><rect x="3" y="13" width="8" height="8" rx="1.5"/></svg>',
    "customers": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/><path d="M22 21v-2a4 4 0 0 0-3-3.87"/><path d="M16 3.13a4 4 0 0 1 0 7.75"/></svg>',
    "eligibility": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="4" y="2" width="16" height="20" rx="2"/><line x1="8" y1="6" x2="16" y2="6"/><line x1="8" y1="10" x2="16" y2="10"/><line x1="8" y1="14" x2="12" y2="14"/><line x1="8" y1="18" x2="12" y2="18"/></svg>',
    "providers": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M3 10h18"/><path d="M5 10v10"/><path d="M9 10v10"/><path d="M15 10v10"/><path d="M19 10v10"/><path d="M2 20h20"/><path d="M12 3 2 10h20L12 3z"/></svg>',
    "invoices": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M4 2h16v20l-4-2-4 2-4-2-4 2V2z"/><line x1="8" y1="7" x2="16" y2="7"/><line x1="8" y1="11" x2="16" y2="11"/><line x1="8" y1="15" x2="13" y2="15"/></svg>',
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
    return f"https://wa.me/{clean}?text={encoded_text}" if clean else f"https://wa.me/?text={encoded_text}"


def get_logo_data_uri(org_row: sqlite3.Row) -> str:
    try:
        b64 = (org_row["logo_base64"] or "").strip()
    except (KeyError, IndexError):
        b64 = ""
    if not b64:
        return ""
    return b64 if b64.startswith("data:image/") else f"data:image/png;base64,{b64}"


def resolve_office_db_path(office_key: str) -> str:
    cfg = OFFICES.get(office_key, OFFICES["debt"])
    return os.environ.get(cfg["db_env"], cfg["default_db"])


@st.cache_resource
def get_conn(db_path: str) -> sqlite3.Connection:
    os.makedirs(os.path.dirname(db_path) or ".", exist_ok=True)
    conn = sqlite3.connect(db_path, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn


def ensure_partner_accounts(conn: sqlite3.Connection, partner_id: int, partner_name: str) -> tuple[str, str]:
    row = conn.execute("SELECT capital_acc_code, draw_acc_code FROM partners WHERE id = ?", (int(partner_id),)).fetchone()
    old_cap = row["capital_acc_code"] if row else None
    old_draw = row["draw_acc_code"] if row else None
    cap_code = old_cap if old_cap and str(old_cap) != "3100" else f"31{int(partner_id):02d}"
    draw_code = old_draw if old_draw and str(old_draw) != "3200" else f"32{int(partner_id):02d}"
    clean_name = str(partner_name).strip()
    for code, name, bal in [
        (cap_code, f"رأس مال الشريك - {clean_name}", "دائن"),
        (draw_code, f"مسحوبات الشريك - {clean_name}", "مدين"),
    ]:
        if conn.execute("SELECT code FROM accounts WHERE code = ?", (code,)).fetchone():
            conn.execute("UPDATE accounts SET name=?, acc_type='حقوق ملكية', bal_type=? WHERE code=?", (name, bal, code))
        else:
            conn.execute("INSERT INTO accounts (code, name, acc_type, bal_type, opening_bal) VALUES (?, ?, 'حقوق ملكية', ?, 0.0)", (code, name, bal))
    conn.execute("UPDATE partners SET capital_acc_code = ?, draw_acc_code = ? WHERE id = ?", (cap_code, draw_code, int(partner_id)))
    return cap_code, draw_code


def sync_partner_capital_journal(conn: sqlite3.Connection, partner_id: int, debit_acc_code: str = "1102", username: str = "system") -> None:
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
            conn.execute("UPDATE journal_entries SET jv_no=?, debit_code=?, credit_code=?, amount=?, description=?, status='Posted' WHERE id=?", (jv_no, dr_code, cap_acc, cap, desc, int(existing["id"])))
        else:
            conn.execute(
                "INSERT INTO journal_entries (jv_no, j_date, debit_code, credit_code, amount, description, source_type, source_partner_id, status, created_by) VALUES (?,?,?,?,?,?,'partner_capital',?,'Posted',?)",
                (jv_no, date.today().isoformat(), dr_code, cap_acc, cap, desc, int(partner_id), str(username)),
            )
    else:
        conn.execute("DELETE FROM journal_entries WHERE source_partner_id = ? AND source_type = 'partner_capital'", (int(partner_id),))


def sync_partner_withdrawal_journal(conn: sqlite3.Connection, partner_id: int, credit_acc_code: str = "1102", username: str = "system") -> None:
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
            conn.execute("UPDATE journal_entries SET jv_no=?, debit_code=?, credit_code=?, amount=?, description=?, status='Posted' WHERE id=?", (jv_no, draw_acc, cr_code, wd, desc, int(existing["id"])))
        else:
            conn.execute(
                "INSERT INTO journal_entries (jv_no, j_date, debit_code, credit_code, amount, description, source_type, source_partner_id, status, created_by) VALUES (?,?,?,?,?,?,'partner_draw',?,'Posted',?)",
                (jv_no, date.today().isoformat(), draw_acc, cr_code, wd, desc, int(partner_id), str(username)),
            )
    else:
        conn.execute("DELETE FROM journal_entries WHERE source_partner_id = ? AND source_type = 'partner_draw'", (int(partner_id),))


def sync_all_partners_capital(conn: sqlite3.Connection, debit_acc_code: str = "1102", username: str = "system", force_update: bool = False) -> int:
    synced = 0
    for p in conn.execute("SELECT id, capital, withdrawn FROM partners ORDER BY id").fetchall():
        pid = int(p["id"])
        cap = float(p["capital"] or 0.0)
        wd = float(p["withdrawn"] or 0.0)
        has_cap_jv = conn.execute("SELECT id FROM journal_entries WHERE source_partner_id = ? AND source_type = 'partner_capital'", (pid,)).fetchone() is not None
        if cap > 0 and (force_update or not has_cap_jv):
            sync_partner_capital_journal(conn, pid, debit_acc_code, str(username))
            synced += 1
        elif cap <= 0 and has_cap_jv:
            conn.execute("DELETE FROM journal_entries WHERE source_partner_id = ? AND source_type = 'partner_capital'", (pid,))
        if wd > 0 or force_update:
            sync_partner_withdrawal_journal(conn, pid, debit_acc_code, str(username))
    return synced


def seed_default_partners(conn: sqlite3.Connection, debit_acc_code: str = "1102", username: str = "system") -> int:
    if conn.execute("SELECT COUNT(*) FROM partners").fetchone()[0] > 0:
        return 0
    added = 0
    for name, phone, share_pct, capital, withdrawn in DEFAULT_PARTNERS_SEED:
        cur = conn.execute("INSERT INTO partners (name, phone, share_pct, capital, withdrawn) VALUES (?,?,?,?,?)", (name, phone, float(share_pct), float(capital), float(withdrawn)))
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
            cur.execute("INSERT INTO providers (kind, name, product, gov_dbr, priv_dbr, min_salary, apr, max_months, fee_pct, fee_cap, max_amount, active) VALUES ('bank', ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1)", row)
        for row in FINANCE_SEED:
            cur.execute("INSERT INTO providers (kind, name, product, gov_dbr, priv_dbr, min_salary, apr, max_months, fee_pct, fee_cap, max_amount, active) VALUES ('finance', ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1)", row)
        return
    for jp in [
        ("جيبي للتمويل (Jeby) - كاش", "تمويل كاش فوري", 0.45, 0.3333, 4000.0, 18.00, 36, 1.0, 500.0, 50000.0),
        ("جيبي للتمويل (Jeby) - شخصي", "تمويل شخصي", 0.45, 0.3333, 4000.0, 14.20, 60, 1.0, 3000.0, 300000.0),
    ]:
        exists = cur.execute("SELECT id FROM providers WHERE name = ? LIMIT 1", (jp[0],)).fetchone()
        if not exists:
            cur.execute("INSERT INTO providers (kind, name, product, gov_dbr, priv_dbr, min_salary, apr, max_months, fee_pct, fee_cap, max_amount, active) VALUES ('finance', ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1)", jp)
        else:
            cur.execute("UPDATE providers SET kind='finance', active=1 WHERE id=?", (int(exists["id"]),))


def ensure_default_services(conn: sqlite3.Connection) -> None:
    if conn.execute("SELECT COUNT(*) FROM service_items").fetchone()[0] == 0:
        conn.executemany(
            "INSERT INTO service_items (name, category, default_price, notes, active) VALUES (?,?,?,?,1)",
            SERVICES_CATALOG_SEED,
        )


def init_db(conn: sqlite3.Connection, office_key: str) -> None:
    cfg = OFFICES.get(office_key, OFFICES["debt"])
    has_partners = cfg["has_partners"] == "1"
    cur = conn.cursor()
    cur.executescript(
        """
        CREATE TABLE IF NOT EXISTS org_settings (
            id INTEGER PRIMARY KEY CHECK (id = 1),
            name TEXT NOT NULL, cr_number TEXT NOT NULL, phone TEXT NOT NULL,
            address TEXT NOT NULL, mgmt_report_token TEXT NOT NULL, logo_base64 TEXT DEFAULT ''
        );
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT, username TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL, role TEXT NOT NULL, active INTEGER NOT NULL DEFAULT 1, must_change_pw INTEGER NOT NULL DEFAULT 0
        );
        CREATE TABLE IF NOT EXISTS accounts (
            code TEXT PRIMARY KEY, name TEXT NOT NULL, acc_type TEXT NOT NULL, bal_type TEXT NOT NULL, opening_bal REAL NOT NULL DEFAULT 0.0
        );
        CREATE TABLE IF NOT EXISTS providers (
            id INTEGER PRIMARY KEY AUTOINCREMENT, kind TEXT NOT NULL, name TEXT UNIQUE NOT NULL, product TEXT NOT NULL,
            gov_dbr REAL NOT NULL DEFAULT 0.45, priv_dbr REAL NOT NULL DEFAULT 0.3333, min_salary REAL NOT NULL DEFAULT 4000.0,
            apr REAL NOT NULL DEFAULT 5.0, max_months INTEGER NOT NULL DEFAULT 60, fee_pct REAL NOT NULL DEFAULT 1.0,
            fee_cap REAL NOT NULL DEFAULT 5000.0, max_amount REAL NOT NULL DEFAULT 1000000.0, active INTEGER NOT NULL DEFAULT 1
        );
        CREATE TABLE IF NOT EXISTS customers (
            id INTEGER PRIMARY KEY AUTOINCREMENT, code TEXT UNIQUE NOT NULL, name TEXT NOT NULL, phone TEXT NOT NULL, sector TEXT NOT NULL,
            salary REAL NOT NULL DEFAULT 0.0, installments REAL NOT NULL DEFAULT 0.0, obligations REAL NOT NULL DEFAULT 0.0,
            simah TEXT NOT NULL DEFAULT 'منتظم', total_debt REAL NOT NULL DEFAULT 0.0, paid_amount REAL NOT NULL DEFAULT 0.0,
            entry_date TEXT DEFAULT '', notes TEXT DEFAULT ''
        );
        CREATE TABLE IF NOT EXISTS service_items (
            id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT UNIQUE NOT NULL, category TEXT NOT NULL DEFAULT 'عام',
            default_price REAL NOT NULL DEFAULT 0.0, notes TEXT DEFAULT '', active INTEGER NOT NULL DEFAULT 1
        );
        CREATE TABLE IF NOT EXISTS sales_invoices (
            id INTEGER PRIMARY KEY AUTOINCREMENT, invoice_no TEXT UNIQUE NOT NULL, inv_date TEXT NOT NULL,
            customer_name TEXT NOT NULL, service_name TEXT NOT NULL, agent_name TEXT DEFAULT '', agent_phone TEXT DEFAULT '',
            payment_type TEXT NOT NULL DEFAULT 'cash', gross_amount REAL NOT NULL DEFAULT 0.0, follow_up_deduction REAL NOT NULL DEFAULT 0.0,
            net_amount REAL NOT NULL DEFAULT 0.0, notes TEXT DEFAULT '', status TEXT NOT NULL DEFAULT 'Posted', created_by TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS vouchers (
            id INTEGER PRIMARY KEY AUTOINCREMENT, voucher_no TEXT UNIQUE NOT NULL, kind TEXT NOT NULL, v_date TEXT NOT NULL,
            party TEXT NOT NULL, amount REAL NOT NULL, method TEXT NOT NULL, acc_code TEXT NOT NULL, offset_code TEXT NOT NULL,
            description TEXT DEFAULT '', status TEXT NOT NULL DEFAULT 'Draft', created_by TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS journal_entries (
            id INTEGER PRIMARY KEY AUTOINCREMENT, jv_no TEXT UNIQUE NOT NULL, j_date TEXT NOT NULL,
            debit_code TEXT NOT NULL, credit_code TEXT NOT NULL, amount REAL NOT NULL, description TEXT DEFAULT '',
            service_name TEXT DEFAULT '', agent_name TEXT DEFAULT '', agent_phone TEXT DEFAULT '',
            source_type TEXT NOT NULL DEFAULT 'manual', source_voucher_id INTEGER, source_partner_id INTEGER, source_invoice_id INTEGER,
            status TEXT NOT NULL DEFAULT 'Posted', created_by TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS partners (
            id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL, phone TEXT NOT NULL, share_pct REAL NOT NULL,
            capital REAL NOT NULL DEFAULT 0.0, withdrawn REAL NOT NULL DEFAULT 0.0,
            capital_acc_code TEXT NOT NULL DEFAULT '3100', draw_acc_code TEXT NOT NULL DEFAULT '3200'
        );
        CREATE TABLE IF NOT EXISTS customer_profits (
            id INTEGER PRIMARY KEY AUTOINCREMENT, customer_code TEXT NOT NULL, customer_name TEXT NOT NULL, tx_ref TEXT NOT NULL,
            realized_date TEXT NOT NULL, profit_amount REAL NOT NULL DEFAULT 0.0, collected_amount REAL NOT NULL DEFAULT 0.0,
            notes TEXT DEFAULT '', created_by TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS assessments (
            id INTEGER PRIMARY KEY AUTOINCREMENT, created_at TEXT NOT NULL, customer_name TEXT NOT NULL, sector TEXT NOT NULL,
            simah TEXT NOT NULL, salary REAL NOT NULL DEFAULT 0.0, obligations REAL NOT NULL DEFAULT 0.0, dbr_pct REAL NOT NULL DEFAULT 0.0,
            dbr_cap_pct REAL NOT NULL DEFAULT 45.0, available_installment REAL NOT NULL DEFAULT 0.0, provider_kind TEXT NOT NULL,
            provider_name TEXT NOT NULL, product TEXT NOT NULL, requested_amount REAL NOT NULL DEFAULT 0.0,
            max_eligible_amount REAL NOT NULL DEFAULT 0.0, estimated_amount REAL NOT NULL DEFAULT 0.0, months INTEGER NOT NULL DEFAULT 48,
            apr REAL NOT NULL DEFAULT 0.0, monthly_installment REAL NOT NULL DEFAULT 0.0, admin_fee REAL NOT NULL DEFAULT 0.0,
            total_profit REAL NOT NULL DEFAULT 0.0, total_repayment REAL NOT NULL DEFAULT 0.0, net_received REAL NOT NULL DEFAULT 0.0,
            eligible INTEGER NOT NULL DEFAULT 0, status_text TEXT NOT NULL DEFAULT 'غير مؤهل', reason TEXT NOT NULL DEFAULT ''
        );
        """
    )
    jv_cols = {r["name"] for r in cur.execute("PRAGMA table_info(journal_entries)").fetchall()}
    for col, ddl in [
        ("service_name", "TEXT DEFAULT ''"),
        ("agent_name", "TEXT DEFAULT ''"),
        ("agent_phone", "TEXT DEFAULT ''"),
        ("source_invoice_id", "INTEGER"),
    ]:
        if col not in jv_cols:
            cur.execute(f"ALTER TABLE journal_entries ADD COLUMN {col} {ddl}")

    if cur.execute("SELECT COUNT(*) FROM org_settings").fetchone()[0] == 0:
        cur.execute(
            "INSERT INTO org_settings (id, name, cr_number, phone, address, mgmt_report_token, logo_base64) VALUES (1, ?, ?, ?, ?, ?, '')",
            (cfg["label"], cfg["cr"], cfg["phone"], cfg["address"], secrets.token_urlsafe(12)),
        )
    if cur.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 0:
        cur.executemany(
            "INSERT INTO users (username, password_hash, role, active, must_change_pw) VALUES (?, ?, ?, 1, 0)",
            [("admin", hash_pw("Admin@12345"), "مدير النظام"), ("accountant", hash_pw("Accountant@12345"), "محاسب")],
        )
    existing_codes = {r["code"] for r in cur.execute("SELECT code FROM accounts").fetchall()}
    for code, name, acc_type, bal_type, opening_bal in COA_SEED:
        if code not in existing_codes:
            cur.execute("INSERT INTO accounts (code, name, acc_type, bal_type, opening_bal) VALUES (?,?,?,?,?)", (code, name, acc_type, bal_type, opening_bal))

    if has_partners:
        ensure_default_providers(conn)
        seed_default_partners(conn, debit_acc_code="1102", username="system")
        sync_all_partners_capital(conn, debit_acc_code="1102", username="system", force_update=False)
    else:
        ensure_default_services(conn)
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
            conn.execute("UPDATE journal_entries SET jv_no=?, j_date=?, debit_code=?, credit_code=?, amount=?, description=?, status='Posted' WHERE id=?", (jv_no, v["v_date"], dr, cr, float(v["amount"]), desc, int(existing["id"])))
        else:
            conn.execute("INSERT INTO journal_entries (jv_no, j_date, debit_code, credit_code, amount, description, source_type, source_voucher_id, status, created_by) VALUES (?,?,?,?,?,?,'voucher',?,'Posted',?)", (jv_no, v["v_date"], dr, cr, float(v["amount"]), desc, int(voucher_id), username))
    else:
        conn.execute("DELETE FROM journal_entries WHERE source_voucher_id = ?", (int(voucher_id),))


def sync_invoice_journal(conn: sqlite3.Connection, invoice_id: int, username: str) -> None:
    inv = conn.execute("SELECT * FROM sales_invoices WHERE id = ?", (int(invoice_id),)).fetchone()
    if not inv:
        return
    conn.execute("DELETE FROM journal_entries WHERE source_invoice_id = ?", (int(invoice_id),))
    if inv["status"] != "Posted":
        return
    pay_type = str(inv["payment_type"] or "cash")
    dr_code = {"cash": "1101", "transfer": "1102", "pos": "1103", "credit": "1201"}.get(pay_type, "1101")
    net_amt = float(inv["net_amount"] or 0.0)
    ded_amt = float(inv["follow_up_deduction"] or 0.0)
    svc = str(inv["service_name"] or "")
    ag_name = str(inv["agent_name"] or "")
    ag_phone = str(inv["agent_phone"] or "")
    pay_ar = PAYMENT_TYPE_AR.get(pay_type, pay_type)

    if net_amt > 0:
        desc_main = f"فاتورة مبيعات {inv['invoice_no']} ({pay_ar}) — {inv['customer_name']} — خدمة: {svc}" + (f" | معقب: {ag_name}" if ag_name else "")
        conn.execute(
            "INSERT INTO journal_entries (jv_no, j_date, debit_code, credit_code, amount, description, service_name, agent_name, agent_phone, source_type, source_invoice_id, status, created_by) VALUES (?,?,?,?,?,?,?,?,?,'sales_invoice',?,'Posted',?)",
            (f"قيد-{inv['invoice_no']}", inv["inv_date"], dr_code, "4101", net_amt, desc_main, svc, ag_name, ag_phone, int(invoice_id), username),
        )
    if ded_amt > 0:
        desc_ded = f"خصم مبلغ التعقيب — فاتورة {inv['invoice_no']} — خدمة: {svc} | معقب: {ag_name or '—'}"
        conn.execute(
            "INSERT INTO journal_entries (jv_no, j_date, debit_code, credit_code, amount, description, service_name, agent_name, agent_phone, source_type, source_invoice_id, status, created_by) VALUES (?,?,?,?,?,?,?,?,?,'follow_up_deduction',?,'Posted',?)",
            (f"قيد-تعقيب-{inv['invoice_no']}", inv["inv_date"], "5103", "2102", ded_amt, desc_ded, svc, ag_name, ag_phone, int(invoice_id), username),
        )


def zero_operational_data(conn: sqlite3.Connection) -> None:
    conn.executescript(
        """
        DELETE FROM journal_entries; DELETE FROM vouchers; DELETE FROM sales_invoices;
        DELETE FROM customers; DELETE FROM customer_profits; DELETE FROM assessments; DELETE FROM partners;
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


def build_services_report(conn: sqlite3.Connection) -> pd.DataFrame:
    df_inv = pd.read_sql_query("SELECT * FROM sales_invoices WHERE status='Posted' ORDER BY id DESC", conn)
    if df_inv.empty:
        return pd.DataFrame()
    grouped = (
        df_inv.groupby(["service_name", "agent_name", "agent_phone"], dropna=False, as_index=False)
        .agg(عدد_الفواتير=("id", "count"), إجمالي_الخدمة=("gross_amount", "sum"), خصم_التعقيب=("follow_up_deduction", "sum"), الصافي=("net_amount", "sum"))
        .rename(columns={"service_name": "اسم الخدمة", "agent_name": "اسم المعقب", "agent_phone": "جوال المعقب", "عدد_الفواتير": "عدد الفواتير", "إجمالي_الخدمة": "إجمالي الخدمة", "خصم_التعقيب": "خصم التعقيب", "الصافي": "صافي الإيراد"})
    )
    for col in ("إجمالي الخدمة", "خصم التعقيب", "صافي الإيراد"):
        grouped[col] = grouped[col].round(2)
    return grouped


def build_trial_balance(conn: sqlite3.Connection, bals: dict[str, float]) -> pd.DataFrame:
    accs = conn.execute("SELECT code, name, acc_type, bal_type, opening_bal FROM accounts ORDER BY code").fetchall()
    rows = []
    for a in accs:
        code = a["code"]
        dr_mv = conn.execute("SELECT COALESCE(SUM(amount), 0) FROM journal_entries WHERE status='Posted' AND debit_code=?", (code,)).fetchone()[0]
        cr_mv = conn.execute("SELECT COALESCE(SUM(amount), 0) FROM journal_entries WHERE status='Posted' AND credit_code=?", (code,)).fetchone()[0]
        close_bal = float(bals.get(code, 0.0))
        close_dr = max(0.0, close_bal) if a["bal_type"] == "مدين" else max(0.0, -close_bal)
        close_cr = max(0.0, close_bal) if a["bal_type"] == "دائن" else max(0.0, -close_bal)
        rows.append({"رقم الحساب": code, "اسم الحساب": a["name"], "التصنيف": a["acc_type"], "الرصيد الافتتاحي": round(float(a["opening_bal"]), 2), "حركة مدين": round(float(dr_mv), 2), "حركة دائن": round(float(cr_mv), 2), "رصيد ختامي مدين": round(close_dr, 2), "رصيد ختامي دائن": round(close_cr, 2)})
    return pd.DataFrame(rows)


def build_ledger(conn: sqlite3.Connection, code: str, bal_type: str, opening_bal: float) -> pd.DataFrame:
    jvs = conn.execute(
        "SELECT j_date, jv_no, description, service_name, agent_name, agent_phone, debit_code, credit_code, amount FROM journal_entries WHERE status='Posted' AND (debit_code=? OR credit_code=?) ORDER BY j_date ASC, id ASC",
        (code, code),
    ).fetchall()
    running = float(opening_bal)
    rows = [{"التاريخ": "—", "رقم القيد": "افتتاحي", "البيان": "رصيد افتتاحي", "الخدمة": "—", "المعقب": "—", "جوال المعقب": "—", "مدين": 0.0, "دائن": 0.0, "الرصيد التراكمي": round(running, 2)}]
    for j in jvs:
        dr = float(j["amount"]) if j["debit_code"] == code else 0.0
        cr = float(j["amount"]) if j["credit_code"] == code else 0.0
        running += (dr - cr) if bal_type == "مدين" else (cr - dr)
        rows.append({"التاريخ": j["j_date"], "رقم القيد": j["jv_no"], "البيان": j["description"], "الخدمة": j["service_name"] or "—", "المعقب": j["agent_name"] or "—", "جوال المعقب": j["agent_phone"] or "—", "مدين": round(dr, 2), "دائن": round(cr, 2), "الرصيد التراكمي": round(running, 2)})
    return pd.DataFrame(rows)


def _allocate_partner_shares(amount: float, partner_rows: list[sqlite3.Row]) -> list[float]:
    if not partner_rows or amount == 0.0:
        return [0.0 for _ in partner_rows]
    total_pct = sum(float(pt["share_pct"] or 0.0) for pt in partner_rows)
    if total_pct <= 0:
        return [0.0 for _ in partner_rows]
    shares = [round(amount * (float(pt["share_pct"] or 0.0) / total_pct), 2) for pt in partner_rows]
    if abs(total_pct - 100.0) <= 0.05 and shares:
        shares[-1] = round(shares[-1] + round(amount - sum(shares), 2), 2)
    return shares


def build_customer_profit_reports(conn: sqlite3.Connection, fallback_profit_pct: float = 100.0) -> tuple[pd.DataFrame, pd.DataFrame]:
    df_c = pd.read_sql_query("SELECT * FROM customers ORDER BY id ASC", conn)
    pt_rows = conn.execute("SELECT * FROM partners ORDER BY id ASC").fetchall()
    df_cp = pd.read_sql_query("SELECT * FROM customer_profits ORDER BY id ASC", conn)
    profit_by_code = {}
    for _, cp in df_cp.iterrows():
        cc = str(cp["customer_code"] or "").strip()
        e = profit_by_code.setdefault(cc, {"collected": 0.0, "profit": 0.0})
        e["collected"] += float(cp["collected_amount"] or 0.0)
        e["profit"] += float(cp["profit_amount"] or 0.0)
    pt_tot = {int(pt["id"]): {"الشريك": pt["name"], "النسبة %": float(pt["share_pct"] or 0.0), "رأس المال": round(float(pt["capital"] or 0.0), 2), "المسحوبات": round(float(pt["withdrawn"] or 0.0), 2), "إجمالي الحصص": 0.0, "صافي مستحق الأرباح": 0.0} for pt in pt_rows}
    cust_rows = []
    for _, c in df_c.iterrows():
        cc = str(c["code"] or "").strip()
        rec = profit_by_code.get(cc, {"collected": 0.0, "profit": 0.0})
        eff_paid = max(float(c["paid_amount"] or 0.0), float(rec["collected"]))
        eff_prof = float(rec["profit"]) if float(rec["profit"]) > 0 else round(eff_paid * (fallback_profit_pct / 100.0), 2)
        row_d = {"الرمز": cc, "العميل": c["name"], "المدفوع": round(eff_paid, 2), "الربح من المدفوع": round(eff_prof, 2)}
        for pt, sh in zip(pt_rows, _allocate_partner_shares(eff_prof, pt_rows)):
            row_d[f"حصة {pt['name']}"] = sh
            pt_tot[int(pt["id"])]["إجمالي الحصص"] = round(float(pt_tot[int(pt["id"])]["إجمالي الحصص"]) + sh, 2)
        cust_rows.append(row_d)
    for pid, s in pt_tot.items():
        s["صافي مستحق الأرباح"] = round(float(s["إجمالي الحصص"]) - float(s["المسحوبات"]), 2)
    return pd.DataFrame(cust_rows), pd.DataFrame(list(pt_tot.values())) if pt_tot else pd.DataFrame()


def calc_eligibility(customer_name: str, sector: str, simah: str, salary: float, obligations: float, req_amt: float, months: int, p: sqlite3.Row) -> dict:
    dbr_cap = float(p["gov_dbr"]) if sector in ("حكومي", "متقاعد") else float(p["priv_dbr"])
    avail_inst = max(0.0, float(salary) * dbr_cap - float(obligations))
    eff_m = max(1, min(int(months), int(p["max_months"])))
    r = (float(p["apr"]) / 100.0) / 12.0
    factor = ((1.0 - (1.0 + r) ** (-eff_m)) / r) if r > 0 else float(eff_m)
    max_elig = avail_inst * factor
    ok = (float(salary) >= float(p["min_salary"])) and (simah != "متعثر") and (avail_inst > 0) and (float(req_amt) <= float(p["max_amount"]))
    est_amt = min(float(req_amt) if req_amt > 0 else max_elig, max_elig, float(p["max_amount"])) if ok else 0.0
    m_inst = (est_amt / factor) if (factor > 0 and est_amt > 0) else 0.0
    return {"provider_name": p["name"], "product": p["product"], "estimated_amount": round(est_amt, 2), "monthly_installment": round(m_inst, 2)}


def apply_style() -> None:
    st.markdown(
        f"""
        <style>
            @import url('https://fonts.googleapis.com/css2?family=Cairo:wght@600;700;800;900&family=IBM+Plex+Sans+Arabic:wght@500;600;700&display=swap');
            html, body, [class*="css"] {{ font-family: 'Cairo', 'IBM Plex Sans Arabic', 'Tahoma', sans-serif; font-weight: 700; direction: rtl; text-align: right; font-variant-numeric: tabular-nums; }}
            .c-ico {{ display: inline-flex; align-items: center; justify-content: center; flex-shrink: 0; }}
            .c-ico svg {{ width: 100%; height: 100%; }}
            .stApp {{ background: linear-gradient(180deg, #F5F3FF 0%, #EDE9FE 55%, #E6E0FA 100%); color: #0B1F33; }}
            .block-container {{ padding-top: 1.05rem !important; padding-bottom: 2.0rem !important; max-width: 1440px !important; }}
            .kingdom-banner {{ width: 100%; height: 128px; border-radius: 14px; border: 1.5px solid #A78BFA; box-shadow: 0 8px 22px rgba(76, 29, 149, 0.16); background: url("{KINGDOM_TOWER_BANNER_URI}") center bottom / cover no-repeat; margin-bottom: 12px; }}
            header[data-testid="stHeader"] {{ background: linear-gradient(90deg, #4C1D95 0%, #6D28D9 55%, #5B21B6 100%) !important; height: 2.35rem !important; border-bottom: 2px solid #C4B5FD !important; }}
            [data-testid="stSidebar"] {{ background: linear-gradient(180deg, #3B0764 0%, #4C1D95 52%, #5B21B6 100%); border-left: 2px solid #A78BFA; }}
            [data-testid="stSidebar"] * {{ color: #F5F3FF !important; font-weight: 800 !important; }}
            [data-testid="stSidebar"] .stButton > button {{ background: #FFFFFF !important; color: #2E1065 !important; border: 1px solid #DDD6FE !important; border-radius: 8px !important; font-weight: 900 !important; }}
            [data-testid="stSidebar"] .stButton > button:hover {{ background: #F5F3FF !important; border-color: #C4B5FD !important; }}
            .sb-brand {{ display: flex; align-items: center; gap: 8px; padding: 6px 2px 10px; border-bottom: 1.5px solid rgba(221, 214, 254, 0.35); margin-bottom: 10px; color: #FFFFFF; font-weight: 900; font-size: 14.5px; }}
            .hdr {{ background: linear-gradient(90deg, #FFFFFF 0%, #F5F3FF 100%); color: #0B1F33; padding: 13px 18px; border-radius: 12px; border: 1px solid #C4B5FD; border-right: 6px solid #6D28D9; box-shadow: 0 4px 14px rgba(76, 29, 149, 0.09); margin-bottom: 12px; display: flex; justify-content: space-between; align-items: center; gap: 12px; }}
            .hdr-title {{ display: flex; align-items: center; gap: 10px; margin: 0; font-size: 21px; font-weight: 900; color: #2E1065; }}
            .kpi-row {{ display: grid; grid-template-columns: repeat(4, minmax(170px, 1fr)); gap: 12px; margin: 8px 0 14px; }}
            .kpi-card {{ border-radius: 12px; padding: 16px 18px; color: #FFFFFF; box-shadow: 0 6px 16px rgba(46, 16, 101, 0.18); display: flex; justify-content: space-between; align-items: center; }}
            .kpi-teal {{ background: linear-gradient(135deg, #0D9488 0%, #0F766E 100%); }}
            .kpi-blue {{ background: linear-gradient(135deg, #0284C7 0%, #0369A1 100%); }}
            .kpi-navy {{ background: linear-gradient(135deg, #1E3A8A 0%, #172554 100%); }}
            .kpi-indigo {{ background: linear-gradient(135deg, #6D28D9 0%, #4C1D95 100%); }}
            .kpi-val {{ font-size: 22px; font-weight: 900; margin-top: 3px; }}
            .svc-card {{ background: #FFFFFF; border: 1.5px solid #C4B5FD; border-top: 4px solid #6D28D9; border-radius: 12px; padding: 12px 14px; box-shadow: 0 4px 12px rgba(76, 29, 149, 0.08); margin-bottom: 8px; }}
            .svc-title {{ font-size: 15px; font-weight: 900; color: #2E1065; margin-bottom: 4px; }}
            .svc-price {{ font-size: 14px; font-weight: 900; color: #0F766E; }}
            .svc-cat {{ font-size: 12px; color: #475569; }}
            .report-sheet {{ background: #FFFFFF; border: 1px solid #DDD6FE; border-radius: 12px; padding: 18px 20px; margin: 10px 0 14px; overflow-x: auto; }}
            .report-table {{ width: 100%; border-collapse: collapse; font-size: 13.5px; }}
            .report-table thead th {{ background: #F5F3FF; color: #2E1065; font-weight: 900; padding: 11px 12px; border-bottom: 2px solid #A78BFA; text-align: right; }}
            .report-table tbody td {{ padding: 10px 12px; border-bottom: 1px solid #EDE9FE; color: #1E293B; font-weight: 700; text-align: right; }}
            .report-table tbody tr.total-row td {{ background: #EDE9FE; color: #2E1065; font-weight: 900; border-top: 2px solid #7C3AED; }}
        </style>
        """,
        unsafe_allow_html=True,
    )


def render_classic_report_table(df: pd.DataFrame, empty_msg: str = "لا توجد بيانات", show_total_nums: bool = False) -> None:
    if df.empty:
        st.info(empty_msg)
        return
    ths = "".join(f"<th>{html.escape(str(c))}</th>" for c in df.columns)
    trs = []
    for _, r in df.iterrows():
        tds = "".join(f"<td>{html.escape(f'{v:,.2f}' if isinstance(v, float) else str(v))}</td>" for v in r)
        trs.append(f"<tr>{tds}</tr>")
    total_row_html = ""
    if show_total_nums:
        tot_tds = []
        for idx, c in enumerate(df.columns):
            if idx == 0:
                tot_tds.append("<td>الإجمالي</td>")
            elif pd.api.types.is_numeric_dtype(df[c]) and "نسبة" not in str(c) and "%" not in str(c) and "عدد" not in str(c):
                tot_tds.append(f"<td>{float(df[c].sum()):,.2f}</td>")
            else:
                tot_tds.append("<td>—</td>")
        total_row_html = f"<tr class='total-row'>{''.join(tot_tds)}</tr>"
    st.markdown(f"<div class='report-sheet'><table class='report-table'><thead><tr>{ths}</tr></thead><tbody>{''.join(trs)}{total_row_html}</tbody></table></div>", unsafe_allow_html=True)


def df_to_html_table(df: pd.DataFrame) -> str:
    if df.empty:
        return "<p>لا توجد بيانات</p>"
    ths = "".join(f"<th>{html.escape(str(c))}</th>" for c in df.columns)
    trs = "".join("<tr>" + "".join(f"<td>{html.escape(f'{v:,.2f}' if isinstance(v, float) else str(v))}</td>" for v in r) + "</tr>" for _, r in df.iterrows())
    return f"<table border='1' cellspacing='0' cellpadding='6' style='width:100%;border-collapse:collapse;'><thead><tr>{ths}</tr></thead><tbody>{trs}</tbody></table>"


def render_printable_sheet(title: str, org_row: sqlite3.Row, body_html: str) -> str:
    printed_at = datetime.now().strftime("%Y-%m-%d %H:%M")
    return f"""
    <!DOCTYPE html><html lang="ar" dir="rtl"><head><meta charset="utf-8"/>
    <style>
        body {{ font-family: 'Cairo', sans-serif; direction: rtl; padding: 14px; color: #0B1F33; }}
        .top {{ display:flex; justify-content:space-between; border-bottom:3px solid #6D28D9; padding-bottom:8px; margin-bottom:14px; }}
        table {{ width:100%; border-collapse:collapse; font-size:12px; }}
        th, td {{ border:1px solid #CBD5E1; padding:6px; text-align:right; }}
        th {{ background:#F5F3FF; color:#2E1065; }}
        .sigs {{ display:flex; justify-content:space-between; gap:30px; margin-top:26px; text-align:center; }}
        .sig {{ flex:1; border-top:1.5px dashed #475569; padding-top:8px; font-weight:800; }}
        @page {{ size: A4 landscape; margin: 10mm; }}
    </style></head><body>
        <div class="top">
            <div><strong>{html.escape(org_row['name'])}</strong><br/><small>سجل: {html.escape(org_row['cr_number'])} | {html.escape(printed_at)}</small></div>
            <div><strong>{html.escape(title)}</strong></div>
        </div>
        {body_html}
        <div class="sigs"><div class="sig">توقيع المحاسب</div><div class="sig">توقيع المدير</div></div>
    </body></html>
    """


def render_print_toolbar(title: str, org_row: sqlite3.Row, body_html: str, prefix: str) -> None:
    sheet_html = render_printable_sheet(title, org_row, body_html)
    b64_html = base64.b64encode(sheet_html.encode("utf-8")).decode("ascii")
    col1, col2 = st.columns([1.4, 1.4])
    with col1:
        components.html(
            f"""<div dir="rtl"><button onclick="var w=window.open('','_blank');if(w){{w.document.open();w.document.write(decodeURIComponent(escape(atob('{b64_html}'))));w.document.close();w.focus();setTimeout(function(){{w.print();}},300);}}"
            style="width:100%;background:linear-gradient(135deg,#6D28D9 0%,#4C1D95 100%);color:#FFF;border:none;border-radius:8px;padding:9px 14px;font-weight:900;cursor:pointer;font-family:'Cairo',sans-serif;">
            🖨️ طباعة التقرير (توقيع المحاسب والمدير)</button></div>""",
            height=48,
        )
    with col2:
        st.download_button("⬇️ تحميل للطباعة (HTML)", sheet_html.encode("utf-8"), f"{prefix}.html", "text/html", use_container_width=True, key=f"dl_{prefix}_{title}")


apply_style()
st.session_state.setdefault("office_key", "debt")
st.session_state.setdefault("user", None)
st.session_state.setdefault("nav_key", "dashboard")
st.session_state.setdefault("selected_svc_name", "أُجور / أذر")
st.session_state.setdefault("selected_svc_price", 350.0)

office_key = st.session_state.office_key
office_cfg = OFFICES.get(office_key, OFFICES["debt"])
has_partners = office_cfg["has_partners"] == "1"

db_path = resolve_office_db_path(office_key)
conn = get_conn(db_path)
init_db(conn, office_key)
org = conn.execute("SELECT * FROM org_settings WHERE id = 1").fetchone()

if st.session_state.user is None:
    st.markdown('<div class="kingdom-banner"></div>', unsafe_allow_html=True)
    st.markdown(f'<div class="hdr"><h3 class="hdr-title">{icon_svg("providers", 22)}<span>منظومة إدارة المكاتب المحاسبية</span></h3><small>فصل قاعدة بيانات مستقل لكل مكتب</small></div>', unsafe_allow_html=True)
    picked_office = st.radio(
        "اختر المكتب للدخول", ["debt", "services"],
        index=0 if office_key == "debt" else 1,
        format_func=lambda k: OFFICES[k]["label"], horizontal=True,
    )
    if picked_office != office_key:
        st.session_state.office_key = picked_office
        st.session_state.nav_key = "dashboard"
        st.rerun()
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

if has_partners:
    NAV = [
        ("dashboard", "لوحة التحكم"), ("customers", "العملاء"), ("eligibility", "كشف أهلية التمويل"),
        ("providers", "البنوك وشركات التمويل"), ("vouchers", "السندات ومراجعتها"), ("treasury", "الصندوق والبنك والشبكة"),
        ("journals", "القيود اليومية"), ("accounts", "شجرة الحسابات"), ("reports", "التقارير المالية"),
        ("partners", "الشركاء وتقرير الأرباح"), ("settings", "الإعدادات ورابط الإدارة"),
    ]
else:
    NAV = [
        ("dashboard", "لوحة التحكم"), ("invoices", "فاتورة مبيعات"), ("customers", "العملاء"),
        ("vouchers", "السندات ومراجعتها"), ("treasury", "الصندوق والبنك والشبكة"), ("journals", "القيود اليومية"),
        ("accounts", "شجرة الحسابات"), ("reports", "التقارير المالية وتقرير الخدمات"), ("settings", "الإعدادات ورابط الإدارة"),
    ]

if st.session_state.nav_key not in {k for k, _ in NAV}:
    st.session_state.nav_key = "dashboard"

with st.sidebar:
    st.markdown(f'<div class="sb-brand">{icon_svg("providers", 19)}<span>{html.escape(org["name"])}</span></div>', unsafe_allow_html=True)
    for k, lbl in NAV:
        prefix = "▸ " if st.session_state.nav_key == k else ""
        if st.button(f"{prefix}{lbl}", key=f"nav_{k}", use_container_width=True):
            st.session_state.nav_key = k
            st.rerun()
    st.markdown("<div style='height:10px;'></div>", unsafe_allow_html=True)
    if st.button("تبديل المكتب / تسجيل الخروج", use_container_width=True):
        st.session_state.user = None
        st.rerun()

nav = st.session_state.nav_key
bals = compute_balances(conn)
st.markdown(f'<div class="hdr"><h3 class="hdr-title">{icon_svg(nav, 21)}<span>{html.escape(dict(NAV)[nav])}</span></h3><small>{html.escape(org["name"])}</small></div>', unsafe_allow_html=True)

if nav == "dashboard":
    st.markdown('<div class="kingdom-banner"></div>', unsafe_allow_html=True)
    rev = sum(b for k, b in bals.items() if k.startswith("4"))
    exp = sum(b for k, b in bals.items() if k.startswith("5"))
    st.markdown(
        f"""
        <div class="kpi-row">
            <div class="kpi-card kpi-teal"><div><div>الصندوق (1101)</div><div class="kpi-val">{bals.get('1101', 0):,.2f} {CURRENCY}</div></div></div>
            <div class="kpi-card kpi-blue"><div><div>البنك (1102)</div><div class="kpi-val">{bals.get('1102', 0):,.2f} {CURRENCY}</div></div></div>
            <div class="kpi-card kpi-navy"><div><div>الشبكة (1103)</div><div class="kpi-val">{bals.get('1103', 0):,.2f} {CURRENCY}</div></div></div>
            <div class="kpi-card kpi-indigo"><div><div>صافي الربح</div><div class="kpi-val">{rev - exp:,.2f} {CURRENCY}</div></div></div>
        </div>
        """,
        unsafe_allow_html=True,
    )
    if has_partners:
        _, df_pt_sum = build_customer_profit_reports(conn)
        render_classic_report_table(df_pt_sum, "لا يوجد شركاء", show_total_nums=True)
    else:
        render_classic_report_table(build_services_report(conn), "لا توجد فواتير خدمات مرحلة بعد", show_total_nums=True)

elif nav == "invoices" and not has_partners:
    st.subheader("بطاقات الخدمات / الأصناف (انقر لاختيار الخدمة في الفاتورة)")
    svc_rows = conn.execute("SELECT * FROM service_items WHERE active=1 ORDER BY id ASC").fetchall()
    if svc_rows:
        cols = st.columns(min(4, len(svc_rows)))
        for idx, sr in enumerate(svc_rows):
            with cols[idx % len(cols)]:
                st.markdown(
                    f"""<div class="svc-card">
                        <div class="svc-title">{html.escape(sr['name'])}</div>
                        <div class="svc-cat">{html.escape(sr['category'])}</div>
                        <div class="svc-price">{float(sr['default_price']):,.2f} {CURRENCY}</div>
                    </div>""",
                    unsafe_allow_html=True,
                )
                if st.button(f"اختيار: {sr['name']}", key=f"pick_svc_{sr['id']}", use_container_width=True):
                    st.session_state.selected_svc_name = str(sr["name"])
                    st.session_state.selected_svc_price = float(sr["default_price"])
                    st.rerun()

    with st.expander("إدارة الخدمات / الأصناف (إضافة — تعديل — حذف — طباعة)", expanded=False):
        st_add, st_edit, st_del = st.tabs(["إضافة خدمة", "تعديل خدمة", "حذف خدمة"])
        df_svc_items = pd.read_sql_query("SELECT * FROM service_items ORDER BY id ASC", conn)
        with st_add:
            with st.form("svc_add_f", clear_on_submit=True):
                a1, a2, a3, a4 = st.columns(4)
                sname = a1.text_input("اسم الخدمة")
                scat = a2.selectbox("التصنيف", ["أُجور / أذر", "جوازات", "قوى / عمالة", "تجارة", "بلديات", "عام"])
                sprice = a3.number_input("السعر الافتراضي", min_value=0.0, value=0.0, step=50.0)
                snotes = a4.text_input("ملاحظات")
                if st.form_submit_button("إضافة الخدمة") and sname.strip():
                    try:
                        conn.execute("INSERT INTO service_items (name, category, default_price, notes, active) VALUES (?,?,?,?,1)", (sname.strip(), scat, float(sprice), snotes.strip()))
                        conn.commit()
                        st.rerun()
                    except sqlite3.IntegrityError:
                        conn.rollback()
                        st.error("اسم الخدمة موجود مسبقاً.")
        with st_edit:
            if not df_svc_items.empty:
                sid_e = st.selectbox("اختر خدمة للتعديل", df_svc_items["id"].tolist(), format_func=lambda i: df_svc_items.loc[df_svc_items["id"] == i, "name"].iloc[0], key="svc_edit_sel")
                srow = df_svc_items[df_svc_items["id"] == sid_e].iloc[0]
                with st.form("svc_edit_f"):
                    e1, e2, e3 = st.columns(3)
                    ename = e1.text_input("اسم الخدمة", value=str(srow["name"]))
                    ecat = e2.text_input("التصنيف", value=str(srow["category"]))
                    eprice = e3.number_input("السعر الافتراضي", min_value=0.0, value=float(srow["default_price"]), step=50.0)
                    if st.form_submit_button("تحديث الخدمة") and ename.strip():
                        conn.execute("UPDATE service_items SET name=?, category=?, default_price=? WHERE id=?", (ename.strip(), ecat.strip(), float(eprice), int(sid_e)))
                        conn.commit()
                        st.rerun()
        with st_del:
            if not df_svc_items.empty:
                sid_d = st.selectbox("اختر خدمة للحذف", df_svc_items["id"].tolist(), format_func=lambda i: df_svc_items.loc[df_svc_items["id"] == i, "name"].iloc[0], key="svc_del_sel")
                if st.button("حذف الخدمة", type="primary", key="svc_del_btn"):
                    conn.execute("DELETE FROM service_items WHERE id=?", (int(sid_d),))
                    conn.commit()
                    st.rerun()
        render_print_toolbar("قائمة خدمات المكتب", org, df_to_html_table(df_svc_items[["id", "name", "category", "default_price"]]), "خدمات_المكتب")

    with st.form("sales_inv_form", clear_on_submit=True):
        c1, c2, c3, c4 = st.columns(4)
        next_no = conn.execute("SELECT COALESCE(MAX(id), 0) + 1 FROM sales_invoices").fetchone()[0]
        inv_no = c1.text_input("رقم الفاتورة", value=f"INV-{next_no:04d}")
        inv_date = c2.date_input("التاريخ", value=date.today())
        customer_name = c3.text_input("اسم العميل")
        pay_type = c4.selectbox("نوع الدفع", ["cash", "transfer", "pos", "credit"], format_func=lambda k: PAYMENT_TYPE_AR[k])

        c5, c6, c7 = st.columns(3)
        service_name = c5.text_input("اسم الخدمة", value=st.session_state.selected_svc_name)
        agent_name = c6.text_input("اسم المعقب")
        agent_phone = c7.text_input("جوال المعقب")

        c8, c9 = st.columns(2)
        gross_amt = c8.number_input("إجمالي قيمة الخدمة", min_value=0.0, value=float(st.session_state.selected_svc_price), step=50.0)
        ded_amt = c9.number_input("خصم مبلغ التعقيب (اختياري)", min_value=0.0, value=0.0, step=50.0)
        notes = st.text_input("ملاحظات")

        if st.form_submit_button("حفظ الفاتورة وترحيلها لليومية", use_container_width=True):
            if not customer_name.strip() or not service_name.strip() or gross_amt <= 0:
                st.error("أدخل اسم العميل واسم الخدمة ومبلغاً أكبر من صفر.")
            elif ded_amt > gross_amt:
                st.error("خصم مبلغ التعقيب لا يمكن أن يتجاوز إجمالي قيمة الخدمة.")
            else:
                net_amt = round(float(gross_amt) - float(ded_amt), 2)
                try:
                    cur = conn.execute(
                        "INSERT INTO sales_invoices (invoice_no, inv_date, customer_name, service_name, agent_name, agent_phone, payment_type, gross_amount, follow_up_deduction, net_amount, notes, status, created_by) VALUES (?,?,?,?,?,?,?,?,?,?,?,'Posted',?)",
                        (inv_no.strip(), inv_date.isoformat(), customer_name.strip(), service_name.strip(), agent_name.strip(), agent_phone.strip(), pay_type, float(gross_amt), float(ded_amt), net_amt, notes.strip(), user["username"]),
                    )
                    sync_invoice_journal(conn, int(cur.lastrowid), user["username"])
                    conn.commit()
                    st.success(f"تم حفظ الفاتورة {inv_no} وترحيل القيود إلى اليومية.")
                    st.rerun()
                except sqlite3.IntegrityError as e:
                    conn.rollback()
                    st.error(f"تعذر حفظ الفاتورة: {e}")

    df_inv = pd.read_sql_query("SELECT * FROM sales_invoices ORDER BY id DESC", conn)
    if not df_inv.empty:
        df_inv_view = df_inv.copy()
        df_inv_view["payment_type"] = df_inv_view["payment_type"].map(lambda k: PAYMENT_TYPE_AR.get(k, k))
        df_inv_view = df_inv_view.rename(columns={"id": "م", "invoice_no": "رقم الفاتورة", "inv_date": "التاريخ", "customer_name": "العميل", "service_name": "اسم الخدمة", "agent_name": "اسم المعقب", "agent_phone": "جوال المعقب", "payment_type": "الدفع", "gross_amount": "الإجمالي", "follow_up_deduction": "خصم التعقيب", "net_amount": "الصافي", "status": "الحالة"})[["م", "رقم الفاتورة", "التاريخ", "العميل", "اسم الخدمة", "اسم المعقب", "جوال المعقب", "الدفع", "الإجمالي", "خصم التعقيب", "الصافي", "الحالة"]]
        render_classic_report_table(df_inv_view, "لا توجد فواتير", show_total_nums=True)
        render_print_toolbar("فواتير المبيعات", org, df_to_html_table(df_inv_view), "فواتير_المبيعات")
        inv_id_act = st.selectbox("اختر فاتورة لتعديلها أو حذفها", df_inv["id"].tolist(), format_func=lambda i: f"{df_inv.loc[df_inv['id']==i,'invoice_no'].iloc[0]} — {df_inv.loc[df_inv['id']==i,'customer_name'].iloc[0]}", key="inv_act_sel")
        inv_row = df_inv[df_inv["id"] == inv_id_act].iloc[0]
        with st.form("inv_edit_f"):
            e1, e2, e3, e4 = st.columns(4)
            ecust = e1.text_input("العميل", value=str(inv_row["customer_name"]))
            esvc = e2.text_input("الخدمة", value=str(inv_row["service_name"]))
            eag = e3.text_input("المعقب", value=str(inv_row["agent_name"] or ""))
            epay_keys = ["cash", "transfer", "pos", "credit"]
            epay = e4.selectbox("الدفع", epay_keys, index=epay_keys.index(str(inv_row["payment_type"])) if str(inv_row["payment_type"]) in epay_keys else 0, format_func=lambda k: PAYMENT_TYPE_AR[k])
            e5, e6 = st.columns(2)
            egross = e5.number_input("الإجمالي", min_value=0.0, value=float(inv_row["gross_amount"]), step=50.0)
            eded = e6.number_input("خصم التعقيب", min_value=0.0, value=float(inv_row["follow_up_deduction"]), step=50.0)
            if st.form_submit_button("تحديث الفاتورة وإعادة ترحيل اليومية"):
                enet = round(max(0.0, float(egross) - float(eded)), 2)
                conn.execute("UPDATE sales_invoices SET customer_name=?, service_name=?, agent_name=?, payment_type=?, gross_amount=?, follow_up_deduction=?, net_amount=? WHERE id=?", (ecust.strip(), esvc.strip(), eag.strip(), epay, float(egross), float(eded), enet, int(inv_id_act)))
                sync_invoice_journal(conn, int(inv_id_act), user["username"])
                conn.commit()
                st.rerun()
        if st.button("حذف الفاتورة وقيودها", type="primary", key="inv_del_btn"):
            conn.execute("DELETE FROM journal_entries WHERE source_invoice_id=?", (int(inv_id_act),))
            conn.execute("DELETE FROM sales_invoices WHERE id=?", (int(inv_id_act),))
            conn.commit()
            st.rerun()

elif nav == "customers":
    df_c = pd.read_sql_query("SELECT code AS 'الرمز', name AS 'الاسم', phone AS 'الجوال', sector AS 'القطاع', total_debt AS 'الدين', paid_amount AS 'المدفوع' FROM customers ORDER BY id DESC", conn)
    render_classic_report_table(df_c, "لا يوجد عملاء مسجلون")
    with st.form("c_add_quick", clear_on_submit=True):
        c1, c2, c3, c4 = st.columns(4)
        code = c1.text_input("الرمز", value=f"CL-{conn.execute('SELECT COUNT(*) FROM customers').fetchone()[0]+1:03d}")
        name = c2.text_input("الاسم")
        phone = c3.text_input("الجوال")
        sector = c4.selectbox("القطاع", ["حكومي", "خاص", "متقاعد"])
        if st.form_submit_button("إضافة عميل") and name.strip():
            conn.execute("INSERT INTO customers (code, name, phone, sector, entry_date) VALUES (?,?,?,?,?)", (code.strip(), name.strip(), phone.strip(), sector, date.today().isoformat()))
            conn.commit()
            st.rerun()

elif nav == "eligibility" and has_partners:
    banks = conn.execute("SELECT * FROM providers WHERE kind='bank' AND active=1 ORDER BY name").fetchall()
    fins = conn.execute("SELECT * FROM providers WHERE kind='finance' AND active=1 ORDER BY name").fetchall()
    b_opts = {f"{r['name']} — {r['product']}": r for r in banks}
    f_opts = {f"{r['name']} — {r['product']}": r for r in fins}
    c1, c2 = st.columns(2)
    b_pick = c1.selectbox("البنوك", ["— عدم الاختيار —"] + list(b_opts.keys()))
    f_pick = c2.selectbox("شركات التمويل", ["— عدم الاختيار —"] + list(f_opts.keys()))
    with st.form("elig_f"):
        cname = st.text_input("اسم العميل", value="عميل")
        salary = st.number_input("الراتب", min_value=0.0, value=12000.0, step=500.0)
        obl = st.number_input("الالتزامات", min_value=0.0, value=0.0, step=200.0)
        req = st.number_input("المبلغ المطلوب (0 = تلقائي)", min_value=0.0, value=0.0, step=5000.0)
        months = st.slider("المدة (أشهر)", 12, 60, 48, 6)
        if st.form_submit_button("احتساب"):
            chosen = [b_opts[b_pick]] if b_pick != "— عدم الاختيار —" else []
            if f_pick != "— عدم الاختيار —":
                chosen.append(f_opts[f_pick])
            for p in chosen:
                r = calc_eligibility(cname, "خاص", "منتظم", salary, obl, req, months, p)
                st.write(f"**{r['provider_name']}** ({r['product']}) — المبلغ التقديري: `{r['estimated_amount']:,.2f}` | القسط: `{r['monthly_installment']:,.2f}`")

elif nav == "providers" and has_partners:
    df_p = pd.read_sql_query("SELECT kind AS 'النوع', name AS 'الاسم', product AS 'المنتج', apr AS 'النسبة %', max_months AS 'المدة', max_amount AS 'السقف' FROM providers ORDER BY kind, name", conn)
    render_classic_report_table(df_p, "لا توجد جهات")

elif nav == "vouchers":
    accs = conn.execute("SELECT code, name FROM accounts ORDER BY code").fetchall()
    acc_opts = {f"{a['code']} - {a['name']}": a["code"] for a in accs}
    with st.form("v_add_f", clear_on_submit=True):
        c1, c2, c3, c4 = st.columns(4)
        kind = c1.selectbox("النوع", ["receipt", "payment"], format_func=lambda k: KIND_AR[k])
        v_no = c2.text_input("رقم السند", value=f"V-{conn.execute('SELECT COALESCE(MAX(id),0)+1 FROM vouchers').fetchone()[0]:04d}")
        party = c3.text_input("الطرف")
        amt = c4.number_input("المبلغ", min_value=0.0, step=100.0)
        c5, c6 = st.columns(2)
        acc_c = acc_opts[c5.selectbox("الحساب", list(acc_opts.keys()))]
        off_c = acc_opts[c6.selectbox("الحساب المقابل", list(acc_opts.keys()), index=min(8, len(acc_opts) - 1))]
        if st.form_submit_button("حفظ وترحيل السند") and amt > 0 and party.strip():
            cur = conn.execute("INSERT INTO vouchers (voucher_no, kind, v_date, party, amount, method, acc_code, offset_code, status, created_by) VALUES (?,?,?,?,?,'نقداً',?,?,'Posted',?)", (v_no.strip(), kind, date.today().isoformat(), party.strip(), float(amt), acc_c, off_c, user["username"]))
            sync_voucher_journal(conn, int(cur.lastrowid), user["username"])
            conn.commit()
            st.rerun()
    df_v = pd.read_sql_query("SELECT voucher_no AS 'الرقم', kind AS 'النوع', v_date AS 'التاريخ', party AS 'الطرف', amount AS 'المبلغ', status AS 'الحالة' FROM vouchers ORDER BY id DESC", conn)
    render_classic_report_table(df_v, "لا توجد سندات")

elif nav == "treasury":
    for code, lbl in [("1101", "الصندوق الرئيسي"), ("1102", "البنك الرئيسي"), ("1103", "الشبكة / نقاط البيع")]:
        st.metric(f"{lbl} ({code})", f"{bals.get(code, 0):,.2f} {CURRENCY}")
        render_classic_report_table(build_ledger(conn, code, "مدين", 0.0), "لا توجد حركات", show_total_nums=True)

elif nav == "journals":
    df_j = pd.read_sql_query(
        "SELECT jv_no AS 'رقم القيد', j_date AS 'التاريخ', debit_code AS 'مدين', credit_code AS 'دائن', amount AS 'المبلغ', service_name AS 'الخدمة', agent_name AS 'المعقب', agent_phone AS 'جوال المعقب', description AS 'البيان' FROM journal_entries WHERE status='Posted' ORDER BY id DESC",
        conn,
    )
    render_classic_report_table(df_j, "لا توجد قيود", show_total_nums=True)
    render_print_toolbar("القيود اليومية", org, df_to_html_table(df_j), "القيود_اليومية")

elif nav == "accounts":
    df_a = pd.read_sql_query("SELECT code AS 'الرقم', name AS 'الاسم', acc_type AS 'النوع', bal_type AS 'الطبيعة' FROM accounts ORDER BY code", conn)
    df_a["الرصيد الحالي"] = df_a["الرقم"].map(lambda c: round(bals.get(c, 0.0), 2))
    render_classic_report_table(df_a, "لا توجد حسابات")

elif nav == "reports":
    df_tb = build_trial_balance(conn, bals)
    st.subheader("ميزان المراجعة")
    render_classic_report_table(df_tb, "لا توجد حسابات", show_total_nums=True)
    render_print_toolbar("ميزان المراجعة", org, df_to_html_table(df_tb), "ميزان_المراجعة")
    if not has_partners:
        st.subheader("تقرير الخدمات / الأصناف والمعقبين")
        df_svc = build_services_report(conn)
        render_classic_report_table(df_svc, "لا توجد خدمات مسجلة", show_total_nums=True)
        render_print_toolbar("تقرير الخدمات والمعقبين", org, df_to_html_table(df_svc), "تقرير_الخدمات")

elif nav == "partners" and has_partners:
    df_pt = pd.read_sql_query("SELECT name AS 'الشريك', phone AS 'الجوال', share_pct AS 'النسبة %', capital AS 'رأس المال', withdrawn AS 'المسحوبات' FROM partners ORDER BY id", conn)
    render_classic_report_table(df_pt, "لا يوجد شركاء")

elif nav == "settings":
    st.write(f"**المنشأة:** {org['name']} | **السجل:** {org['cr_number']} | **قاعدة البيانات:** `{db_path}`")
    if user["role"] == "مدير النظام":
        confirm_zero = st.checkbox("أؤكد تصفير البيانات التشغيلية للمكتب الحالي")
        if st.button("تصفير البيانات الآن", type="primary", disabled=not confirm_zero):
            zero_operational_data(conn)
            st.success("تم التصفير.")
            st.rerun()
