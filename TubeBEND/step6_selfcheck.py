import numpy as np
import pandas as pd

import config as C
from common import config_key, log_run, loo_reference, read_setups
from step3_detect import unit_of


def ground_truth() -> pd.DataFrame:
    geo = pd.read_csv(C.SRC_GEOMETRY_CSV, sep=";", decimal=",", header=[0, 1])
    top = pd.Series([c[0] for c in geo.columns]).where(lambda s: ~s.str.startswith("Unnamed")).ffill()
    geo.columns = pd.MultiIndex.from_arrays([top, [c[1] for c in geo.columns]])
    section = geo[("Abschnitt", geo.columns[0][1])]
    point = geo[("Messstelle", geo.columns[1][1])].astype(str)
    pos, coll = geo["Position (Winkel ° bzw. Abstand mm)"], geo["Collapse [mm]"]
    end_row = (section == "Bogen") & (point == "Ende")
    arc = section == "Bogen"
    gt = pd.DataFrame({"springback_deg": C.GT_TARGET_ANGLE_DEG - pos[end_row].iloc[0],
                       "collapse_min_mm": coll[arc].min()})
    gt.index.name = "orig_id"
    setups = read_setups()
    gt["config"] = [config_key(setups.loc[o]) for o in gt.index]
    all_orig = pd.Series(True, index=gt.index)
    orig = pd.Series(gt.index, index=gt.index)
    for col in ("springback_deg", "collapse_min_mm"):
        ref = loo_reference(gt[col], gt["config"], orig, all_orig)
        gt[f"{col}_z"] = ref["z_mad"]
    gt["part_abnormal"] = (gt[["springback_deg_z", "collapse_min_mm_z"]].abs() > C.GT_K_SIGMA).any(axis=1)
    return gt


def category(row) -> str:
    if row.finding_class == "process_fault":
        return "bestätigt" if row.part_abnormal else "Prozessabweichung ohne Geometriewirkung"
    if row.finding_class == "sensor_fault":
        return "Sensorbefund bei gutem Teil" if not row.part_abnormal else "Sensorbefund bei auffälligem Teil"
    if row.part_abnormal:
        return "Geometrie auffällig ohne Prozessbefund"
    return "unauffällig"


def main() -> None:
    fnd = pd.read_csv(C.FINDINGS_CSV)
    rs = pd.read_csv(C.RELATION_STATUS_CSV)
    inj = pd.read_csv(C.INJECTION_LOG_CSV)
    gt = ground_truth()
    fnd = fnd.join(gt[["springback_deg", "collapse_min_mm", "springback_deg_z", "collapse_min_mm_z",
                       "part_abnormal"]], on="orig_id")
    fnd["category"] = fnd.apply(category, axis=1)
    real = fnd[~fnd["is_injected"] & ~fnd["is_learn"]]
    n_learn = int(fnd["is_learn"].sum())
    md = ["# Selbstprüfung (step6)", "",
          f"Lern-/Testteilung: je Konfiguration lernen die ersten {C.N_LEARN} Versuche ({n_learn} Lern-, "
          f"{len(real)} reale Testzyklen). Gains, Referenzen und Skalen stammen nur aus dem Lernteil; alle Kennzahlen "
          f"unten gelten nur für den Testteil. Die Teilung verhindert Zahlen-Leck, nicht Vorwissen. "
          f"Ground Truth (Geometrie) aus allen Originalen.", ""]

    md += ["## Vorab festgelegte Erwartungen: Exp 149 / 153", "| Zyklus | erwartet | erhalten | Geometrie auffällig | Ergebnis |",
           "|---|---|---|---|---|"]
    checks = {}
    for cid, exp in C.EXPECTED_REAL.items():
        r = fnd.set_index("cycle_id").loc[cid]
        ok = (r.finding == exp) and bool(r.part_abnormal)
        checks[cid] = ok
        md.append(f"| {cid} | {exp} | {r.finding} | {bool(r.part_abnormal)} (z Rückf. {r.springback_deg_z:+.1f}, "
                  f"Einfall {r.collapse_min_mm_z:+.1f}) | {'PASS' if ok else 'ABWEICHUNG'} |")

    no54 = real[~real["cycle_id"].isin(C.GROUP_54)]
    share_quiet = no54["finding_class"].isin(["not_flagged", "no_finding"]).mean()
    md += ["", "## Reale Testzyklen (ohne Kopien)",
           f"- Befundklassen: {real['finding_class'].value_counts().to_dict()}",
           f"- Anteil „nicht auffällig“ oder „kein Befund“: {share_quiet:.0%} (ohne 54er-Gruppe; Erwartung: große Mehrheit)",
           f"- Kategorien Geometrie-Abgleich: {real['category'].value_counts().to_dict()}"]
    viol = rs[(rs["status"] == "Violated") & ~rs["is_injected"] & ~rs["is_learn"]]
    excluded = sorted(set(viol.loc[~viol["flagged_for_reasoning"].astype(bool), "cycle_id"]))
    md.append(f"- Vom Vorfilter ausgeschlossen OBWOHL eine Relation verletzt ist: {len(excluded)} "
              f"({', '.join(excluded[:15])}{' …' if len(excluded) > 15 else ''}). Hinweis: Detektor und Status nutzen "
              f"dieselben Merkmale/Skalen – die Zahl erfasst daher konstruktionsbedingt nur nicht bewertbare Zyklen.")

    g54 = real[real["cycle_id"].isin(C.GROUP_54)]
    md += ["", "## 54er-Gruppe (Exp 2–56) – berichtet, nicht bewertet",
           f"- Befundklassen: {g54['finding_class'].value_counts().to_dict()}",
           f"- Befunde der markierten Zyklen: {g54.loc[g54.finding_class != 'not_flagged', 'finding'].value_counts().to_dict()}"]

    md += ["", "## Injizierte Fehler (Einzelkopien)", "| Kopie | Fehler | markiert | verletzt (gemessen) | Muster wie erwartet | "
           "Befund | erwartet | Original unauffällig |", "|---|---|---|---|---|---|---|---|"]
    fi = fnd.set_index("cycle_id")
    single = inj[~inj["injection_id"].isin(C.DRIFT_COPIES)]
    for cid, parts in single.groupby("cycle_id", sort=False):
        r = parts.iloc[0]
        faults = "; ".join(f"{p.fault_type} {p.channel} {p.magnitude:+g} {p.unit}" for p in parts.itertuples())
        f = fi.loc[cid]
        viol_txt = f.violated if isinstance(f.violated, str) else ""
        measured = {part.split(" (")[0] for part in viol_txt.split(", ") if part}
        exp_pat = C.INJECTION_EXPECTED_VIOLATED.get(r.injection_id)
        pat_ok = "–" if exp_pat is None else ("ja" if measured == exp_pat else f"nein (erwartet {sorted(exp_pat)})")
        orig_quiet = fi.loc[r.orig_id, "finding_class"] in ("not_flagged", "no_finding")
        if exp_pat == set():
            pat_ok = "ja" if not measured else "nein (keine Verletzung erwartet)"
        md.append(f"| {cid} | {faults} | {bool(f.flagged_for_reasoning)} | "
                  f"{', '.join(sorted(measured)) or '–'} | {pat_ok} | {f.finding} | {r.expected_finding} | {orig_quiet} |")

    series_ok = {}
    st = rs.set_index(["cycle_id", "relation"])
    for sid, s in C.DRIFT_SERIES.items():
        ids = [f"{s['origs'][k]}_{i}" for i, (sr, k) in C.DRIFT_COPIES.items() if sr == sid]
        rels = list(s["first_violated"])
        md += ["", f"## Driftserie {sid} ({s['channel']}, {s['delta_per_cycle']:+g} kN je Zyklus, Gain {s['gain']:g}; "
                   f"Kopien von {s['origs'][0]}–{s['origs'][-1]})",
               "| k | Kopie | " + " | ".join(f"{x} q" for x in rels) + " | Befund |", "|---" * (len(rels) + 3) + "|"]
        first = {}
        for k, cid in enumerate(ids):
            cells = []
            for rel in rels:
                q, status = st.loc[(cid, rel), ["ratio", "status"]]
                cells.append(f"{q:.2f} {'✗' if status == 'Violated' else '~' if status == 'Borderline' else ''}")
                if status == "Violated":
                    first.setdefault(rel, k)
            md.append(f"| {k} | {cid} | " + " | ".join(cells) + f" | {fi.loc[cid, 'finding']} |")
        k_det = min(first.values()) if first else None
        timing_ok = all(rel in first and abs(first[rel] - k_exp) <= C.DRIFT_FIRST_TOL
                        for rel, k_exp in s["first_violated"].items())
        stable = k_det is not None and all(fi.loc[c, "finding"] == s["finding"] for c in ids[k_det:])
        series_ok[sid] = timing_ok and stable
        z5 = [st.loc[(c, "Z5_MandrelSensor"), "residual"] for c in ids]
        rate = np.polyfit(range(len(ids)), z5, 1)[0]
        md += [f"- erste Verletzung gemessen {first} · erwartet {s['first_violated']} (±{C.DRIFT_FIRST_TOL})",
               f"- Befund ab Kopie {k_det} stabil {s['finding']}: {stable}",
               f"- geschätzte Driftrate aus Z5 (nur berichtet): {rate:+.3f} kN je Zyklus (injiziert {s['delta_per_cycle']:+g})",
               f"- **Ergebnis: {'PASS' if series_ok[sid] else 'ABWEICHUNG'}**"]

    lim = rs[~rs["is_learn"]].groupby("relation")["tolerance"].median() * C.STATUS_BORDER_HIGH
    md += ["", f"## Nachweisgrenzen je Relation (verletzt ab |Residuum| > {C.STATUS_BORDER_HIGH:g} × Toleranz, "
               f"SCALE_METHOD={C.SCALE_METHOD})",
           "| Relation | verletzt ab |", "|---|---|"]
    md += [f"| {rel} | {v:.4g} {unit_of(C.RELATION_FEATURES.get(rel, ''))} |" for rel, v in lim.items() if rel != "Z3"]
    md += ["| Z3 | deklariert: Collet-Faktor 0,04 · Rückzug 2° · Boost-Hub 2 mm |",
           "", "Hinweis: Die Toleranz ist das 99-%-Quantil der Abweichungen im Lernteil (≈1 % Fehlalarm je Merkmal), keine "
               "physikalische Toleranz. Sie stammt aus wenigen Hundert Werten und hängt an deren Extremwerten."]

    md += ["", f"Parameter: GT_K_SIGMA={C.GT_K_SIGMA}, DETECTOR_THRESHOLD={C.DETECTOR_THRESHOLD}, "
           f"TOL_FACTOR={C.TOL_FACTOR}, SCALE_METHOD={C.SCALE_METHOD}"]
    C.SELFCHECK_REPORT_MD.write_text("\n".join(md) + "\n", encoding="utf-8")
    cols = ["cycle_id", "orig_id", "is_injected", "is_learn", "finding_class", "finding", "springback_deg", "collapse_min_mm",
            "springback_deg_z", "collapse_min_mm_z", "part_abnormal", "category"]
    fnd[cols].to_csv(C.SELFCHECK_CSV, index=False)
    print("\n".join(md))
    log_run("step6_selfcheck", [C.FINDINGS_CSV, C.RELATION_STATUS_CSV, C.INJECTION_LOG_CSV, C.SRC_GEOMETRY_CSV],
            [C.SELFCHECK_REPORT_MD, C.SELFCHECK_CSV],
            {"Exp 149/153": {k: "PASS" if v else "ABWEICHUNG" for k, v in checks.items()},
             "Driftserien": {k: "PASS" if v else "ABWEICHUNG" for k, v in series_ok.items()},
             "Anteil ruhig (Test, ohne 54er)": f"{share_quiet:.0%}", "ausgeschlossen trotz Verletzung": len(excluded),
             "Bauteile auffällig (GT)": int(gt["part_abnormal"].sum())},
            {"GT_K_SIGMA": C.GT_K_SIGMA})


if __name__ == "__main__":
    main()
