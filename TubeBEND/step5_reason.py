from __future__ import annotations

import time
from pathlib import Path

import owlready2
import pandas as pd
from owlready2 import World, sync_reasoner_hermit, sync_reasoner_pellet

import config as C
from common import log_run

if C.JAVA_EXE:
    owlready2.JAVA_EXE = C.JAVA_EXE

STATUS_CLASSES = ("Satisfied", "Borderline", "Violated")


def label(entity) -> str:
    return entity.label[0] if entity.label else entity.name


def diagnose(status: dict[str, str], kb_path: Path = C.ONTOLOGY_FILE) -> dict:
    world = World()
    onto = world.get_ontology(Path(kb_path).as_uri()).load()
    with onto:
        for rel_name, st in status.items():
            rel = onto[rel_name]
            if rel is None:
                continue
            if st in STATUS_CLASSES:
                rel.is_a.append(onto[st])
    t0 = time.perf_counter()
    reasoner = sync_reasoner_pellet if C.REASONER == "pellet" else sync_reasoner_hermit
    reasoner(world, infer_property_values=True, debug=0)
    seconds = time.perf_counter() - t0

    causes = list(onto.Cause.instances())
    violated = sorted(r.name for r in onto.Violated.instances())
    remaining = [c for c in causes if not c.refutedBy]
    if not violated:
        cls, finding = "no_finding", "NoFinding"
    elif len(remaining) == 1:
        c = remaining[0]
        kind = "SensorFault" if onto.SensorCause in c.is_a else "ProcessFault"
        cls = "sensor_fault" if kind == "SensorFault" else "process_fault"
        target = c.affectsChannel[0].name if kind == "SensorFault" else c.name
        finding = f"{kind}({target})"
    elif len(remaining) >= 2:
        cls, finding = "undecidable", "Undecidable{" + ", ".join(sorted(x.name for x in remaining)) + "}"
    else:
        cls, finding = "unknown_cause", "UnknownCause"

    refuted_txt, lines = [], []
    for c in sorted(causes, key=lambda x: x.name):
        for r in c.refutedBy:
            rule = "W1" if r in c.cannotViolate else "W2"
            refuted_txt.append(f"{c.name}←{r.name}[{rule}]")
    if violated:
        lines.append("Verletzt: " + ", ".join(f"{r} ({label(onto[r])})" for r in violated) + ".")
    for c in sorted(causes, key=lambda x: x.name):
        if c.refutedBy:
            reasons = []
            for r in c.refutedBy:
                if r in c.cannotViolate:
                    reasons.append(f"{r.name} ist verletzt, kann von dieser Ursache aber nicht verletzt werden (W1)")
                else:
                    reasons.append(f"{r.name} ist erfüllt, obwohl es eine Pflichtwirkung ist (W2)")
            lines.append(f"Widerlegt: {label(c)} – " + "; ".join(reasons) + ".")
    for c in remaining:
        expl = sorted(r.name for r in c.mayViolate if r.name in violated)
        lines.append(f"Verbleibt: {label(c)} – erklärt {', '.join(expl) or 'keine Verletzung'}.")
    return {"finding_class": cls, "finding": finding,
            "candidates": ", ".join(sorted(c.name for c in remaining)),
            "refuted": "; ".join(refuted_txt), "explanation": " ".join(lines), "reasoner_seconds": round(seconds, 3)}


def main() -> None:
    rs = pd.read_csv(C.RELATION_STATUS_CSV)
    rows, times = [], []
    for cid, g in rs.groupby("cycle_id", sort=False):
        base = {"cycle_id": cid, "orig_id": g["orig_id"].iloc[0], "is_injected": bool(g["is_injected"].iloc[0]),
                "is_learn": bool(g["is_learn"].iloc[0]),
                "flagged_for_reasoning": bool(g["flagged_for_reasoning"].iloc[0])}
        def listing(st: str, with_q: bool) -> str:
            sub = g[g["status"] == st]
            return ", ".join(f"{r.relation} (q={r.ratio:.2f})" if with_q else r.relation for r in sub.itertuples())
        base.update({"violated": listing("Violated", True), "borderline": listing("Borderline", True),
                     "satisfied": listing("Satisfied", False)})
        if not base["flagged_for_reasoning"]:
            rows.append({**base, "finding_class": "not_flagged",
                         "finding": "Lernteil (nicht bewertet)" if base["is_learn"] else "nicht auffällig"})
            continue
        res = diagnose(dict(zip(g["relation"], g["status"])))
        times.append(res["reasoner_seconds"])
        rows.append({**base, **res})
        print(f"  {cid:18s} {res['finding']}", flush=True)
    out = pd.DataFrame(rows)
    out["_n"] = out["cycle_id"].str.split("_").str[1].astype(int)
    out = out.sort_values(["_n", "cycle_id"]).drop(columns="_n")
    out.to_csv(C.FINDINGS_CSV, index=False)
    log_run("step5_reason", [C.RELATION_STATUS_CSV, C.ONTOLOGY_FILE], [C.FINDINGS_CSV],
            {"Befundklassen": out["finding_class"].value_counts().to_dict(),
             "Reasoner-Läufe": len(times),
             "Laufzeit je Zyklus [s]": f"Mittel {sum(times)/len(times):.2f}, max {max(times):.2f}" if times else "–"},
            {"REASONER": C.REASONER})


if __name__ == "__main__":
    main()
