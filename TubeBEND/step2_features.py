from __future__ import annotations

import numpy as np
import pandas as pd

import config as C
from common import config_key, learn_mask, log_run, read_setups


def bend_phase(angle: np.ndarray) -> tuple[int, int]:
    below = np.flatnonzero(angle < C.BEND_START_ANGLE_DEG)
    if len(below) == 0:
        return -1, -1
    return int(below[0]), int(np.nanargmin(angle))


def affine_fit(x: np.ndarray, y: np.ndarray) -> tuple[float, float]:
    ok = ~np.isnan(x) & ~np.isnan(y)
    if ok.sum() < 5:
        return np.nan, np.nan
    g, a = np.polyfit(x[ok], y[ok], 1)
    return float(g), float(a)


def cycle_features(cyc: pd.DataFrame, setup: pd.Series) -> tuple[dict, pd.DataFrame | None]:
    t = cyc["time_s"].to_numpy()
    ang = cyc["bend_angle_deg"].to_numpy()
    f: dict = {"has_machine_data": bool(np.isfinite(ang).any())}
    loadfree = t < C.LOADFREE_WINDOW_S
    for ch in C.FORCE_CHANNELS:
        f[f"zero_{ch}"] = float(np.nanmean(cyc.loc[loadfree, ch])) if cyc.loc[loadfree, ch].notna().any() else np.nan
    if not f["has_machine_data"]:
        return f, None
    i0, i1 = bend_phase(ang)
    i_before = i0 - 1 if i0 > 0 else i0
    seg = cyc.iloc[i0:i1 + 1]
    pd_sum = seg["pd_lateral1_kN"] + seg["pd_lateral2_kN"]
    start_angle = ang[i_before]
    travel = float(start_angle - ang[i1])
    f.update({"bend_start_s": t[i0], "bend_end_s": t[i1], "bend_angle_travel_deg": travel})
    f["z1_gain_fit"], f["z1_intercept_fit"] = affine_fit(seg["mandrel_load_pct"].to_numpy(), seg["mandrel_sensor_kN"].to_numpy())
    f["z2_gain_fit"], f["z2_intercept_fit"] = affine_fit(seg["bend_die_lateral_load_pct"].to_numpy(), pd_sum.to_numpy())
    f["level_FD_DAQ_kN"] = float(seg["mandrel_sensor_kN"].mean())
    f["level_FD_SPS_pct"] = float(seg["mandrel_load_pct"].mean())
    f["level_FG_DAQ_kN"] = float(pd_sum.mean())
    f["level_FG_SPS_pct"] = float(seg["bend_die_lateral_load_pct"].mean())
    arc_mm = C.BEND_RADIUS_MM * np.deg2rad(travel)
    coll = cyc["collet_axial_mm"].to_numpy()
    f["collet_factor_meas"] = abs(coll[i1] - coll[i_before]) / arc_mm
    man = cyc["mandrel_axial_mm"].to_numpy()
    moved = np.flatnonzero(np.abs(man[i0:] - man[i0]) > C.MANDREL_RETRACT_MIN_MM)
    j = i0 + int(moved[0]) if len(moved) else i1
    f["mandrel_retraction_meas_deg"] = float(max(ang[min(j, i1)] - ang[i1], 0.0))
    pda = cyc["pd_axial_mm"].to_numpy()
    f["pd_boost_stroke_meas_mm"] = abs(pda[i1] - pda[i_before])
    f["collet_factor_setup"] = float(setup["Collet boost"])
    f["mandrel_retraction_setup_deg"] = float(setup["Mandrel retraction timing"])
    f["pd_boost_stroke_setup_mm"] = float(setup["Pressure-die boost"]) * arc_mm
    return f, seg


def main() -> None:
    ts = pd.read_csv(C.TIMESERIES_INJECTED_CSV, dtype={"injection_id": str})
    ts["injection_id"] = ts["injection_id"].fillna("")
    setups = read_setups()
    rows, segments = [], []
    for cid, cyc in ts.groupby("cycle_id", sort=False):
        orig = cyc["orig_id"].iloc[0]
        f, seg = cycle_features(cyc.reset_index(drop=True), setups.loc[orig])
        segments.append(seg)
        f.update({"cycle_id": cid, "orig_id": orig, "is_injected": bool(cyc["is_injected"].iloc[0]),
                  "injection_id": cyc["injection_id"].iloc[0], "config": config_key(setups.loc[orig])})
        rows.append(f)
    df = pd.DataFrame(rows)

    df["is_learn"] = learn_mask(df)
    if df.loc[df["is_injected"], "orig_id"].isin(df.loc[df["is_learn"], "orig_id"]).any():
        raise SystemExit("Injektion auf einem Lernzyklus – Originale in config.INJECTIONS auf Testzyklen legen")

    clean = df["is_learn"]
    for z in ("z1", "z2"):
        for par in ("gain", "intercept"):
            vals = df[f"{z}_{par}_fit"]
            df[f"{z}_{par}_ref"] = [vals[clean & (df["orig_id"] != o)].median() for o in df["orig_id"]]
    res1, res2 = [], []
    for seg, (_, r) in zip(segments, df.iterrows()):
        if seg is None:
            res1.append(np.nan); res2.append(np.nan); continue
        res1.append(float((seg["mandrel_sensor_kN"] - (r.z1_intercept_ref + r.z1_gain_ref * seg["mandrel_load_pct"])).mean()))
        pd_sum = seg["pd_lateral1_kN"] + seg["pd_lateral2_kN"]
        res2.append(float((pd_sum - (r.z2_intercept_ref + r.z2_gain_ref * seg["bend_die_lateral_load_pct"])).mean()))
    df["z1_residual_mean_kN"], df["z2_residual_mean_kN"] = res1, res2
    front = ["cycle_id", "orig_id", "is_injected", "is_learn", "injection_id", "config", "has_machine_data"]
    df = df[front + [c for c in df.columns if c not in front]]
    df.to_csv(C.FEATURES_CSV, index=False)
    log_run("step2_features", [C.TIMESERIES_INJECTED_CSV, C.SRC_SETUPS_CSV], [C.FEATURES_CSV],
            {"Zyklen": len(df), "davon injiziert": int(df["is_injected"].sum()),
             "Lern-/Testzyklen (Originale)": f"{int(df['is_learn'].sum())} / {int((~df['is_learn'] & ~df['is_injected']).sum())}",
             "ohne Maschinendaten": ", ".join(df.loc[~df["has_machine_data"], "cycle_id"]),
             "Konfigurationen": df["config"].nunique(),
             "Z1-Gain global (Median)": round(df.loc[clean, "z1_gain_fit"].median(), 4),
             "Z2-Gain global (Median)": round(df.loc[clean, "z2_gain_fit"].median(), 4)},
            {"LOADFREE_WINDOW_S": C.LOADFREE_WINDOW_S, "BEND_START_ANGLE_DEG": C.BEND_START_ANGLE_DEG,
             "BEND_RADIUS_MM": C.BEND_RADIUS_MM, "N_LEARN": C.N_LEARN})


if __name__ == "__main__":
    main()
