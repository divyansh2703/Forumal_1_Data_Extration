# Formula 1 Historical Data Extraction with FastF1

A historical Formula 1 data collection repository with separate extraction scripts and CSV outputs for race context. It supplies data engineering building blocks for analysis of tyre strategy, timing and interruptions. The committed interface is a collection of Python scripts rather than the FastAPI service described by an earlier README.

## The question

How can historical timing and event data be collected in consistent files that can later be joined for race analysis?

## Tools and methods

Python, FastF1, pandas, API data extraction, CSV pipelines, Data integration.

## Work in this repository

1. Extracted driver, lap, pit stop, weather and race event information through dedicated scripts.
2. Organised per race outputs and aggregate CSVs for the 2019 to 2025 seasons.
3. Added merge utilities and event cleaning logic.
4. Retained separate event and timing tables so downstream joins can use the appropriate grain.

## Evidence and scope

| Measure | Recorded value |
| --- | --- |
| Documented season range | 2019 to 2025 |
| CSV files in the reviewed public tree | 1,534 |

## Repository guide

| File or folder | Purpose |
| --- | --- |
| [python Scripts/extract_lap_by_lap.py](https://github.com/divyansh2703/Formula_1_Data_Extraction/blob/main/python%20Scripts/extract_lap_by_lap.py) | Lap extraction |
| [python Scripts/extract_driver_info.py](https://github.com/divyansh2703/Formula_1_Data_Extraction/blob/main/python%20Scripts/extract_driver_info.py) | Driver extraction |
| [python Scripts/extract_pitstops.py](https://github.com/divyansh2703/Formula_1_Data_Extraction/blob/main/python%20Scripts/extract_pitstops.py) | Pit stop extraction |
| [python Scripts/extract_weather_track_conditions.py](https://github.com/divyansh2703/Formula_1_Data_Extraction/blob/main/python%20Scripts/extract_weather_track_conditions.py) | Weather extraction |
| [python Scripts/extract_race_event_new.py](https://github.com/divyansh2703/Formula_1_Data_Extraction/blob/main/python%20Scripts/extract_race_event_new.py) | Event extraction |
| [python Scripts/merge_lap_by_lap.py](https://github.com/divyansh2703/Formula_1_Data_Extraction/blob/main/python%20Scripts/merge_lap_by_lap.py) | Lap CSV merge |
| [python Scripts/join.py](https://github.com/divyansh2703/Formula_1_Data_Extraction/blob/main/python%20Scripts/join.py) | Master join logic |

## Getting started

Review each script before running it. Season ranges, cache directories and output paths are configured in the script bodies. The earlier README supplied command flags that are not a consistent interface across the committed scripts. Prepare a Python environment with the required FastF1 and pandas dependencies, update those settings, then run only the extraction stages needed.

For example, after configuring the lap script:

```bash
python "python Scripts/extract_lap_by_lap.py"
```

Use the corresponding merge scripts after extraction, then validate keys and row grain before a combined join. CSV file count includes per race and aggregate files and is not a count of distinct races.

## Current limitations

1. Timing channels and event completeness vary between sessions. Missing or imputed values need to remain identifiable.
2. No complete pinned environment, unified command interface or FastAPI application is committed.
3. Some fields and file naming conventions differ across script versions. Treat the current script as authoritative for its outputs.
4. FastF1 and underlying timing sources have their own terms; dataset redistribution rights must be documented before reuse.

## Next steps

1. Add portable configuration, a dependency file and a consistent command interface.
2. Publish a schema and validation report for each output type.

## Authors and reuse

Divyansh Doshi.

Documentation reviewed against the public repository on 7 September 2026. Counts are taken from the named saved artifacts or directly inspected CSVs; this review did not rerun model training or validate a complete deployment. No source code licence was found in the reviewed project tree. Data and third party material may have separate terms.
