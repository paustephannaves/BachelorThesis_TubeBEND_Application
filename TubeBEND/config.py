import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
EXPORT_DIR = BASE_DIR / "input"
DATA_DIR = BASE_DIR / "data"
ONTO_DIR = BASE_DIR / "ontology"

SRC_TIMESERIES_CSV = EXPORT_DIR / "TubeBEND_Zeitreihen_20Hz.csv"
SRC_SETUPS_CSV = EXPORT_DIR / "TubeBEND_Setups.csv"
SRC_GEOMETRY_CSV = EXPORT_DIR / "TubeBEND_Geometrie.csv"

TIMESERIES_USED_CSV = DATA_DIR / "timeseries_used.csv"
TIMESERIES_INJECTED_CSV = DATA_DIR / "timeseries_injected.csv"
INJECTION_LOG_CSV = DATA_DIR / "injection_log.csv"
FEATURES_CSV = DATA_DIR / "features.csv"
DETECTION_CSV = DATA_DIR / "detection.csv"
RELATION_STATUS_CSV = DATA_DIR / "relation_status.csv"
FINDINGS_CSV = DATA_DIR / "findings.csv"
SELFCHECK_CSV = DATA_DIR / "selfcheck.csv"
SELFCHECK_REPORT_MD = DATA_DIR / "selfcheck_report.md"
RUN_LOG_MD = DATA_DIR / "run_log.md"
ONTOLOGY_FILE = ONTO_DIR / "tubebend_kb.owl"
ONTOLOGY_IRI = "http://example.org/tubebend_kb.owl"
SOSA_IRI = "http://www.w3.org/ns/sosa/"
import owlready2 as _owlready2
_owlready2.onto_path.insert(0, str(ONTO_DIR))

CHANNEL_MAP = {
    "SENSOR_MANDREL_AXIAL_Load_[kN] (zentriertes Mittel 5 × 100 Hz)": "mandrel_sensor_kN",
    "SENSOR_PRESSURE-DIE_LATERAL_1_Load_[kN] (zentriertes Mittel 5 × 100 Hz)": "pd_lateral1_kN",
    "SENSOR_PRESSURE-DIE_LATERAL_2_Load_[kN] (zentriertes Mittel 5 × 100 Hz)": "pd_lateral2_kN",
    "MACHINE_MANDREL_AXIAL_Max_Torque_[%]": "mandrel_load_pct",
    "MACHINE_BEND-DIE_LATERAL_Max_Torque_[%]": "bend_die_lateral_load_pct",
    "BEND-DIE_ROTATING_Angle_[°]": "bend_angle_deg",
    "COLLET_AXIAL_Movement_[mm]": "collet_axial_mm",
    "MANDREL_AXIAL_Movement_[mm]": "mandrel_axial_mm",
    "PRESSURE-DIE_AXIAL_Movement_[mm]": "pd_axial_mm",
}
FORCE_CHANNELS = ["mandrel_sensor_kN", "mandrel_load_pct", "pd_lateral1_kN", "pd_lateral2_kN",
                  "bend_die_lateral_load_pct"]

CONFIG_PARAMS = ["Collet boost", "Pressure-die distance", "Pressure-die boost", "Mandrel retraction timing"]

BEND_RADIUS_MM = 33.0
BEND_START_ANGLE_DEG = 89.9
LOADFREE_WINDOW_S = 1.0
MANDREL_RETRACT_MIN_MM = 1.0

MIN_OTHERS_FOR_REFERENCE = 2
MAD_TO_SIGMA = 1.4826

N_LEARN = MIN_OTHERS_FOR_REFERENCE + 1
LEARN_RULE = "first"

SCALE_METHOD = os.environ.get("SCALE_METHOD", "q99")
TUKEY_INNER = 1.5
SCALE_QUANTILE = 0.99
MAD_K = 2.0
DETECTOR_THRESHOLD = 1.0

TOL_FACTOR = 1.0
STATUS_BORDER_LOW = 1.0
STATUS_BORDER_HIGH = 2.0

Z3_TOL = {
    "collet_factor": 0.02,
    "mandrel_retraction_deg": 1.0,
    "pd_boost_stroke_mm": 1.0,
}

RELATION_FEATURES = {
    "Z1": "z1_residual_mean_kN",
    "Z2": "z2_residual_mean_kN",
    "Z5_MandrelSensor": "zero_mandrel_sensor_kN",
    "Z5_MandrelLoad": "zero_mandrel_load_pct",
    "Z5_PressureDieLateral1": "zero_pd_lateral1_kN",
    "Z5_PressureDieLateral2": "zero_pd_lateral2_kN",
    "Z5_BendDieLateralLoad": "zero_bend_die_lateral_load_pct",
    "Z7_FD_DAQ": "level_FD_DAQ_kN",
    "Z7_FD_SPS": "level_FD_SPS_pct",
    "Z7_FG_DAQ": "level_FG_DAQ_kN",
    "Z7_FG_SPS": "level_FG_SPS_pct",
}
Z3_PARTS = [
    ("collet_factor_meas", "collet_factor_setup", "collet_factor"),
    ("mandrel_retraction_meas_deg", "mandrel_retraction_setup_deg", "mandrel_retraction_deg"),
    ("pd_boost_stroke_meas_mm", "pd_boost_stroke_setup_mm", "pd_boost_stroke_mm"),
]

UNIT_SUFFIXES = (("_kN", "kN"), ("_pct", "% Nennmoment"), ("_deg", "°"), ("_mm", "mm"))
UNIT_DEFAULT = "–"
AVAILABILITY_FLAG = ["has_machine_data"]
SCALE_FLOOR = {}
DECLARED_FEATURES = {}
STEP4_LOG_PARAMS = {"Z3_TOL": Z3_TOL}

GT_K_SIGMA = 4.0
GT_TARGET_ANGLE_DEG = 47.0

INJECTIONS = [
    ("inj01", "Exp_300", "mandrel_sensor_kN", "offset", 1.5, "kN", 0.0,
     "SensorFault(MandrelSensor)"),
    ("inj02", "Exp_122", "mandrel_load_pct", "offset", 3.0, "%", 0.0,
     "SensorFault(MandrelLoad)"),
    ("inj03", "Exp_150", "pd_lateral1_kN", "offset", 1.5, "kN", 0.0,
     "SensorFault(PressureDieLateral1)"),
    ("inj04", "Exp_300", "mandrel_sensor_kN", "offset", 0.3, "kN", 0.0,
     "offen (Nachweisgrenze)"),
    ("inj05", "Exp_300", "mandrel_sensor_kN", "offset", 1.5, "kN", 5.0,
     "SensorFault(MandrelSensor)"),
    ("inj06", "Exp_150", "pd_lateral1_kN", "offset", 1.5, "kN", 5.0,
     "offen (wird berichtet)"),
    ("T2", "Exp_300", "mandrel_sensor_kN", "gain", 0.6, "–", 0.0, "SensorFault(MandrelSensor)"),
    ("T3", "Exp_122", "collet_axial_mm", "gain", 0.07, "–", 0.0, "Undecidable{P_KinematicSetup, S_PositionEncoders}"),
    ("T5", "Exp_300", "mandrel_sensor_kN", "gain", 0.6, "–", 0.0, "UnknownCause"),
    ("T5", "Exp_300", "pd_lateral1_kN", "offset", 1.5, "kN", 0.0, "UnknownCause"),
    ("P1", "Exp_150", "mandrel_sensor_kN", "gain", 0.5, "–", 5.0, "ProcessFault(P_MandrelForce)"),
    ("P1", "Exp_150", "mandrel_load_pct", "gain", 0.5, "–", 5.0, "ProcessFault(P_MandrelForce)"),
    ("S1", "Exp_150", "mandrel_sensor_kN", "gain", 0.5, "–", 5.0, "SensorFault(MandrelSensor)"),
    ("P2", "Exp_150", "pd_lateral1_kN", "gain", 0.4, "–", 5.0, "ProcessFault(P_PressureDieForce)"),
    ("P2", "Exp_150", "pd_lateral2_kN", "gain", 0.4, "–", 5.0, "ProcessFault(P_PressureDieForce)"),
    ("P2", "Exp_150", "bend_die_lateral_load_pct", "gain", 0.4, "–", 5.0, "ProcessFault(P_PressureDieForce)"),
    ("S2", "Exp_150", "bend_die_lateral_load_pct", "gain", 0.4, "–", 5.0, "SensorFault(BendDieLateralLoad)"),
]

INJECTION_EXPECTED_VIOLATED = {
    "inj01": {"Z1", "Z5_MandrelSensor", "Z7_FD_DAQ"},
    "inj02": {"Z1", "Z5_MandrelLoad", "Z7_FD_SPS"},
    "inj03": {"Z2", "Z5_PressureDieLateral1", "Z7_FG_DAQ"},
    "inj04": None,
    "inj05": {"Z1", "Z7_FD_DAQ"},
    "inj06": None,
    "T2": {"Z1", "Z5_MandrelSensor", "Z7_FD_DAQ"},
    "T3": {"Z3"},
    "T5": {"Z1", "Z5_MandrelSensor", "Z7_FD_DAQ", "Z2", "Z5_PressureDieLateral1", "Z7_FG_DAQ"},
    "P1": {"Z7_FD_DAQ", "Z7_FD_SPS"},
    "S1": {"Z1", "Z7_FD_DAQ"},
    "P2": {"Z7_FG_DAQ", "Z7_FG_SPS"},
    "S2": {"Z2", "Z7_FG_SPS"},
}

DRIFT_PERIOD_S = 86.5
DRIFT_FIRST_TOL = 2
_DRIFT_BASE = dict(origs=[f"Exp_{i}" for i in range(293, 304)], channel="mandrel_sensor_kN", delta_per_cycle=-0.12,
                   finding="SensorFault(MandrelSensor)")
DRIFT_SERIES = {
    "T4": {**_DRIFT_BASE, "gain": 0.0, "first_violated": {"Z5_MandrelSensor": 1, "Z7_FD_DAQ": 5, "Z1": 6}},
    "T6": {**_DRIFT_BASE, "gain": 0.22, "first_violated": {"Z5_MandrelSensor": 1, "Z7_FD_DAQ": 2, "Z1": 3}},
}
DRIFT_COPIES = {}
for _sid, _s in DRIFT_SERIES.items():
    for _k, _orig in enumerate(_s["origs"]):
        _id = f"{_sid}k{_k:02d}"
        DRIFT_COPIES[_id] = (_sid, _k)
        if _s["gain"]:
            INJECTIONS.append((_id, _orig, _s["channel"], "gain", _s["gain"], "–", 0.0, f"Serie {_sid}"))
        INJECTIONS.append((_id, _orig, _s["channel"], "drift", _s["delta_per_cycle"] / DRIFT_PERIOD_S, "kN/s",
                           -_k * DRIFT_PERIOD_S, f"Serie {_sid}"))
        INJECTION_EXPECTED_VIOLATED[_id] = None

EXPECTED_REAL = {"Exp_149": "ProcessFault(P_KinematicSetup)", "Exp_153": "ProcessFault(P_KinematicSetup)"}
GROUP_54 = [f"Exp_{i}" for i in range(2, 57)]

REASONER = "pellet"
_JAVA_DEFAULT = Path("/opt/homebrew/opt/openjdk/bin/java")
JAVA_EXE = os.environ.get("JAVA_EXE") or (str(_JAVA_DEFAULT) if _JAVA_DEFAULT.exists() else None)
