import tempfile
from pathlib import Path

import owlready2
from owlready2 import World, destroy_entity, sync_reasoner_hermit

import config as C
from build_ontology import RELATIONS, build, close_world
from step5_reason import diagnose

ALL = list(RELATIONS)


def pattern(violated=(), borderline=()) -> dict:
    return {r: "Violated" if r in violated else "Borderline" if r in borderline else "Satisfied" for r in ALL}


CASES = [
    ("Offset Dorn-Sensor", pattern(["Z1", "Z5_MandrelSensor", "Z7_FD_DAQ"]), "SensorFault(MandrelSensor)"),
    ("Offset Dorn-Last", pattern(["Z1", "Z5_MandrelLoad", "Z7_FD_SPS"]), "SensorFault(MandrelLoad)"),
    ("Gain Dorn-Sensor klein", pattern(["Z1"]), "Undecidable{S_MandrelLoad, S_MandrelSensor}"),
    ("Stuck L1", pattern(["Z5_PressureDieLateral1", "Z2"]), "SensorFault(PressureDieLateral1)"),
    ("Einstellabweichung (wie Exp 149)", pattern(["Z3", "Z7_FD_SPS", "Z7_FG_DAQ", "Z7_FG_SPS"]),
     "ProcessFault(P_KinematicSetup)"),
    ("Reale Dornkraftänderung", pattern(["Z7_FD_DAQ", "Z7_FD_SPS"]), "ProcessFault(P_MandrelForce)"),
    ("Dornkraft nur in einer Kette", pattern(["Z7_FD_DAQ"]), "SensorFault(MandrelSensor)"),
    ("Muster wie 54er-Gruppe", pattern(["Z2", "Z7_FG_DAQ", "Z7_FG_SPS"]), "UnknownCause"),
    ("Positionsgeber-Offset", pattern(["Z3"]), "Undecidable{P_KinematicSetup, S_PositionEncoders}"),
    ("Alles erfüllt", pattern(), "NoFinding"),
    ("Drift früh: nur Nullpunkt", pattern(["Z5_MandrelSensor"], ["Z7_FD_DAQ", "Z1"]), "SensorFault(MandrelSensor)"),
    ("Drift mittel: Nullpunkt + Niveau", pattern(["Z5_MandrelSensor", "Z7_FD_DAQ"], ["Z1"]),
     "SensorFault(MandrelSensor)"),
    ("Mix zwei Ketten (T5)", pattern(["Z1", "Z5_MandrelSensor", "Z7_FD_DAQ", "Z2", "Z5_PressureDieLateral1",
                                      "Z7_FG_DAQ"]), "UnknownCause"),
]


def _modified_kb(modify) -> Path:
    if C.JAVA_EXE:
        owlready2.JAVA_EXE = C.JAVA_EXE
    w = World()
    onto = w.get_ontology(C.ONTOLOGY_FILE.as_uri()).load()
    with onto:
        modify(onto)
    close_world(onto, w)
    path = Path(tempfile.mkdtemp()) / "kb_modified.owl"
    onto.save(file=str(path), format="rdfxml")
    return path


def test_cases():
    for name, pat, expected in CASES:
        got = diagnose(pat)["finding"]
        assert got == expected, f"{name}: erwartet {expected}, erhalten {got}"


def test_removal_changes_diagnosis():
    pat = pattern(["Z7_FD_DAQ", "Z7_FD_SPS"])
    before = diagnose(pat)["finding"]
    kb = _modified_kb(lambda onto: destroy_entity(onto.Z7_FD_SPS))
    after = diagnose(pat, kb)["finding"]
    assert before == "ProcessFault(P_MandrelForce)"
    assert after != before, "Wegnahme hat die Diagnose nicht verändert"


def test_adding_mustviolate_changes_diagnosis():
    pat = pattern(["Z7_FD_DAQ"])
    with_must = diagnose(pat)["finding"]
    kb = _modified_kb(lambda onto: setattr(onto.P_MandrelForce, "mustViolate", []))
    without_must = diagnose(pat, kb)["finding"]
    assert with_must == "SensorFault(MandrelSensor)"
    assert without_must == "Undecidable{P_MandrelForce, S_MandrelSensor}"


def test_edge_removal_changes_diagnosis():
    pat = pattern(["Z1", "Z5_MandrelLoad", "Z7_FD_SPS"])
    kb = _modified_kb(lambda onto: onto.MandrelLoad.participatesInProcessSensitive.remove(onto.Z7_FD_SPS))
    assert diagnose(pat)["finding"] == "SensorFault(MandrelLoad)"
    assert diagnose(pat, kb)["finding"] == "UnknownCause"


def test_chains_equal_swrl_mirror():
    if C.JAVA_EXE:
        owlready2.JAVA_EXE = C.JAVA_EXE
    w_swrl = World(); onto_swrl = build(w_swrl); swrl = close_world(onto_swrl, w_swrl)
    w_chain = World(); onto_chain = build(w_chain)
    for rule in list(onto_chain.rules()):
        if "mayViolate" in str(rule):
            destroy_entity(rule)
    sync_reasoner_hermit(w_chain, infer_property_values=True, debug=0)
    chain = {c.name: sorted(r.name for r in c.mayViolate) for c in onto_chain.Cause.instances()}
    assert chain == swrl, f"Ketten {chain} ≠ SWRL {swrl}"


if __name__ == "__main__":
    ok = True
    for name, pat, expected in CASES:
        got = diagnose(pat)["finding"]
        print(f"{'GRÜN' if got == expected else 'ROT '}  {name:34s} erwartet {expected:48s} erhalten {got}")
        ok &= got == expected
    for t in (test_removal_changes_diagnosis, test_adding_mustviolate_changes_diagnosis,
              test_edge_removal_changes_diagnosis, test_chains_equal_swrl_mirror):
        try:
            t(); print(f"GRÜN  {t.__name__}")
        except Exception as e:
            ok = False; print(f"ROT   {t.__name__}: {e}")
    print("ALLE GRÜN" if ok else "FEHLER")
