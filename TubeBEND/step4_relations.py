import numpy as np
import pandas as pd
from owlready2 import World

import config as C
from common import STATUS_RULE_TEXT, log_run, status_from_ratio

def channels_from_ontology() -> dict[str, str]:
    w = World()
    onto = w.get_ontology(C.ONTOLOGY_FILE.as_uri()).load()
    rel_ch: dict[str, list[str]] = {}
    for ch in onto.Channel.instances():
        for r in list(ch.participatesIn) + list(ch.participatesInProcessSensitive):
            rel_ch.setdefault(r.name, []).append(ch.name)
    missing = [r.name for r in onto.Relation.instances() if r.name not in rel_ch]
    if missing:
        raise SystemExit(f"Relationen ohne Kanal im Graphen: {missing}")
    return {r: ", ".join(sorted(v)) for r, v in rel_ch.items()}


def main() -> None:
    if not C.ONTOLOGY_FILE.exists():
        raise SystemExit("Ontologie fehlt – zuerst build_ontology.py ausführen.")
    det = pd.read_csv(C.DETECTION_CSV)
    rel_channels = channels_from_ontology()
    cycles = det.drop_duplicates("cycle_id").set_index("cycle_id")
    rows = []
    for rel, fname in C.RELATION_FEATURES.items():
        for r in det[det["feature"] == fname].itertuples():
            tol = C.TOL_FACTOR * r.scale
            res = r.value - r.reference
            q = abs(res) / tol if r.n_ref >= C.MIN_OTHERS_FOR_REFERENCE else np.nan
            rows.append({"cycle_id": r.cycle_id, "relation": rel, "feature": fname, "value": r.value,
                         "reference": r.reference, "residual": res, "tolerance": tol, "ratio": q,
                         "status": status_from_ratio(q), "detail": ""})
    z3 = det[det["feature"].isin([m for m, _, _ in C.Z3_PARTS])]
    for cid, g in z3.groupby("cycle_id", sort=False):
        g = g.assign(q=(g["value"] - g["reference"]).abs() / g["scale"])
        worst = g.loc[g["q"].idxmax()] if g["q"].notna().any() else g.iloc[0]
        rows.append({"cycle_id": cid, "relation": "Z3", "feature": worst["feature"], "value": worst["value"],
                     "reference": worst["reference"], "residual": worst["value"] - worst["reference"],
                     "tolerance": worst["scale"], "ratio": worst["q"], "status": status_from_ratio(worst["q"]),
                     "detail": "; ".join(f"{x.feature}: {x.value:.4g} vs Soll {x.reference:.4g} "
                                         f"(Δ {x.value - x.reference:+.3g}, Tol {x.scale:g})" for x in g.itertuples())})
    for rel, (fname, _, _) in C.DECLARED_FEATURES.items():
        for r in det[det["feature"] == fname].itertuples():
            q = abs(r.value - r.reference) / r.scale
            rows.append({"cycle_id": r.cycle_id, "relation": rel, "feature": fname, "value": r.value,
                         "reference": r.reference, "residual": r.value - r.reference, "tolerance": r.scale,
                         "ratio": q, "status": status_from_ratio(q), "detail": ""})
    rs = pd.DataFrame(rows)
    rs["orig_id"] = rs["cycle_id"].map(cycles["orig_id"])
    rs["is_injected"] = rs["cycle_id"].map(cycles["is_injected"])
    rs["is_learn"] = rs["cycle_id"].map(cycles["is_learn"])
    rs["flagged_for_reasoning"] = rs["cycle_id"].map(cycles["flagged_for_reasoning"])
    rs["channels"] = rs["relation"].map(rel_channels)
    order = ["cycle_id", "orig_id", "is_injected", "is_learn", "flagged_for_reasoning", "relation", "feature", "value",
             "reference", "residual", "tolerance", "ratio", "status", "channels", "detail"]
    rs["_n"] = rs["cycle_id"].str.split("_").str[1].astype(int)
    rs = rs.sort_values(["_n", "cycle_id", "relation"])[order]
    rs.to_csv(C.RELATION_STATUS_CSV, index=False)

    test = rs[~rs["is_learn"]]
    viol = test[test["status"] == "Violated"]
    excluded = viol.loc[~viol["flagged_for_reasoning"].astype(bool), "cycle_id"].unique()
    log_run("step4_relations", [C.DETECTION_CSV, C.ONTOLOGY_FILE], [C.RELATION_STATUS_CSV],
            {"Statusverteilung (Testteil)": test["status"].value_counts().to_dict(),
             "Verletzungen je Relation": viol["relation"].value_counts().to_dict(),
             "Zyklen mit ≥1 Verletzung": viol["cycle_id"].nunique(),
             "vom Vorfilter ausgeschlossen OBWOHL verletzt": f"{len(excluded)} ({', '.join(excluded[:10])}{' …' if len(excluded) > 10 else ''})"},
            {"TOL_FACTOR": C.TOL_FACTOR, "Status": STATUS_RULE_TEXT, "SCALE_METHOD": C.SCALE_METHOD,
             **C.STEP4_LOG_PARAMS})


if __name__ == "__main__":
    main()
