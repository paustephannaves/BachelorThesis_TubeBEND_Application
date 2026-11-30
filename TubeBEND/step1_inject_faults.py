import pandas as pd

import config as C
from common import log_run


def inject_offset(x: pd.Series, t: pd.Series, magnitude: float, t0: float) -> pd.Series:
    return x.where(t < t0, x + magnitude)


def inject_drift(x: pd.Series, t: pd.Series, magnitude: float, t0: float) -> pd.Series:
    return x.where(t < t0, x + magnitude * (t - t0))


def inject_gain(x: pd.Series, t: pd.Series, magnitude: float, t0: float) -> pd.Series:
    return x.where(t < t0, x * (1 + magnitude))


FAULTS = {"offset": inject_offset, "drift": inject_drift, "gain": inject_gain}
FAULT_ORDER = ["gain", "offset", "drift"]


def main() -> None:
    ts = pd.read_csv(C.TIMESERIES_USED_CSV, dtype={"injection_id": str})
    ts["injection_id"] = ts["injection_id"].fillna("")
    copies, log = [], []
    inj = pd.DataFrame(C.INJECTIONS, columns=["injection_id", "orig_id", "channel", "fault_type", "magnitude", "unit",
                                              "t0_s", "expected_finding"])
    for inj_id, parts in inj.groupby("injection_id", sort=False):
        if parts["orig_id"].nunique() > 1 or parts["expected_finding"].nunique() > 1:
            raise SystemExit(f"{inj_id}: alle Einträge brauchen dasselbe Original und denselben erwarteten Befund")
        orig = parts["orig_id"].iloc[0]
        cyc = ts[ts["cycle_id"] == orig].copy()
        if cyc.empty:
            raise SystemExit(f"{orig} nicht gefunden")
        new_id = f"{orig}_{inj_id}"
        for p in parts.sort_values("fault_type", key=lambda s: s.map(FAULT_ORDER.index)).itertuples():
            before = cyc[p.channel].copy()
            cyc[p.channel] = FAULTS[p.fault_type](cyc[p.channel], cyc["time_s"], p.magnitude, p.t0_s)
            log.append({"injection_id": inj_id, "cycle_id": new_id, "orig_id": orig, "channel": p.channel,
                        "fault_type": p.fault_type, "magnitude": p.magnitude, "unit": p.unit, "t0_s": p.t0_s,
                        "expected_finding": p.expected_finding,
                        "rows_changed": int(((cyc[p.channel] - before).abs() > 0).sum())})
        cyc["cycle_id"] = new_id
        cyc["is_injected"] = True
        cyc["injection_id"] = inj_id
        copies.append(cyc)
    out = pd.concat([ts] + copies, ignore_index=True)
    out.to_csv(C.TIMESERIES_INJECTED_CSV, index=False)
    pd.DataFrame(log).to_csv(C.INJECTION_LOG_CSV, index=False)
    log_run("step1_inject_faults", [C.TIMESERIES_USED_CSV], [C.TIMESERIES_INJECTED_CSV, C.INJECTION_LOG_CSV],
            {"Originalzyklen": ts["cycle_id"].nunique(), "injizierte Kopien": len(copies),
             "Kopien": ", ".join(f"{r['cycle_id']} ({r['fault_type']} {r['channel']} {r['magnitude']:+g} {r['unit']})"
                                 for r in log)},
            {"INJECTIONS": len(C.INJECTIONS)})


if __name__ == "__main__":
    main()
