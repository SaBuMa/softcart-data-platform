import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")
for sub in ("validation", "tests", os.path.join("stage5-etl-pipelines", "5a-python-etl"), "stage6-spark-ml"):
    sys.path.insert(0, os.path.join(ROOT, sub))
