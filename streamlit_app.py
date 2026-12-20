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
            "صافي المستحق": round(float(pt["capital"] or 0.0) - float(pt["withdrawn"] or 0.0), 2),
        }
        for pt in pt_rows
    }

    seen_codes: set[str] = set()
    for _, c in df_c.iterrows():
        cc = str(c["code"] or "").strip()
        cn = str(c["name"] or "").strip()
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

        dates_list = list(rec.get("dates") or []) or voucher_dates_by_party.get(cn, [])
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
            partner_totals[pid]["صافي المستحق"] = round(
                float(partner_totals[pid]["رأس المال"])
                + float(partner_totals[pid]["إجمالي الحصص"])
                - float(partner_totals[pid]["المسحوبات"]),
                2,
            )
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
                partner_totals[pid]["صافي المستحق"] = round(
                    float(partner_totals[pid]["رأس المال"])
                    + float(partner_totals[pid]["إجمالي الحصص"])
                    - float(partner_totals[pid]["المسحوبات"]),
                    2,
                )
            cust_rows.append(row_dict)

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
