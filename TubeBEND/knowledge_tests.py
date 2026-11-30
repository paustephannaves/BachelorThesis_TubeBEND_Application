import sys
from pathlib import Path
import pandas as pd
from owlready2 import World
import config as C
from step5_reason import diagnose

app = sys.argv[1]
rs = pd.read_csv(C.RELATION_STATUS_CSV)
base = pd.read_csv(C.FINDINGS_CSV).set_index("cycle_id")
det = pd.read_csv(C.DETECTION_CSV).drop_duplicates("cycle_id").set_index("cycle_id")

if app == "tb":
    groups = {"redundancy (Z1, Z2)": r"^Z[12]$", "rest window (Z5)": r"^Z5_", "configuration band (Z7)": r"^Z7_",
              "control set values (Z3)": r"^Z3$"}
    expected = dict(C.EXPECTED_REAL)
    for inj in C.INJECTIONS:
        if inj[7].startswith(("SensorFault", "ProcessFault", "Undecidable", "UnknownCause")):
            expected[f"{inj[1]}_{inj[0]}"] = inj[7]
    for cid, (sid, k) in C.DRIFT_COPIES.items():
        if k >= 1:
            expected[f"{C.DRIFT_SERIES[sid]['origs'][k]}_{cid}"] = "SensorFault(MandrelSensor)"
    real_test = lambda f: (~f.is_injected) & (~f.is_learn) & (~f.orig_id.isin(C.GROUP_54))
elif app == "press":
    groups = {"redundancy (Z1, Z2)": r"^Z[12]$", "rest window (Z5)": r"^Z5_", "configuration band (Z7)": r"^Z7_"}
    expected = {f"{inj[1]}_{inj[0]}": inj[7] for inj in C.INJECTIONS if inj[7] != "nicht auffällig"}
    real_test = lambda f: (~f.is_injected) & (~f.is_learn)
else:
    groups = {"redundancy (Z1)": r"^Z1_", "rest window (Z5)": r"^Z5_", "configuration band (Z7)": r"^Z7_"}
    expected = dict(C.EXPECTED_REAL)
    for inj in C.INJECTIONS:
        expected[f"{inj[1]}_{inj[0]}"] = inj[7]
    real_test = lambda f: (~f.is_injected) & (~f.is_learn) & (~f.index.str.match(r"Run_10\d$"))

reason = det["reason"].astype(str)
eligible = ~det["is_learn"] & ~reason.str.startswith("nicht bewertbar")


def run_variant(drop_re=None, kb=C.ONTOLOGY_FILE):
    out = {}
    for cid, g in rs.groupby("cycle_id", sort=False):
        if not eligible.get(cid, False):
            out[cid] = "not_selected"; continue
        if drop_re:
            g = g[~g["relation"].str.contains(drop_re)]
        selected = (g["ratio"] > C.DETECTOR_THRESHOLD).any()
        if not selected:
            out[cid] = ("not_selected", "not selected"); continue
        res = diagnose(dict(zip(g["relation"], g["status"])), kb_path=kb)
        out[cid] = (res["finding_class"], res["finding"])
    return out


w = World(); onto = w.get_ontology(C.ONTOLOGY_FILE.as_uri()).load()
for c in onto.Cause.instances():
    c.mustViolate = []
kb_nomust = Path("data/kb_without_must.owl"); onto.save(file=str(kb_nomust), format="rdfxml")

variants = {"full knowledge": run_variant()}
for name, rx in groups.items():
    variants[f"without {name}"] = run_variant(rx)
variants["without must violate"] = run_variant(kb=kb_nomust.resolve())

full = variants["full knowledge"]
mism = [c for c, v in full.items() if v != "not_selected" and v[1] != base.loc[c, "finding"]
        and not (v[0] == "not_selected" and base.loc[c, "finding_class"] == "not_flagged")]
print("Abweichungen Vollvariante vs. findings.csv:", mism)

rows, flips = [], []
f = base.copy()
mask = real_test(f)
for vname, res in variants.items():
    cls = {c: (v if isinstance(v, str) else v[0]) for c, v in res.items()}
    fin = {c: (v if isinstance(v, str) else v[1]) for c, v in res.items()}
    ok = sum(fin.get(c) == e for c, e in expected.items())
    dist = pd.Series({c: cls[c] for c in f.index[mask] if c in cls}).value_counts().to_dict()
    rows.append({"variant": vname, "validation cases as expected": f"{ok}/{len(expected)}", **dist})
    for c, e in expected.items():
        if fin.get(c) != e and variants["full knowledge"][c][1] == e:
            flips.append({"variant": vname, "case": c, "expected": e, "result": fin.get(c)})
tab = pd.DataFrame(rows).fillna(0)
print(tab.to_string(index=False))
tab.to_csv(f"data/knowledge_tests_summary_{app}.csv", index=False)
pd.DataFrame(flips).to_csv(f"data/knowledge_tests_flips_{app}.csv", index=False)
print(pd.DataFrame(flips).to_string(index=False))

per = pd.DataFrame({v: {c: (r if isinstance(r, str) else r[1]) for c, r in res.items()} for v, res in variants.items()})
per.to_csv(f"data/knowledge_tests_per_run_{app}.csv")
