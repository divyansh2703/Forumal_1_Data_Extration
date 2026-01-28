Formula 1 Data Extraction
A clean, reproducible Formula 1 dataset built from official session timing data, exported to analysis ready CSV files, with a Python CLI and a FastAPI service.
Why this repo exists
Most F1 datasets online are either incomplete, hard to reproduce, or do not match what actually happened in a session at lap level. This repository solves that by:
Extracting data directly from session timing sources via Python (FastF1)
Exporting consistent CSV outputs with stable naming
Keeping the whole pipeline reproducible so anyone can rebuild the dataset for any season and round
Providing both a simple command line interface and an API for automation
If you are building race strategy models, pit window prediction, opponent simulation, or anything that needs lap by lap truth, this is designed for you.
What you get
This repository generates a structured dataset for seasons 2018 to 2024 (or any season supported by the data source), covering race sessions and race context.
1. Drivers
Per session driver metadata and identifiers.
Typical columns
season
round
session
driver_id
driver_code
driver_number
driver_name
team
team_color (if available)
country (if available)
Output example
drivers_2019_01_R.csv
2. Race metadata
One row per race, containing event and circuit context.
Typical columns
race_id
season
round
circuit_id
circuit_name
country
race_date
session_name
total_laps
Output example
race_meta_2019_01.csv
3. Lap by lap timing
One row per driver per lap, designed to be model ready.
Typical columns
season
round
session
driver_id
lap_number
lap_time
sector_1_time
sector_2_time
sector_3_time
speed_trap (if available)
compound
tyre_life
stint
position
gap_to_leader
interval_to_car_ahead
pit_in_lap_flag
pit_out_lap_flag
track_status (if available)
Output example
lapbylap_2019_01_new_R.csv
4. Pit stops
One row per pit stop, including timing and context fields where available.
Typical columns
season
round
session
driver_id
stop_number
lap_number
pit_time
pit_lane_time
stationary_time (if available)
tyre_compound_from
tyre_compound_to
stint_from
stint_to
Output example
pitstops_2019_01_R.csv
5. Weather
Session weather sampled across time, usable for stint performance and degradation studies.
Typical columns
season
round
session
timestamp
air_temp
track_temp
humidity
pressure
wind_speed
wind_direction
rainfall_flag
Output example
weather_2019_01_R.csv
6. Race events
A structured event timeline for incidents that change strategy.
Events included
safety car
virtual safety car
yellow flags
retirements (when detected)
incidents and notes (when available)
Typical columns
season
round
session
lap_number
event_type
event_subtype
message
affected_drivers (if available)
Output example
raceevents_2019_01_R.csv
7. Red flags
A clean red flag table, separated from generic events so you can model restarts and stint breaks.
Typical columns
season
round
session
lap_start
lap_end
reason (if available)
duration_seconds (if available)
Output example
redflags_2019_01_R.csv
Data quality rules
This repo aims for analysis ready outputs, not raw dumps. Key rules:
Standardized IDs and naming across all files
Consistent time parsing and missing value handling
Explicit flags for pit in, pit out, and track status where available
Optional cleaning utilities to remove end of race artifacts (for example chequered flag anomalies in track status)


Drivers
python extract_driver_info.py --year 2019 --round 1 --session R --out drivers_2019_01_R.csv
Laps
python extract_lap.py --year 2019 --round 1 --session R --out lapbylap_2019_01_new_R.csv
Pit stops
python extract_pitstops.py --year 2019 --round 1 --session R --out pitstops_2019_01_R.csv
Weather
python extract_weather.py --year 2019 --round 1 --session R --out weather_2019_01_R.csv
Race events
python extract_raceevents.py --year 2019 --round 1 --session R --out raceevents_2019_01_R.csv
Red flags
python extract_redflags.py --year 2019 --round 1 --session R --out redflags_2019_01_R.csv

Use cases
This dataset is built to support advanced analysis like:
Pit window prediction with race context
Tyre degradation modelling per compound and stint
Undercut and overcut outcome simulation
Safety car and red flag strategy decision trees
Opponent modelling using relative pace and track position
Notes and limitations
Some fields vary by season and circuit depending on available timing channels
Event messages can be incomplete in older seasons
Weather sampling frequency depends on session feed availability
If you want perfectly aligned lap indexed weather, join by nearest timestamp or by lap time windows
Contributing
Contributions are welcome, especially in these areas:
Schema documentation per file with exact column definitions
More robust event parsing and normalization
Validation checks across datasets
Adding parquet exports for large scale pipelines
License and attribution
This project uses public timing data via the FastF1 Python library. Please follow FastF1’s license and the terms of the underlying data sources.
If you want, paste your current script filenames and the exact columns you are exporting right now, and I will rewrite the README so it matches your repo perfectly, including a table of files and a full example workflow for extracting an entire season.
