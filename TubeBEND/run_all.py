import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SCRIPTS = ["step0_select_channels", "step1_inject_faults", "step2_features", "build_ontology",
           "step3_detect", "step4_relations", "step5_reason", "step6_selfcheck"]
STEPS = [[f"{s}.py"] for s in SCRIPTS]
STEPS += [["knowledge_tests.py", "tb"], ["-m", "pytest", "test_ontology_cases.py"]]

for step in STEPS:
    print("=== " + " ".join(step), flush=True)
    if subprocess.run([sys.executable, *step], cwd=HERE).returncode != 0:
        sys.exit("Abbruch: " + " ".join(step) + " fehlgeschlagen")
