import owlready2
from owlready2 import (AllDisjoint, FunctionalProperty, Imp, PropertyChain, Thing, World,
                       sync_reasoner_pellet)

import config as C
from knowledge import (ACTUATABLE, CHAINS, CHANNELS, PROCESS_CAUSES, QUANTITIES, RELATIONS, SENSOR_MUST,
                       SOSA_OBSERVES)

if C.JAVA_EXE:
    owlready2.JAVA_EXE = C.JAVA_EXE


def build(world: World):
    sosa = world.get_ontology(C.SOSA_IRI).load()
    onto = world.get_ontology(C.ONTOLOGY_IRI)
    onto.imported_ontologies.append(sosa)
    with onto:
        class Quantity(sosa.ObservableProperty): pass
        class Channel(sosa.Sensor): pass
        class Chain(Thing): pass
        class Relation(Thing): pass
        class Satisfied(Relation): pass
        class Borderline(Relation): pass
        class Violated(Relation): pass
        AllDisjoint([Satisfied, Borderline, Violated])
        class Cause(Thing): pass
        class SensorCause(Cause): pass
        class ProcessCause(Cause): pass

        class measures(Channel >> Quantity): pass
        class measuredBy(Quantity >> Channel): inverse_property = measures
        class inChain(Channel >> Chain, FunctionalProperty): pass
        class participatesIn(Channel >> Relation): pass
        class participatesInProcessSensitive(participatesIn): pass
        class affectsChannel(SensorCause >> Channel): pass
        class affectsQuantity(ProcessCause >> Quantity): pass
        class mayViolate(Cause >> Relation): pass
        class mustViolate(Cause >> Relation): pass
        class cannotViolate(Cause >> Relation): pass
        class refutedBy(Cause >> Relation): pass
        mayViolate.property_chain.append(PropertyChain([affectsChannel, participatesIn]))
        mayViolate.property_chain.append(PropertyChain([affectsQuantity, measuredBy, participatesInProcessSensitive]))

        class Refuted(Cause):
            equivalent_to = [Cause & refutedBy.some(Relation)]

        q = {k: Quantity(k, label=[v]) for k, v in QUANTITIES.items()}
        for k in ACTUATABLE:
            q[k].is_a.append(sosa.ActuatableProperty)
        ch = {k: Chain(k, label=[v]) for k, v in CHAINS.items()}
        chan = {}
        for name, (qty, chain, desc) in CHANNELS.items():
            chan[name] = Channel(name, label=[desc], measures=[q[qty]], inChain=ch[chain])
            if name in SOSA_OBSERVES:
                chan[name].observes = [q[qty]]
        for rname, (desc, channels, sensitive) in RELATIONS.items():
            r = Relation(rname, label=[desc])
            for c in channels:
                (chan[c].participatesInProcessSensitive if sensitive else chan[c].participatesIn).append(r)
        for name in CHANNELS:
            sc = SensorCause(f"S_{name}", label=[f"Messfehler {CHANNELS[name][2]}"], affectsChannel=[chan[name]])
            sc.mustViolate = [onto[m] for m in SENSOR_MUST.get(name, [])]
        for name, (desc, qtys, musts) in PROCESS_CAUSES.items():
            pc = ProcessCause(name, label=[desc], affectsQuantity=[q[x] for x in qtys])
            pc.mustViolate = [onto[m] for m in musts]

        Imp().set_as_rule("affectsChannel(?h, ?c), participatesIn(?c, ?r) -> mayViolate(?h, ?r)")
        Imp().set_as_rule("affectsQuantity(?h, ?q), measures(?c, ?q), participatesInProcessSensitive(?c, ?r)"
                          " -> mayViolate(?h, ?r)")
        Imp().set_as_rule("Violated(?r), cannotViolate(?h, ?r) -> refutedBy(?h, ?r)")
        Imp().set_as_rule("Satisfied(?r), mustViolate(?h, ?r) -> refutedBy(?h, ?r)")
    return onto


def close_world(onto, world: World) -> dict:
    with onto:
        for c in onto.Cause.instances():
            c.cannotViolate = []
            c.mayViolate = []
    sync_reasoner_pellet(world, infer_property_values=True, debug=0)
    stats = {}
    with onto:
        relations = list(onto.Relation.instances())
        for c in onto.Cause.instances():
            may = set(c.mayViolate)
            c.mayViolate = sorted(may, key=lambda r: r.name)
            c.cannotViolate = [r for r in relations if r not in may]
            overlap = set(c.mayViolate) & set(c.cannotViolate)
            if overlap:
                raise SystemExit(f"Generatorfehler: {c.name} hat may- UND cannotViolate für {overlap}")
            stats[c.name] = sorted(r.name for r in may)
    return stats


def main() -> None:
    C.ONTO_DIR.mkdir(exist_ok=True)
    world = World()
    onto = build(world)
    stats = close_world(onto, world)
    onto.save(file=str(C.ONTOLOGY_FILE), format="rdfxml")
    print(f"Ontologie gespeichert: {C.ONTOLOGY_FILE}")
    for cause, rels in stats.items():
        print(f"  {cause:22s} mayViolate: {', '.join(rels)}")
    from common import log_run
    log_run("build_ontology", [], [C.ONTOLOGY_FILE],
            {"Kanäle": len(CHANNELS), "Relationen": len(RELATIONS),
             "Ursachen": len(CHANNELS) + len(PROCESS_CAUSES),
             "mayViolate je Ursache": "; ".join(f"{c}: {len(r)}" for c, r in stats.items())},
            {"Reasoner": "Pellet (Materialisierung)"})


if __name__ == "__main__":
    main()
