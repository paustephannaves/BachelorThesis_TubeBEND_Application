import csv

import pandas as pd

import config as C
from common import log_run, reset_run_log


def _cell(v):
    if v == "":
        return None
    try:
        return int(v)
    except ValueError:
        pass
    try:
        return float(v)
    except ValueError:
        return v


def main() -> None:
    reset_run_log()
    print(f"Lese {C.SRC_TIMESERIES_CSV.name} …", flush=True)
    f = open(C.SRC_TIMESERIES_CSV, newline="", encoding="utf-8")
    rows = (tuple(_cell(v) for v in r) for r in csv.reader(f))
    head_group, head_exp = next(rows), next(rows)

    col_of = {}
    group = None
    for j, (g, e) in enumerate(zip(head_group, head_exp)):
        if j == 0:
            continue
        if g:
            group = g
        if group in C.CHANNEL_MAP:
            col_of[(C.CHANNEL_MAP[group], e)] = j
    exps = sorted({e for (_, e) in col_of}, key=lambda s: int(s.split("_")[1]))
    missing = set(C.CHANNEL_MAP.values()) - {k for (k, _) in col_of}
    if missing:
        raise SystemExit(f"Kanäle nicht in der Zeitreihen-CSV gefunden: {missing}")

    records = {e: [] for e in exps}
    for r in rows:
        t = r[0]
        for e in exps:
            vals = {ch: r[col_of[(ch, e)]] for ch in C.CHANNEL_MAP.values()}
            if any(v is not None for v in vals.values()):
                records[e].append({"time_s": t, **vals})
    f.close()

    frames = []
    for e in exps:
        df = pd.DataFrame(records[e])
        df.insert(0, "cycle_id", e)
        df.insert(1, "orig_id", e)
        df.insert(2, "is_injected", False)
        df.insert(3, "injection_id", "")
        frames.append(df)
    out = pd.concat(frames, ignore_index=True)
    C.DATA_DIR.mkdir(exist_ok=True)
    out.to_csv(C.TIMESERIES_USED_CSV, index=False)

    no_machine = out.groupby("cycle_id")["bend_angle_deg"].apply(lambda s: s.notna().sum() == 0)
    log_run("step0_select_channels", [C.SRC_TIMESERIES_CSV], [C.TIMESERIES_USED_CSV],
            {"Versuche": len(exps), "Zeilen": len(out), "Kanäle": len(C.CHANNEL_MAP),
             "Versuche ohne Maschinendaten": ", ".join(no_machine[no_machine].index)},
            {})


if __name__ == "__main__":
    main()
