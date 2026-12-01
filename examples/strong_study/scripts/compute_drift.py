import csv
from pathlib import Path

rows = list(csv.DictReader(Path("sensor_calibration_readings.csv").open(encoding="utf-8")))
diffs = [float(r["temp_c"]) - float(r["ref_temp_c"]) for r in rows]
print(f"n={len(diffs)} mean_bias={sum(diffs)/len(diffs):.4f} C")
