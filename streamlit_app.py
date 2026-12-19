import base64
import hashlib
import json
import urllib.parse
from datetime import date, datetime, timedelta

import pandas as pd
import streamlit as st
import streamlit.components.v1 as components

st.set_page_config(
    page_title="منصة سداد السحابية المتكاملة",
    page_icon="💼",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown(
    """
    <style>
        @import url('https://fonts.googleapis.com/css2?family=Cairo:wght@400;600;700;800&display=swap');
        html, body, .main, .stApp {
            direction: rtl;
            text-align: right;
            font-family: 'Cairo', Tahoma, Arial, sans-serif;
            background-color: #f8fafc;
            color: #0f172a;
        }
        .saas-header {
            background: linear-gradient(135deg, #0f172a 0%, #1e3a8a 58%, #0f766e 100%);
            color: #ffffff;
            padding: 24px 28px;
            border-radius: 18px;
            margin-bottom: 18px;
            box-shadow: 0 10px 25px rgba(15, 23, 42, 0.12);
        }
        .smak-bar {
            background: #ffffff;
            border: 1px solid #e2e8f0;
            border-right: 5px solid #0f766e;
            padding: 12px 18px;
            border-radius: 12px;
            margin-bottom: 16px;
            font-weight: 700;
            color: #0f172a;
            box-shadow: 0 2px 8px rgba(15, 23, 42, 0.04);
        }
        .soft-card, .metric-card, .plan-card, .report-tile {
            background: #ffffff;
            border: 1px solid #e2e8f0;
            border-top: 4px solid #1e3a8a;
            border-radius: 16px;
            padding: 18px;
            margin-bottom: 14px;
            box-shadow: 0 4px 14px rgba(15, 23, 42, 0.04);
        }
        .entity-card {
            background: #ffffff;
            border: 1px solid #cbd5e1;
            border-right: 5px solid #0f766e;
            border-radius: 14px;
            padding: 14px 18px;
            margin-bottom: 12px;
        }
        .receipt-box, .printable-report {
            background: #ffffff;
            color: #0f172a;
            border: 1px solid #cbd5e1;
            border-radius: 16px;
            padding: 24px;
            margin: 12px 0;
            box-shadow: 0 4px 16px rgba(15, 23, 42, 0.05);
        }
        .barcode-box {
            background: #ffffff;
            border: 1px dashed #94a3b8;
            border-radius: 12px;
            padding: 12px 16px;
            margin: 14px 0;
            text-align: center;
        }
        .sig-grid {
            display: grid;
            grid-template-columns: repeat(3, 1fr);
            gap: 16px;
            margin-top: 24px;
        }
        .sig-box {
            border: 1px solid #cbd5e1;
            border-radius: 12px;
            padding: 14px;
            text-align: center;
            background: #f8fafc;
        }
        .sig-line {
            border-top: 1px dashed #64748b;
            margin-top: 34px;
            padding-top: 6px;
            font-size: 13px;
            color: #334155;
            font-weight: 700;
        }
        @media print {
            .stSidebar, header, footer, .stButton, .stDownloadButton, .stLinkButton, .no-print, [data-testid="stSidebar"] {
                display: none !important;
            }
            .main, .stApp {
                background: #ffffff !important;
                padding: 0 !important;
            }
        }
    </style>
    """,
    unsafe_allow_html=True,
)

FINANCE_ENTITIES = {
    "مصرف الراجحي": {
        "category": "بنك",
        "base_apr": 4.9,
        "max_tenure_months": 60,
        "max_tenure_real": 300,
        "max_dbr_consumer": 0.45,
        "max_dbr_mortgage": 0.65,
        "min_salary": 5000.0,
        "requirements": "تعريف راتب مصدق، هوية سارية، سجل ائتماني منتظم",
        "notes": "مناسب لتحويل الرواتب والتمويل الشخصي والعقاري المرن.",
    },
    "البنك الأهلي السعودي (SNB)": {
        "category": "بنك",
        "base_apr": 5.1,
        "max_tenure_months": 60,
        "max_tenure_real": 300,
        "max_dbr_consumer": 0.45,
        "max_dbr_mortgage": 0.65,
        "min_salary": 4500.0,
        "requirements": "تعريف راتب، كشف حساب 3 أشهر عند الحاجة، هوية سارية",
        "notes": "عروض تنافسية للقطاعات الحكومية وشبه الحكومية.",
    },
    "بنك الرياض": {
        "category": "بنك",
        "base_apr": 5.2,
        "max_tenure_months": 60,
        "max_tenure_real": 240,
        "max_dbr_consumer": 0.45,
        "max_dbr_mortgage": 0.65,
        "min_salary": 5000.0,
        "requirements": "تعريف راتب، إثبات التزامات، هوية سارية",
        "notes": "إجراءات سريعة لعملاء التمويل العقاري والشخصي.",
    },
    "مصرف الإنماء": {
        "category": "بنك",
        "base_apr": 5.0,
        "max_tenure_months": 60,
        "max_tenure_real": 300,
        "max_dbr_consumer": 0.45,
        "max_dbr_mortgage": 0.65,
        "min_salary": 4000.0,
        "requirements": "تعريف راتب، هوية سارية، موافقة ائتمانية",
        "notes": "مرونة في برامج التورق والتمويل الشخصي والعقاري.",
    },
    "شركة التمويل الميسر": {
        "category": "شركة تمويل",
        "base_apr": 7.5,
        "max_tenure_months": 60,
        "max_tenure_real": 180,
        "max_dbr_consumer": 0.45,
        "max_dbr_mortgage": 0.60,
        "min_salary": 3500.0,
        "requirements": "تعريف راتب أو إثبات دخل، هوية سارية، بيانات ضامن عند الطلب",
        "notes": "خيار إضافي لعملاء القطاع الخاص والالتزامات المتوسطة.",
    },
    "شركة نايفات للتمويل": {
        "category": "شركة تمويل",
        "base_apr": 7.9,
        "max_tenure_months": 60,
        "max_tenure_real": 180,
        "max_dbr_consumer": 0.45,
        "max_dbr_mortgage": 0.60,
        "min_salary": 4000.0,
        "requirements": "تعريف راتب، هوية سارية، تقرير ائتماني",
        "notes": "برامج تمويل شخصي وتكميلي وفق الضوابط المعتمدة.",
    },
}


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
        return False, f"انتهت فترة النسخة التجريبية بتاريخ {exp_d}"
    return True, f"نسخة تجريبية نشطة — متبقي {days_left} يوم"


def ensure_tenant_defaults(t_data: dict) -> dict:
    t_data.setdefault("name", "منشأة")
    t_data.setdefault("buyer_name", t_data["name"])
    t_data.setdefault("address", "المملكة العربية السعودية")
    t_data.setdefault("phone", "")
    t_data.setdefault("email", t_data.get("admin_email", "admin@sadad.sa"))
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
    t_data.setdefault("base_app_url", "https://gdp-dashboard-7pagcfzag6b.streamlit.app/")
    t_data.setdefault("share_link", t_data["base_app_url"])
    t_data.setdefault("chart", base_daman_chart())
    t_data.setdefault("clients", [])
    t_data.setdefault("employees", [])
    t_data.setdefault("non_employees", [])
    t_data.setdefault("commissions", [])
    t_data.setdefault("partners", [])
    t_data.setdefault("vouchers", [])
    t_data.setdefault("journal", [])
    return t_data


def build_partner_portal_link(t_data: dict, tenant_id: str, partner_token: str) -> str:
    base = (t_data.get("base_app_url") or "https://gdp-dashboard-7pagcfzag6b.streamlit.app/").split("?")[0]
    q = urllib.parse.urlencode({"tenant": tenant_id, "role": "partner", "token": partner_token})
    return f"{base}?{q}"


def rebuild_tenant_accounting(t_data: dict) -> None:
    ensure_tenant_defaults(t_data)
    for _, acc in t_data["chart"].items():
        acc.setdefault("opening_balance", float(acc.get("balance", 0.0)))
        acc["balance"] = float(acc["opening_balance"])

    # إعادة تصفير رأس مال الشركاء من أرصدة الشركاء الحالية إن وُجدت
    for p in t_data["partners"]:
        p_code = str(p.get("acc_code", "3101001"))
        if p_code in t_data["chart"]:
            t_data["chart"][p_code]["balance"] = float(t_data["chart"][p_code].get("opening_balance", 0.0))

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
        client_code = (
            client_obj.get("acc_code")
            if client_obj and client_obj.get("acc_code") in t_data["chart"]
            else ("1103001" if "1103001" in t_data["chart"] else None)
        )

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
                {"entry_id": entry_counter, "date": v_date, "voucher_id": v_id, "acc_code": debit_acc, "acc_name": t_data["chart"][debit_acc]["name"], "debit": amt, "credit": 0.0, "notes": f"{v_type} {v_id}: {notes}"}
            )
            t_data["chart"][debit_acc]["balance"] += amt if t_data["chart"][debit_acc]["balance_type"] == "مدين" else -amt

            t_data["journal"].append(
                {"entry_id": entry_counter, "date": v_date, "voucher_id": v_id, "acc_code": credit_acc, "acc_name": t_data["chart"][credit_acc]["name"], "debit": 0.0, "credit": amt, "notes": f"{v_type} {v_id}: {notes}"}
            )
            t_data["chart"][credit_acc]["balance"] += amt if t_data["chart"][credit_acc]["balance_type"] == "دائن" else -amt

            if emp_comm > 0 and "5101001" in t_data["chart"] and "2102001" in t_data["chart"]:
                t_data["journal"].append(
                    {"entry_id": entry_counter, "date": v_date, "voucher_id": v_id, "acc_code": "5101001", "acc_name": t_data["chart"]["5101001"]["name"], "debit": emp_comm, "credit": 0.0, "notes": f"عمولة ({emp_name}) - {v_id}"}
                )
                t_data["chart"]["5101001"]["balance"] += emp_comm
                t_data["journal"].append(
                    {"entry_id": entry_counter, "date": v_date, "voucher_id": v_id, "acc_code": "2102001", "acc_name": t_data["chart"]["2102001"]["name"], "debit": 0.0, "credit": emp_comm, "notes": f"مستحق عمولة ({emp_name}) - {v_id}"}
                )
                t_data["chart"]["2102001"]["balance"] += emp_comm

            entry_counter += 1

    for c in t_data["clients"]:
        paid_sum = sum(float(v.get("amount", 0.0)) for v in t_data["vouchers"] if v.get("type") == "سند قبض" and v.get("client") == c["name"])
        c["paid"] = paid_sum
        c["remaining"] = max(0.0, float(c.get("total_debt", 0.0)) - paid_sum)


def compute_changes_fingerprint(tenant_id: str, t_data: dict) -> str:
    payload = {
        "tenant_id": tenant_id,
        "name": t_data.get("name"),
        "address": t_data.get("address"),
        "phone": t_data.get("phone"),
        "email": t_data.get("email"),
        "chart_count": len(t_data.get("chart", {})),
        "clients_count": len(t_data.get("clients", [])),
        "partners_count": len(t_data.get("partners", [])),
        "vouchers_count": len(t_data.get("vouchers", [])),
        "journal_count": len(t_data.get("journal", [])),
        "total_capital": sum(float(p.get("capital", 0.0)) for p in t_data.get("partners", [])),
        "total_debt": sum(float(c.get("total_debt", 0.0)) for c in t_data.get("clients", [])),
        "total_vouchers": sum(float(v.get("amount", 0.0)) for v in t_data.get("vouchers", [])),
    }
    raw = json.dumps(payload, sort_keys=True, ensure_ascii=False).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()[:12].upper()


def build_barcode_svg(code_val: str) -> str:
    digest = hashlib.sha256(code_val.encode("utf-8")).hexdigest()
    bits = "".join(f"{int(ch, 16):04b}" for ch in digest[:20])
    x = 8
    rects = []
    for bit in bits:
        w = 3.0 if bit == "1" else 1.4
        if bit == "1":
            rects.append(f"<rect x='{x:.1f}' y='6' width='{w:.1f}' height='40' fill='#0f172a'/>")
        x += w + 1.4
    total_w = max(220, int(x + 8))
    return f"<svg width='{total_w}' height='52' viewBox='0 0 {total_w} 52' xmlns='http://www.w3.org/2000/svg'>{''.join(rects)}</svg>"


def render_unified_change_barcode(tenant_id: str, t_data: dict, doc_type: str = "ALL_CHANGES", ref_id: str = "SYNC") -> str:
    fp = compute_changes_fingerprint(tenant_id, t_data)
    code_val = f"SADAD|{tenant_id}|{doc_type}|{ref_id}|CHG-{fp}".upper()
    svg = build_barcode_svg(code_val)
    st.markdown(
        f"<div class='barcode-box'><div style='font-size:12px;color:#334155;font-weight:700;margin-bottom:4px;'>الباركود الموحّد الشامل لجميع التغييرات</div>{svg}<div style='font-family:monospace;font-size:12px;color:#0f172a;'>{code_val}</div></div>",
        unsafe_allow_html=True,
    )
    return code_val


def render_signature_block(accountant_label: str = "توقيع المحاسب", partners_label: str = "توقيع الشركاء", manager_label: str = "اعتماد المدير العام") -> None:
    st.markdown(
        f"""
        <div class='sig-grid'>
            <div class='sig-box'><div class='sig-line'>{accountant_label}</div></div>
            <div class='sig-box'><div class='sig-line'>{partners_label}</div></div>
            <div class='sig-box'><div class='sig-line'>{manager_label}</div></div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_print_toolbar(key_prefix: str, title: str, t_data: dict, barcode_val: str, body_html: str, plain_text: str) -> None:
    svg = build_barcode_svg(barcode_val)
    sigs = (
        "<div style='display:flex;gap:16px;margin-top:30px;'>"
        "<div style='flex:1;border-top:1px dashed #64748b;padding-top:6px;text-align:center;'>توقيع المحاسب</div>"
        "<div style='flex:1;border-top:1px dashed #64748b;padding-top:6px;text-align:center;'>توقيع الشركاء</div>"
        "<div style='flex:1;border-top:1px dashed #64748b;padding-top:6px;text-align:center;'>اعتماد المدير العام</div>"
        "</div>"
    )
    html_doc = (
        f"<html dir='rtl' lang='ar'><head><meta charset='utf-8'><title>{title}</title>"
        f"<style>body{{font-family:'Cairo',Tahoma,Arial,sans-serif;padding:24px;color:#0f172a;}}"
        f"h2{{color:#1e3a8a;margin-bottom:4px;}}table{{width:100%;border-collapse:collapse;margin-top:12px;}}"
        f"th,td{{border:1px solid #cbd5e1;padding:8px;text-align:right;}}</style></head>"
        f"<body><h2>{t_data['name']} — {title}</h2>"
        f"<p>العنوان: {t_data.get('address','')} | الجوال: {t_data.get('phone','')} | البريد: {t_data.get('email','')}</p>"
        f"<div>{svg}<br><small>{barcode_val}</small></div><hr>{body_html}{sigs}</body></html>"
    )
    c1, c2, c3 = st.columns(3)
    with c1:
        components.html(
            "<button onclick='window.parent.print()' style='width:100%;padding:9px 14px;border-radius:10px;border:1px solid #1e3a8a;background:#1e3a8a;color:#fff;font-weight:700;cursor:pointer;'>🖨️ طباعة مباشرة</button>",
            height=48,
        )
    c2.download_button("⬇️ تحميل HTML للطباعة", data=html_doc.encode("utf-8-sig"), file_name=f"{key_prefix}.html", mime="text/html", key=f"dl_html_{key_prefix}", use_container_width=True)
    c3.download_button("📄 تحميل نصي (TXT)", data=plain_text.encode("utf-8-sig"), file_name=f"{key_prefix}.txt", mime="text/plain", key=f"dl_txt_{key_prefix}", use_container_width=True)


def calculate_entity_offer(entity_name: str, tot_inc: float, tot_commit: float, has_real_estate: bool, tenure_months: int, is_retiree: bool = False, custom_apr: float | None = None) -> dict:
    cfg = FINANCE_ENTITIES[entity_name]
    dbr_cap = 0.25 if is_retiree else (cfg["max_dbr_mortgage"] if has_real_estate else cfg["max_dbr_consumer"])
    max_installment = tot_inc * dbr_cap
    avail = max(0.0, max_installment - tot_commit)
    apr = float(cfg["base_apr"] if custom_apr is None else custom_apr)
    r = (apr / 100.0) / 12.0
    principal = avail * tenure_months if (r == 0 or avail <= 0) else avail * ((1 - (1 + r) ** (-tenure_months)) / r)
    total_repayment = avail * tenure_months
    meets_salary = tot_inc >= float(cfg.get("min_salary", 0.0))
    status = "مؤهل مبدئياً" if (avail > 0 and meets_salary) else ("غير مكتمل (الحد الأدنى للراتب)" if avail > 0 else "غير مؤهل حالياً")
    return {
        "الجهة": entity_name,
        "الفئة": cfg["category"],
        "الأهلية": status,
        "النسبة السنوية %": round(apr, 2),
        "الحد الأقصى للقسط": round(max_installment, 2),
        "القسط الشهري المتاح": round(avail, 2),
        "صافي النازل للعميل": round(principal, 2),
        "إجمالي الربح": round(max(0.0, total_repayment - principal), 2),
        "إجمالي السداد": round(total_repayment, 2),
    }


def build_admin_reports(t_data: dict, cur: str) -> dict[str, pd.DataFrame]:
    clients = t_data.get("clients", [])
    vouchers = t_data.get("vouchers", [])
    partners = t_data.get("partners", [])
    journal = t_data.get("journal", [])

    debts_df = pd.DataFrame(
        [{"العميل": c.get("name", ""), "إجمالي الدين": float(c.get("total_debt", 0.0)), "المسدد": float(c.get("paid", 0.0)), "المتبقي": float(c.get("remaining", 0.0)), "العملة": cur} for c in clients]
    ) if clients else pd.DataFrame(columns=["العميل", "إجمالي الدين", "المسدد", "المتبقي", "العملة"])

    rev = sum(float(v.get("balance", 0.0)) for k, v in t_data["chart"].items() if k.startswith("4"))
    exp = sum(float(v.get("balance", 0.0)) for k, v in t_data["chart"].items() if k.startswith("5"))
    net_profit = rev - exp
    shares_df = pd.DataFrame(
        [
            {
                "الشريك": p.get("name", ""),
                "النسبة %": float(p.get("share_pct", 0.0)),
                "رأس المال": float(p.get("capital", 0.0)),
                "حصة الربح": round(net_profit * float(p.get("share_pct", 0.0)) / 100.0, 2),
                "المسحوبات": float(p.get("withdrawn", 0.0)),
            }
            for p in partners
        ]
    ) if partners else pd.DataFrame(columns=["الشريك", "النسبة %", "رأس المال", "حصة الربح", "المسحوبات"])

    expenses_df = pd.DataFrame([v for v in vouchers if v.get("type") == "سند صرف"]) if any(v.get("type") == "سند صرف" for v in vouchers) else pd.DataFrame(columns=["id", "date", "client", "amount", "notes"])
    customers_df = pd.DataFrame(clients) if clients else pd.DataFrame(columns=["id", "name", "phone", "total_debt", "remaining"])
    all_tx_df = pd.DataFrame(journal if journal else vouchers) if (journal or vouchers) else pd.DataFrame(columns=["date", "type", "amount", "notes"])
    return {"debts": debts_df, "shares": shares_df, "expenses": expenses_df, "customers": customers_df, "all_tx": all_tx_df}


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
                "address": "رفحاء — حي الفيصلية، المملكة العربية السعودية",
                "phone": "0500000000",
                "email": "daman@sadad.sa",
                "admin_email": "daman@sadad.sa",
                "accountant_email": "acc@sadad.sa",
                "accountant_pass": "123456",
                "password_hash": hash_pass("123456"),
                "edition_type": "أصلية",
                "partners": [
                    {"name": "شريك أول", "phone": "0501111111", "acc_code": "3101001", "share_pct": 50.0, "capital": 50000.0, "withdrawn": 0.0, "token": "P-DAMAN-1"},
                    {"name": "شريك ثاني", "phone": "0502222222", "acc_code": "3101001", "share_pct": 50.0, "capital": 50000.0, "withdrawn": 0.0, "token": "P-DAMAN-2"},
                ],
            }
        ),
        "preview_demo": ensure_tenant_defaults(
            {
                "name": "نسخة المعاينة الجاهزة (مكتب ضمان السداد)",
                "buyer_name": "معاينة العمليات والتمويل",
                "address": "الرياض — طريق الملك فهد",
                "phone": "0550000000",
                "email": "preview@sadad.sa",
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
                "non_employees": [{"name": "وسيط خارجي", "phone": "0552223344", "fixed_comm": 1.0}],
                "partners": [
                    {"name": "شريك أول", "phone": "0503334455", "acc_code": "3101001", "share_pct": 50.0, "capital": 105000.0, "withdrawn": 0.0, "token": "P-DEMO-1"},
                    {"name": "شريك ثاني", "phone": "0504445566", "acc_code": "3101001", "share_pct": 50.0, "capital": 105000.0, "withdrawn": 0.0, "token": "P-DEMO-2"},
                ],
                "vouchers": [
                    {"id": "REC-001", "date": str(date.today()), "type": "سند قبض", "client": "عميل معاينة 1", "amount": 10000.0, "payment_method": "البنك", "bank_acc": "1102001", "employee": "موظف معاينة", "partner_exp": "", "emp_comm": 1.0, "notes": "دفعة معاينة", "posted": True}
                ],
            }
        ),
    }
    rebuild_tenant_accounting(st.session_state.tenants["preview_demo"])

# دعم الدخول المباشر عبر رابط الشريك (Query Params)
qp = st.query_params
if st.session_state.current_tenant is None and qp.get("role") == "partner" and qp.get("tenant") in st.session_state.tenants:
    t_qp = ensure_tenant_defaults(st.session_state.tenants[qp.get("tenant")])
    tok = qp.get("token", "")
    matched_p = next((p for p in t_qp.get("partners", []) if p.get("token") == tok), None)
    if matched_p:
        st.session_state.current_tenant = qp.get("tenant")
        st.session_state.user_role = "شريك (اطلاع وتقارير)"
        st.session_state.logged_user_name = matched_p["name"]

# ==========================================
# شاشة الدخول
# ==========================================
if st.session_state.current_tenant is None:
    st.markdown(
        '<div class="saas-header"><h1>منصة سداد السحابية المتكاملة 💼</h1>'
        '<p>نظام المحاسبة وإدارة الديون والشركاء ودراسة التمويل — الإصدار الموحّد</p></div>',
        unsafe_allow_html=True,
    )
    tab_login, tab_buyers, tab_register = st.tabs(["🔐 تسجيل الدخول", "🎛️ إدارة المشترين والنسخ", "✨ تسجيل مكتب جديد"])
    with tab_login:
        t_keys = list(st.session_state.tenants.keys())
        sel_t = st.selectbox("اختر المنشأة:", t_keys, format_func=lambda k: st.session_state.tenants[k]["name"])
        t_obj = ensure_tenant_defaults(st.session_state.tenants[sel_t])
        ok_lic, lic_txt = get_license_status(t_obj)
        st.info(lic_txt)
        role_sel = st.selectbox("الصلاحية:", ["إدارة", "محاسب (تحكم وإدخال كامل)", "شريك (اطلاع وتقارير)", "موظف تحصيل"])
        em = st.text_input("البريد الإلكتروني", value=t_obj["accountant_email"] if "محاسب" in role_sel else t_obj["admin_email"])
        pw = st.text_input("كلمة المرور", type="password", value="123" if role_sel == "موظف تحصيل" else "123456")
        if st.button("دخول المنصة 🔓"):
            ok_admin = em.strip() == t_obj["admin_email"] and t_obj["password_hash"] == hash_pass(pw)
            ok_acc = em.strip() == t_obj["accountant_email"] and pw == t_obj["accountant_pass"]
            ok_partner = "شريك" in role_sel and pw == "123456"
            ok_emp = any(e.get("email") == em.strip() and e.get("password") == pw for e in t_obj.get("employees", []))
            if ok_admin or ok_acc or ok_partner or ok_emp:
                st.session_state.current_tenant = sel_t
                st.session_state.user_role = role_sel
                st.session_state.logged_user_name = em.strip() or t_obj["name"]
                st.rerun()
            else:
                st.error("بيانات الدخول غير صحيحة.")
    with tab_buyers:
        b_keys = list(st.session_state.tenants.keys())
        sel_b = st.selectbox("اختر المشتري:", b_keys, key="buyer_sel")
        b_obj = ensure_tenant_defaults(st.session_state.tenants[sel_b])
        with st.form("buyer_edit"):
            b_name = st.text_input("اسم المكتب", value=b_obj["name"])
            b_ed = st.selectbox("نوع النسخة", ["تجريبية", "أصلية"], index=1 if b_obj["edition_type"] == "أصلية" else 0)
            b_exp = st.date_input("تاريخ الانتهاء", value=parse_date_safe(b_obj["expiry_date"]))
            if st.form_submit_button("💾 حفظ"):
                b_obj["name"] = b_name.strip() or b_obj["name"]
                b_obj["edition_type"] = b_ed
                b_obj["expiry_date"] = str(b_exp)
                st.success("تم الحفظ.")
                st.rerun()
    with tab_register:
        with st.form("reg_office"):
            r_name = st.text_input("اسم المؤسسة / المكتب")
            r_email = st.text_input("البريد الإلكتروني")
            r_pass = st.text_input("كلمة المرور", type="password")
            if st.form_submit_button("إنشاء الحساب"):
                if r_name and r_email and r_pass:
                    new_id = f"office_{len(st.session_state.tenants)+1}"
                    st.session_state.tenants[new_id] = ensure_tenant_defaults({"name": r_name.strip(), "email": r_email.strip(), "admin_email": r_email.strip(), "password_hash": hash_pass(r_pass)})
                    st.session_state.current_tenant = new_id
                    st.session_state.user_role = "إدارة"
                    st.session_state.logged_user_name = r_name.strip()
                    st.rerun()
    st.stop()

# ==========================================
# النظام الداخلي
# ==========================================
tenant_id = st.session_state.current_tenant
tenant_data = ensure_tenant_defaults(st.session_state.tenants[tenant_id])
cur = tenant_data["currency"]
role = st.session_state.user_role or "إدارة"
_, lic_note = get_license_status(tenant_data)

if "شريك" in role:
    menu_options = ["💰 الشركاء وروابط الدخول", "📈 التقارير المالية الختامية", "📖 دفتر اليومية العامة", "⚖️ ميزان المراجعة"]
else:
    menu_options = [
        "🛡️ شاشة الإدارة والتقارير",
        "📊 لوحة التحكم والمؤشرات",
        "🌳 شجرة الحسابات",
        "📝 سندات القبض والصرف",
        "📖 دفتر اليومية العامة",
        "⚖️ ميزان المراجعة",
        "👥 إدارة العملاء والديون",
        "💳 التمويل والأهلية والبنوك",
        "💰 الشركاء وروابط الدخول",
        "📈 التقارير المالية الختامية",
        "⚙️ إعدادات الشركة والروابط",
    ]

with st.sidebar:
    st.image(tenant_data["logo"], width=70)
    st.markdown(f"### {tenant_data['name']}")
    st.caption(f"المستخدم: {st.session_state.logged_user_name} | {role}")
    if st.button("🚪 تسجيل الخروج", use_container_width=True):
        st.session_state.current_tenant = None
        st.query_params.clear()
        st.rerun()
    menu = st.radio("القائمة الرئيسية:", menu_options, key="nav_menu")

st.markdown(f"<div class='smak-bar'>🏛️ {tenant_data['name']} &nbsp;|&nbsp; {lic_note} &nbsp;|&nbsp; 📍 {tenant_data.get('address','')}</div>", unsafe_allow_html=True)

if menu == "🛡️ شاشة الإدارة والتقارير":
    st.title("🛡️ شاشة الإدارة — مربعات تحميل التقارير")
    reports = build_admin_reports(tenant_data, cur)
    tiles = [
        ("debts", "📉 تقرير الديون", "debt_report"),
        ("shares", "🥧 تقرير الحصص", "shares_report"),
        ("expenses", "💸 تقرير المصروفات", "expenses_report"),
        ("customers", "👥 تقرير العملاء", "customers_report"),
        ("all_tx", "📚 تقرير شامل جميع الحركات", "all_transactions_report"),
    ]
    for i in range(0, len(tiles), 2):
        cols = st.columns(2)
        for j, col in enumerate(cols):
            if i + j >= len(tiles):
                break
            k_r, t_r, fn = tiles[i + j]
            df_r = reports[k_r]
            with col:
                st.markdown(f"<div class='report-tile'><h4>{t_r}</h4><small>السجلات: {len(df_r)}</small></div>", unsafe_allow_html=True)
                st.dataframe(df_r, use_container_width=True, height=180)
                c1, c2 = st.columns(2)
                c1.download_button(f"⬇️ CSV — {t_r}", data=df_r.to_csv(index=False).encode("utf-8-sig"), file_name=f"{fn}.csv", mime="text/csv", key=f"csv_{k_r}", use_container_width=True)
                c2.download_button(f"🖨️ HTML — {t_r}", data=df_r.to_html(index=False).encode("utf-8-sig"), file_name=f"{fn}.html", mime="text/html", key=f"html_{k_r}", use_container_width=True)
    b_val = render_unified_change_barcode(tenant_id, tenant_data, "ADMIN", str(date.today()))
    render_signature_block()
    render_print_toolbar("admin_all", "تقرير الإدارة الشامل", tenant_data, b_val, reports["all_tx"].to_html(index=False), reports["all_tx"].to_string(index=False))

elif menu == "📊 لوحة التحكم والمؤشرات":
    st.title("📊 لوحة التحكم والمؤشرات")
    total_debt = sum(float(c.get("total_debt", 0.0)) for c in tenant_data["clients"])
    total_paid = sum(float(c.get("paid", 0.0)) for c in tenant_data["clients"])
    total_cap = sum(float(p.get("capital", 0.0)) for p in tenant_data["partners"])
    cash_bal = float(tenant_data["chart"].get("1101001", {}).get("balance", 0.0))
    bank_bal = float(tenant_data["chart"].get("1102001", {}).get("balance", 0.0))
    net_bal = float(tenant_data["chart"].get("1102002", {}).get("balance", 0.0))
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("إجمالي الديون", f"{total_debt:,.2f} {cur}")
    c2.metric("المحصل", f"{total_paid:,.2f} {cur}")
    c3.metric("رأس مال الشركاء", f"{total_cap:,.2f} {cur}")
    c4.metric("السيولة الكلية", f"{cash_bal + bank_bal + net_bal:,.2f} {cur}")
    render_unified_change_barcode(tenant_id, tenant_data, "DASHBOARD", str(date.today()))
    if tenant_data["vouchers"]:
        st.dataframe(pd.DataFrame(tenant_data["vouchers"]), use_container_width=True)

elif menu == "🌳 شجرة الحسابات":
    st.title("🌳 شجرة الحسابات")
    with st.form("add_acc"):
        a1, a2, a3, a4 = st.columns(4)
        code = a1.text_input("رمز الحساب")
        name = a2.text_input("اسم الحساب")
        acc_type = a3.selectbox("التصنيف", ["أصول متداولة", "التزامات متداولة", "حقوق ملكية", "إيرادات", "مصروفات"])
        nature = a4.selectbox("الطبيعة", ["مدين", "دائن"])
        op = st.number_input("الرصيد الافتتاحي", min_value=0.0, value=0.0)
        if st.form_submit_button("➕ إضافة حساب"):
            if code.strip() and name.strip():
                tenant_data["chart"][code.strip()] = {"name": name.strip(), "type": acc_type, "balance_type": nature, "opening_balance": float(op), "balance": float(op)}
                rebuild_tenant_accounting(tenant_data)
                st.success("تمت إضافة الحساب.")
                st.rerun()
    rows = [{"الرمز": k, "اسم الحساب": v["name"], "التصنيف": v["type"], "الطبيعة": v["balance_type"], "الرصيد الافتتاحي": v.get("opening_balance", 0.0), "الرصيد الحالي": v.get("balance", 0.0)} for k, v in tenant_data["chart"].items()]
    st.dataframe(pd.DataFrame(rows), use_container_width=True)

elif menu == "📝 سندات القبض والصرف":
    st.title("📝 سندات القبض والصرف")
    t1, t2, t3 = st.tabs(["💵 سند قبض", "💸 سند صرف", "📋 السجل والطباعة"])
    with t1:
        if not tenant_data["clients"]:
            st.warning("لا يوجد عملاء مسجلون بعد. أضف عميلاً من (إدارة العملاء والديون).")
        else:
            with st.form("rec_v"):
                c_sel = st.selectbox("العميل", [c["name"] for c in tenant_data["clients"]])
                amt = st.number_input("المبلغ", min_value=1.0, value=1000.0)
                pay_m = st.selectbox("طريقة السداد", ["الصندوق", "البنك", "الشبكة"])
                note = st.text_input("البيان", "قسط سداد مديونية")
                v_date = st.date_input("التاريخ", datetime.now())
                if st.form_submit_button("حفظ وترحيل سند القبض"):
                    bank_code = "1101001" if pay_m == "الصندوق" else ("1102001" if pay_m == "البنك" else "1102002")
                    v_id = f"REC-{len(tenant_data['vouchers'])+1:03d}"
                    tenant_data["vouchers"].append({"id": v_id, "date": str(v_date), "type": "سند قبض", "client": c_sel, "amount": float(amt), "payment_method": pay_m, "bank_acc": bank_code, "notes": note, "posted": True})
                    rebuild_tenant_accounting(tenant_data)
                    st.success(f"تم ترحيل {v_id}")
                    st.rerun()
    with t2:
        partner_opts = [""] + [p["name"] for p in tenant_data["partners"]]
        with st.form("pay_v"):
            payee = st.text_input("المستفيد")
            amt = st.number_input("المبلغ", min_value=1.0, value=500.0)
            from_acc = st.selectbox("الصرف من", ["1101001 - صندوق النقدية الرئيسي", "1102001 - الحساب البنكي الرئيسي", "1102002 - حساب الشبكة (مدى)"])
            exp_choices = [f"{k} - {v['name']}" for k, v in tenant_data["chart"].items() if k.startswith(("5", "2", "3"))]
            to_acc = st.selectbox("الحساب المدين", exp_choices if exp_choices else ["5101002 - مصروفات إدارية وتشغيلية"])
            p_payer = st.selectbox("مصروف دفعه شريك", partner_opts)
            note = st.text_input("البيان", "مصروف تشغيلي")
            v_date = st.date_input("التاريخ", datetime.now())
            if st.form_submit_button("حفظ وترحيل سند الصرف"):
                if payee.strip():
                    v_id = f"PAY-{len(tenant_data['vouchers'])+1:03d}"
                    tenant_data["vouchers"].append({"id": v_id, "date": str(v_date), "type": "سند صرف", "client": payee.strip(), "amount": float(amt), "payment_method": from_acc.split(" - ")[1], "bank_acc": from_acc.split(" - ")[0], "debit_acc": to_acc.split(" - ")[0], "partner_exp": p_payer, "notes": note, "posted": True})
                    rebuild_tenant_accounting(tenant_data)
                    st.success(f"تم ترحيل {v_id}")
                    st.rerun()
    with t3:
        if tenant_data["vouchers"]:
            df_v = pd.DataFrame(tenant_data["vouchers"])
            st.dataframe(df_v, use_container_width=True)
            sel_id = st.selectbox("اختر سنداً للطباعة:", [v["id"] for v in tenant_data["vouchers"]])
            v_obj = next(v for v in tenant_data["vouchers"] if v["id"] == sel_id)
            body_h = f"<p><b>النوع:</b> {v_obj['type']} | <b>الرقم:</b> {v_obj['id']} | <b>التاريخ:</b> {v_obj['date']}</p><p><b>الطرف:</b> {v_obj['client']} | <b>المبلغ:</b> {float(v_obj['amount']):,.2f} {cur}</p><p><b>البيان:</b> {v_obj.get('notes','')}</p>"
            st.markdown(f"<div class='receipt-box'>{body_h}</div>", unsafe_allow_html=True)
            b_val = render_unified_change_barcode(tenant_id, tenant_data, "VOUCHER", str(sel_id))
            render_signature_block()
            render_print_toolbar(f"v_{sel_id}", f"سند {sel_id}", tenant_data, b_val, body_h, df_v.to_string(index=False))
        else:
            st.info("لا توجد سندات مسجلة.")

elif menu == "📖 دفتر اليومية العامة":
    st.title("📖 دفتر اليومية العامة")
    if tenant_data["journal"]:
        df_j = pd.DataFrame(tenant_data["journal"])
        st.dataframe(df_j, use_container_width=True)
        b_val = render_unified_change_barcode(tenant_id, tenant_data, "JOURNAL", str(date.today()))
        render_signature_block()
        render_print_toolbar("journal", "دفتر اليومية العامة", tenant_data, b_val, df_j.to_html(index=False), df_j.to_string(index=False))
    else:
        st.info("لا توجد قيود.")

elif menu == "⚖️ ميزان المراجعة":
    st.title("⚖️ ميزان المراجعة")
    tb_df = pd.DataFrame(
        [{"كود الحساب": k, "اسم الحساب": v["name"], "الرصيد الافتتاحي": float(v.get("opening_balance", 0.0)), "مدين": sum(j["debit"] for j in tenant_data["journal"] if j["acc_code"] == k), "دائن": sum(j["credit"] for j in tenant_data["journal"] if j["acc_code"] == k), "الرصيد الحالي": float(v.get("balance", 0.0))} for k, v in tenant_data["chart"].items()]
    )
    st.dataframe(tb_df, use_container_width=True)
    b_val = render_unified_change_barcode(tenant_id, tenant_data, "TRIAL_BALANCE", str(date.today()))
    render_signature_block()
    render_print_toolbar("tb", "ميزان المراجعة", tenant_data, b_val, tb_df.to_html(index=False), tb_df.to_string(index=False))

elif menu == "👥 إدارة العملاء والديون":
    st.title("👥 إدارة العملاء والديون")
    with st.form("add_client"):
        c1, c2, c3 = st.columns(3)
        cn = c1.text_input("اسم العميل")
        cp = c2.text_input("رقم الجوال", value="0500000000")
        cd = c3.number_input("إجمالي الدين", min_value=0.0, value=10000.0)
        if st.form_submit_button("💾 حفظ العميل"):
            if cn.strip():
                code = f"1103{len(tenant_data['clients'])+1:03d}"
                tenant_data["chart"][code] = {"name": f"ذمم - {cn.strip()}", "type": "أصول متداولة", "balance_type": "مدين", "opening_balance": float(cd), "balance": float(cd)}
                tenant_data["clients"].append({"id": f"C{len(tenant_data['clients'])+1:03d}", "name": cn.strip(), "phone": cp.strip(), "acc_code": code, "total_debt": float(cd), "paid": 0.0, "remaining": float(cd)})
                rebuild_tenant_accounting(tenant_data)
                st.success("تم حفظ العميل.")
                st.rerun()
    if tenant_data["clients"]:
        st.dataframe(pd.DataFrame(tenant_data["clients"]), use_container_width=True)

elif menu == "💳 التمويل والأهلية والبنوك":
    st.title("💳 دراسة التمويل والأهلية ودليل البنوك وشركات التمويل")
    col_a, col_b = st.columns(2)
    with col_a:
        st.markdown("<div class='soft-card'><h4>بيانات العميل</h4></div>", unsafe_allow_html=True)
        basic = st.number_input("الراتب الأساسي", min_value=0.0, step=500.0, value=10000.0)
        allow = st.number_input("البدلات", min_value=0.0, step=250.0, value=2500.0)
        commit = st.number_input("الالتزامات الشهرية الحالية", min_value=0.0, step=250.0, value=2400.0)
        is_retiree = st.checkbox("متقاعد (سقف 25%)")
    with col_b:
        st.markdown("<div class='soft-card'><h4>إعدادات الجهة التمويلية</h4></div>", unsafe_allow_html=True)
        entity = st.selectbox("اختر البنك أو شركة التمويل", list(FINANCE_ENTITIES.keys()))
        cfg = FINANCE_ENTITIES[entity]
        real_estate = st.checkbox("تمويل عقاري")
        max_t = int(cfg["max_tenure_real"] if real_estate else cfg["max_tenure_months"])
        tenure = st.slider("المدة (بالأشهر)", 12, max_t, min(60, max_t), 6)
        custom_apr = st.number_input("نسبة التمويل السنوية %", min_value=0.0, max_value=40.0, value=float(cfg["base_apr"]), step=0.1)

    offer = calculate_entity_offer(entity, basic + allow, commit, real_estate, tenure, is_retiree=is_retiree, custom_apr=custom_apr)
    m1, m2, m3, m4 = st.columns(4)
    m1.metric("الأهلية", offer["الأهلية"])
    m2.metric("القسط المتاح", f"{offer['القسط الشهري المتاح']:,.2f} {cur}")
    m3.metric("صافي النازل", f"{offer['صافي النازل للعميل']:,.2f} {cur}")
    m4.metric("إجمالي الربح", f"{offer['إجمالي الربح']:,.2f} {cur}")

    st.markdown(
        f"<div class='entity-card'><b>{entity}</b> ({cfg['category']}) — الحد الأدنى للراتب: {cfg['min_salary']:,.0f} {cur}<br>"
        f"<b>المتطلبات:</b> {cfg['requirements']}<br><b>ملاحظات:</b> {cfg['notes']}</div>",
        unsafe_allow_html=True,
    )

    comp_df = pd.DataFrame([calculate_entity_offer(k, basic + allow, commit, real_estate, min(tenure, int(v["max_tenure_real"] if real_estate else v["max_tenure_months"])), is_retiree=is_retiree) for k, v in FINANCE_ENTITIES.items()])
    st.dataframe(comp_df, use_container_width=True)
    b_val = render_unified_change_barcode(tenant_id, tenant_data, "FINANCE", entity)
    render_signature_block()
    render_print_toolbar("finance_offer", f"دراسة تمويل — {entity}", tenant_data, b_val, comp_df.to_html(index=False), comp_df.to_string(index=False))

elif menu == "💰 الشركاء وروابط الدخول":
    st.title("💰 الشركاء ورأس المال وروابط الدخول")
    if "شريك" not in role:
        with st.form("add_partner"):
            p1, p2, p3, p4 = st.columns(4)
            p_name = p1.text_input("اسم الشريك")
            p_phone = p2.text_input("جوال الشريك")
            p_share = p3.number_input("نسبة الأرباح %", min_value=0.0, max_value=100.0, value=50.0)
            p_cap = p4.number_input("رأس المال", min_value=0.0, value=50000.0)
            p_wd = st.number_input("مسحوبات سابقة", min_value=0.0, value=0.0)
       if p_name.strip():
                    p_code = f"3101{len(tenant_data['partners'])+1:03d}"
                    tenant_data["chart"][p_code] = {
                        "name": f"رأس مال الشريك ({p_name.strip()})",
                        "type": "حقوق ملكية",
                        "balance_type": "دائن",
                        "opening_balance": float(p_cap),
                        "balance": float(p_cap),
                    }
                    partner_seed = f"{tenant_id}-{p_name}-{len(tenant_data['partners'])}".encode("utf-8")
                    tok = f"P-{hashlib.sha256(partner_seed).hexdigest()[:8].upper()}"
                    tenant_data["partners"].append(
                        {
                            "name": p_name.strip(),
                            "phone": p_phone.strip(),
                            "acc_code": p_code,
                            "share_pct": float(p_share),
                            "capital": float(p_cap),
                            "withdrawn": float(p_wd),
                            "token": tok,
                        }
                    )
    if tenant_data["partners"]:
        rev = sum(float(v.get("balance", 0.0)) for k, v in tenant_data["chart"].items() if k.startswith("4"))
        exp = sum(float(v.get("balance", 0.0)) for k, v in tenant_data["chart"].items() if k.startswith("5"))
        net_profit = rev - exp
        rows = []
        for p in tenant_data["partners"]:
            tok = p.get("token") or "P-GEN"
            link = build_partner_portal_link(tenant_data, tenant_id, tok)
            paid_exp = sum(float(v.get("amount", 0.0)) for v in tenant_data["vouchers"] if v.get("type") == "سند صرف" and v.get("partner_exp") == p["name"])
            p_share_amt = net_profit * float(p.get("share_pct", 0.0)) / 100.0
            rows.append({
                "الشريك": p["name"],
                "النسبة %": float(p.get("share_pct", 0.0)),
                "رأس المال": float(p.get("capital", 0.0)),
                "حصة الأرباح": round(p_share_amt, 2),
                "مصروفات دفعها": round(paid_exp, 2),
                "المسحوبات": round(float(p.get("withdrawn", 0.0)), 2),
                "صافي المستحق": round(p_share_amt + paid_exp - float(p.get("withdrawn", 0.0)), 2),
                "رابط الدخول": link,
            })
        df_p = pd.DataFrame(rows)
        st.dataframe(df_p, use_container_width=True)
        pick = st.selectbox("إرسال رابط الدخول لشريك عبر واتساب:", [p["name"] for p in tenant_data["partners"]])
        p_obj = next(p for p in tenant_data["partners"] if p["name"] == pick)
        p_link = build_partner_portal_link(tenant_data, tenant_id, p_obj.get("token", "P-GEN"))
        st.code(p_link, language="text")
        st.link_button("📲 إرسال الرابط عبر WhatsApp", whatsapp_url(p_obj.get("phone", ""), f"مرحباً {p_obj['name']}، رابط دخولك لمتابعة تقارير {tenant_data['name']}: {p_link}"))
        b_val = render_unified_change_barcode(tenant_id, tenant_data, "PARTNERS", str(date.today()))
        render_signature_block()
        render_print_toolbar("partners_report", "تقرير الشركاء ورأس المال", tenant_data, b_val, df_p.to_html(index=False), df_p.to_string(index=False))
    else:
        st.info("لا يوجد شركاء مضافون بعد.")

elif menu == "📈 التقارير المالية الختامية":
    st.title("📈 التقارير المالية الختامية")
    rev = sum(float(v.get("balance", 0.0)) for k, v in tenant_data["chart"].items() if k.startswith("4"))
    exp = sum(float(v.get("balance", 0.0)) for k, v in tenant_data["chart"].items() if k.startswith("5"))
    assets = sum(float(v.get("balance", 0.0)) for k, v in tenant_data["chart"].items() if k.startswith("1"))
    liab = sum(float(v.get("balance", 0.0)) for k, v in tenant_data["chart"].items() if k.startswith("2"))
    eq = sum(float(v.get("balance", 0.0)) for k, v in tenant_data["chart"].items() if k.startswith("3"))
    c1, c2, c3 = st.columns(3)
    c1.metric("الإيرادات", f"{rev:,.2f} {cur}")
    c2.metric("المصروفات", f"{exp:,.2f} {cur}")
    c3.metric("صافي الربح / الخسارة", f"{rev - exp:,.2f} {cur}")
    c4, c5, c6 = st.columns(3)
    c4.metric("الأصول", f"{assets:,.2f} {cur}")
    c5.metric("الالتزامات", f"{liab:,.2f} {cur}")
    c6.metric("حقوق الملكية", f"{eq:,.2f} {cur}")
    b_val = render_unified_change_barcode(tenant_id, tenant_data, "FINAL", str(date.today()))
    render_signature_block()
    html_body = f"<p>الإيرادات: {rev:,.2f} {cur} | المصروفات: {exp:,.2f} {cur} | الصافي: {rev-exp:,.2f} {cur}</p><p>الأصول: {assets:,.2f} {cur} | الالتزامات: {liab:,.2f} {cur} | حقوق الملكية: {eq:,.2f} {cur}</p>"
    render_print_toolbar("final_reports", "التقارير المالية الختامية", tenant_data, b_val, html_body, html_body)

elif menu == "⚙️ إعدادات الشركة والروابط":
    st.title("⚙️ إعدادات الشركة والشعار والبيانات والروابط")
    with st.form("settings_form"):
        name = st.text_input("اسم المؤسسة / المكتب", value=tenant_data["name"])
        address = st.text_input("العنوان", value=tenant_data.get("address", ""))
        phone = st.text_input("رقم الجوال", value=tenant_data.get("phone", ""))
        email = st.text_input("البريد الإلكتروني", value=tenant_data.get("email", tenant_data["admin_email"]))
        acc_email = st.text_input("بريد المحاسب", value=tenant_data.get("accountant_email", "acc@sadad.sa"))
        acc_pass = st.text_input("كلمة مرور المحاسب", value=tenant_data.get("accountant_pass", "123456"))
        base_url = st.text_input("الرابط الأساسي للتطبيق (لبناء روابط الشركاء)", value=tenant_data.get("base_app_url", "https://gdp-dashboard-7pagcfzag6b.streamlit.app/"))
        logo_url = st.text_input("رابط الشعار (URL)", value=tenant_data["logo"])
        logo_file = st.file_uploader("أو رفع ملف شعار (PNG / JPG)", type=["png", "jpg", "jpeg"])
        if st.form_submit_button("💾 حفظ الإعدادات"):
            tenant_data["name"] = name.strip() or tenant_data["name"]
            tenant_data["address"] = address.strip()
            tenant_data["phone"] = phone.strip()
            tenant_data["email"] = email.strip()
            tenant_data["admin_email"] = email.strip() or tenant_data["admin_email"]
            tenant_data["accountant_email"] = acc_email.strip()
            tenant_data["accountant_pass"] = acc_pass
            tenant_data["base_app_url"] = base_url.strip()
            if logo_file is not None:
                b64 = base64.b64encode(logo_file.getvalue()).decode()
                tenant_data["logo"] = f"data:{logo_file.type or 'image/png'};base64,{b64}"
            elif logo_url.strip():
                tenant_data["logo"] = logo_url.strip()
            st.success("تم حفظ الإعدادات.")
            st.rerun()
    render_unified_change_barcode(tenant_id, tenant_data, "SETTINGS", tenant_id)
