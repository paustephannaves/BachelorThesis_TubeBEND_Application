import pandas as pd

import config as C
from common import log_run, loo_reference

LOO_FEATURES = list(C.RELATION_FEATURES.values())


def unit_of(feature: str) -> str:
    for suffix, unit in C.UNIT_SUFFIXES:
        if feature.endswith(suffix):
            return unit
    return C.UNIT_DEFAULT


def main() -> None:
    feat = pd.read_csv(C.FEATURES_CSV)
    keys = feat[["cycle_id", "orig_id", "is_injected", "is_learn", "config"] + C.AVAILABILITY_FLAG]
    parts = []
    for name in LOO_FEATURES:
        ref = loo_reference(feat[name], feat["config"], feat["orig_id"], feat["is_learn"])
        floor = C.SCALE_FLOOR.get(name, 0.0)
        scale = ref["scale"].clip(lower=feat[floor] if isinstance(floor, str) else floor)
        parts.append(keys.assign(feature=name, unit=unit_of(name), reference_type="loo", value=feat[name],
                                 reference=ref["reference"], n_ref=ref["n_ref"], scale=scale,
                                 z_norm=(feat[name] - ref["reference"]) / scale))
    for meas, setup, key in C.Z3_PARTS:
        tol = C.Z3_TOL[key]
        parts.append(keys.assign(feature=meas, unit=unit_of(meas), reference_type="setup", value=feat[meas],
                                 reference=feat[setup],
                                 n_ref=-1, scale=tol, z_norm=(feat[meas] - feat[setup]) / tol))
    for name, soll, tol in C.DECLARED_FEATURES.values():
        parts.append(keys.assign(feature=name, unit=unit_of(name), reference_type="declared", value=feat[name],
                                 reference=soll, n_ref=-1, scale=tol, z_norm=(feat[name] - soll) / tol))
    det = pd.concat(parts, ignore_index=True)
    det["threshold"] = C.DETECTOR_THRESHOLD
    det["is_outlier"] = det["z_norm"].abs() > C.DETECTOR_THRESHOLD

    summary = {}
    for cid, g in det.groupby("cycle_id", sort=False):
        if g["is_learn"].iloc[0]:
            summary[cid] = (0, False, "Lernteil: nicht bewertet")
        elif C.AVAILABILITY_FLAG and not g[C.AVAILABILITY_FLAG[0]].iloc[0]:
            summary[cid] = (0, False, "nicht bewertbar: keine Maschinendaten")
        elif ((g["reference_type"] == "loo") & (g["n_ref"] < C.MIN_OTHERS_FOR_REFERENCE)).any():
            summary[cid] = (0, False, f"nicht bewertbar: < {C.MIN_OTHERS_FOR_REFERENCE} Vergleichszyklen in der Konfiguration")
        else:
            out = g[g["is_outlier"]]
            reason = "; ".join(f"{r.feature} z = {r.z_norm:+.2f} > {C.DETECTOR_THRESHOLD:g}" for r in out.itertuples())
            summary[cid] = (len(out), len(out) > 0, reason or "unauffällig")
    det["n_outlier_features"] = det["cycle_id"].map(lambda c: summary[c][0])
    det["flagged_for_reasoning"] = det["cycle_id"].map(lambda c: summary[c][1])
    det["reason"] = det["cycle_id"].map(lambda c: summary[c][2])
    det.to_csv(C.DETECTION_CSV, index=False)

    per_cycle = det.drop_duplicates("cycle_id")
    scales = det[~det["is_learn"]].groupby("feature")["scale"].median()
    log_run("step3_detect", [C.FEATURES_CSV], [C.DETECTION_CSV],
            {"Zyklen": len(per_cycle),
             "markiert (an Reasoner)": int(per_cycle["flagged_for_reasoning"].sum()),
             "davon injiziert": int(per_cycle.loc[per_cycle["is_injected"], "flagged_for_reasoning"].sum()),
             "nicht bewertbar": int(per_cycle["reason"].str.startswith("nicht bewertbar").sum()),
             "Skala je Merkmal (Median)": ", ".join(f"{n}={v:.4g}" for n, v in scales.items())},
            {"DETECTOR_THRESHOLD": C.DETECTOR_THRESHOLD, "SCALE_METHOD": C.SCALE_METHOD,
             "MIN_OTHERS_FOR_REFERENCE": C.MIN_OTHERS_FOR_REFERENCE})


if __name__ == "__main__":
    main()
