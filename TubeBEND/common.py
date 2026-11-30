from __future__ import annotations

import datetime as dt
from pathlib import Path

import numpy as np
import pandas as pd

import config as C


def read_setups() -> pd.DataFrame:
    raw = pd.read_csv(C.SRC_SETUPS_CSV, sep=";", decimal=",", index_col=0)
    df = raw.drop(columns=["Bedeutung", "Einheit"]).T
    for p in C.CONFIG_PARAMS:
        df[p] = pd.to_numeric(df[p].astype(str).str.replace(",", "."), errors="raise")
    df.index.name = "orig_id"
    return df


def config_key(row: pd.Series) -> str:
    cb, pdd, pdb, mr = (row[p] for p in C.CONFIG_PARAMS)
    return f"CB{cb}_PD{pdd}_PB{pdb}_MR{mr}"


def learn_mask(df: pd.DataFrame) -> pd.Series:
    nr = df["orig_id"].str.split("_").str[1].astype(int)
    rank = nr.where(~df["is_injected"]).groupby(df["config"]).rank()
    if C.LEARN_RULE == "first":
        return ~df["is_injected"] & (rank <= C.N_LEARN)
    if C.LEARN_RULE == "spread":
        n_runs = rank.groupby(df["config"]).transform("count").fillna(0)
        pos = [np.floor(np.linspace(0, n - 1, C.N_LEARN) + 0.5) for n in n_runs]
        return ~df["is_injected"] & pd.Series([r - 1 in p for r, p in zip(rank, pos)], index=df.index)
    raise ValueError(f"unbekannte LEARN_RULE {C.LEARN_RULE}")


def pooled_scale(dev_pool: np.ndarray) -> float:
    if len(dev_pool) == 0:
        return np.nan
    if C.SCALE_METHOD == "tukey_iqr":
        q1, q3 = np.quantile(dev_pool, [0.25, 0.75])
        return C.TUKEY_INNER * float(q3 - q1)
    if C.SCALE_METHOD == "q99":
        return float(np.quantile(np.abs(dev_pool), C.SCALE_QUANTILE))
    if C.SCALE_METHOD == "mad":
        return C.MAD_K * mad_sigma(dev_pool)
    raise ValueError(f"unbekannte SCALE_METHOD {C.SCALE_METHOD}")


def mad_sigma(x: np.ndarray) -> float:
    return C.MAD_TO_SIGMA * float(np.median(np.abs(x - np.median(x)))) if len(x) else np.nan


def loo_reference(values: pd.Series, config: pd.Series, orig_id: pd.Series,
                  is_reference: pd.Series) -> pd.DataFrame:
    clean = is_reference
    ref = pd.Series(np.nan, index=values.index)
    n_ref = pd.Series(0, index=values.index)
    for idx in values.index:
        others = clean & (config == config[idx]) & (orig_id != orig_id[idx]) & values.notna()
        n_ref[idx] = int(others.sum())
        if n_ref[idx] >= C.MIN_OTHERS_FOR_REFERENCE:
            ref[idx] = values[others].median()
    dev = values - ref
    usable = clean & dev.notna()
    scale = pd.Series(np.nan, index=values.index)
    sigma = pd.Series(np.nan, index=values.index)
    for idx in values.index:
        pool = dev[usable & (orig_id != orig_id[idx])].to_numpy()
        scale[idx] = pooled_scale(pool)
        sigma[idx] = mad_sigma(pool)
    return pd.DataFrame({"reference": ref, "n_ref": n_ref, "scale": scale, "z_norm": dev / scale,
                         "sigma_mad": sigma, "z_mad": dev / sigma})


STATUS_RULE_TEXT = (f"q ≤ {C.STATUS_BORDER_LOW:g} Satisfied · {C.STATUS_BORDER_LOW:g} < q ≤ {C.STATUS_BORDER_HIGH:g} "
                    f"Borderline · q > {C.STATUS_BORDER_HIGH:g} Violated")


def status_from_ratio(q: float) -> str:
    if q is None or np.isnan(q):
        return "NoReference"
    if q <= C.STATUS_BORDER_LOW:
        return "Satisfied"
    if q <= C.STATUS_BORDER_HIGH:
        return "Borderline"
    return "Violated"


def log_run(step: str, inputs: list[Path], outputs: list[Path], metrics: dict, params: dict) -> None:
    def describe(p: Path) -> str:
        if not p.exists():
            return f"{p.name} (fehlt)"
        st = p.stat()
        return f"{p.name} ({st.st_size / 1e6:.2f} MB, {dt.datetime.fromtimestamp(st.st_mtime):%Y-%m-%d %H:%M:%S})"
    rid = run_id()
    started = dt.datetime.strptime(rid, "%Y%m%d-%H%M%S") if rid != "unbekannt" else None
    late = started is not None and (dt.datetime.now() - started).total_seconds() > 3600
    lines = [f"## {step}  ({dt.datetime.now():%Y-%m-%d %H:%M:%S}, Lauf {rid}{', Nachlauf (> 1 h nach step0)' if late else ''})",
             "- Eingaben: " + (", ".join(describe(p) for p in inputs) or "keine (nur Fachwissen im Skript)"),
             "- Ausgaben: " + ", ".join(describe(p) for p in outputs)]
    lines += [f"- {k}: {v}" for k, v in metrics.items()]
    if params:
        lines.append("- Parameter: " + ", ".join(f"{k}={v}" for k, v in params.items()))
    text = "\n".join(lines) + "\n\n"
    C.DATA_DIR.mkdir(exist_ok=True)
    with open(C.RUN_LOG_MD, "a", encoding="utf-8") as f:
        f.write(text)
    print(text)


def run_id() -> str:
    try:
        return C.RUN_LOG_MD.read_text(encoding="utf-8").splitlines()[0].split("Lauf ")[-1]
    except (FileNotFoundError, IndexError):
        return "unbekannt"


def reset_run_log() -> None:
    C.DATA_DIR.mkdir(exist_ok=True)
    C.RUN_LOG_MD.write_text(f"# Lauf-Protokoll – Lauf {dt.datetime.now():%Y%m%d-%H%M%S}\n"
                            "(wird bei jedem Neulauf von step0 neu geschrieben; Reihenfolge siehe README)\n\n",
                            encoding="utf-8")
