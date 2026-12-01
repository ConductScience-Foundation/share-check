# Synthetic Environmental Sensor Calibration Study

## Overview

This synthetic demonstration dataset illustrates a deposit-ready research package structured according to the Frictionless DataPackage specification (`datapackage.json`) and FAIR metadata conventions. It contains simulated hourly temperature and humidity calibration measurements across three laboratory bench sensors collected over a two-week verification window, alongside the exact Python summary script used to compute drift statistics and verification plots. Every data table uses plain UTF-8 comma-separated values (`.csv`), explicit column headers with SI units, and descriptive snake_case filenames so downstream researchers can inspect, validate, and re-analyze the files without proprietary software.

- **Geographic coverage:** Boston, Massachusetts, USA (latitude 42.3601, longitude -71.0589)
- **Temporal coverage:** 2026-01-01 to 2026-01-14
- **Keywords:** sensor calibration, environmental monitoring, reproducibility, open science
- **Funding:** Grant Number NSF-0000000 (Synthetic Demo Award)
- **Ethics statement:** No human subjects or live animal subjects were involved; IRB and IACUC oversight not applicable.
- **Organization ROR:** https://ror.org/000000001
- **Code repository:** https://github.com/ConductScience-Foundation/share-check
- **Related publication:** Companion preprint DOI 10.1101/2026.01.01.000001

## Methods

Three benchtop sensors recorded temperature (Celsius) and relative humidity (%) every 60 minutes against a NIST-traceable reference probe. Raw readings were exported directly to UTF-8 CSV without proprietary binary containers. The script `scripts/compute_drift.py` reads `sensor_calibration_readings.csv` and reports mean bias and root-mean-square error per sensor.

## Author Contributions (CRediT)

- **Conceptualization & Methodology:** Alice Researcher (ORCID: 0000-0002-1825-0097)
- **Data Curation & Formal Analysis:** Bob Analyst (ORCID: 0000-0001-5109-3700)

## References

- Wilkinson MD et al. (2016) FAIR Guiding Principles. DOI: 10.1038/sdata.2016.18
