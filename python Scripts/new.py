

from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Literal, Optional

import pandas as pd
import fastf1


SessionType = Literal["R", "S", "Q", "SQ"]


@dataclass
class ExtractConfig:
    cache_dir: str = "fastf1_cache"
    session_type: SessionType = "R"
    drop_inaccurate_laps: bool = True
    drop_deleted_laps: bool = True


def _race_id(year: int, round_number: int, session_type: str) -> str:
    """
    FastF1 does not expose a stable Ergast-like integer raceId for every use case.
    So we create a deterministic id that is stable in your pipeline.
    """
    return f"{year}_{int(round_number):02d}_{session_type}"


def _map_track_status_flags(track_status_value: str) -> tuple[bool, bool]:
    """
    FastF1 TrackStatus known codes:
    4 = Safety Car
    6 = Virtual Safety Car deployed
    7 = Virtual Safety Car ending
    TrackStatus can sometimes be a string that contains multiple codes.
    """
    s = "" if pd.isna(track_status_value) else str(track_status_value)
    is_sc = "4" in s
    is_vsc = ("6" in s) or ("7" in s)
    return is_sc, is_vsc


def extract_lap_by_lap(
    year: int,
    round_number: int,
    config: ExtractConfig = ExtractConfig(),
) -> pd.DataFrame:
    # Cache
    os.makedirs(config.cache_dir, exist_ok=True)
    fastf1.Cache.enable_cache(config.cache_dir)

    # Load session
    session = fastf1.get_session(year, round_number, config.session_type)
    session.load()

    laps = session.laps.copy()

    # Basic cleaning
    if config.drop_inaccurate_laps and "IsAccurate" in laps.columns:
        laps = laps[laps["IsAccurate"] == True].copy()

    if config.drop_deleted_laps and "Deleted" in laps.columns:
        laps = laps[laps["Deleted"] == False].copy()

    # Map driver_id and team_id from session.results
    # session.laps.Driver uses TLA abbreviation like "VER"
    results = session.results.copy()
    driver_map = results.set_index("Abbreviation")["DriverId"].to_dict()
    team_map = results.set_index("Abbreviation")["TeamId"].to_dict()

    laps["driver_id"] = laps["Driver"].map(driver_map)
    laps["team_id"] = laps["Driver"].map(team_map)

    # Core fields from FastF1 laps table
    df = pd.DataFrame(
        {
            "race_id": _race_id(year, round_number, config.session_type),
            "season": year,
            "lap_number": laps["LapNumber"].astype("Int64"),
            "driver_id": laps["driver_id"],
            "team_id": laps["team_id"],
            "position": laps["Position"].astype("Int64"),
            "lap_time": laps["LapTime"],
            "stint_number": laps["Stint"].astype("Int64"),
            "tyre_compound": laps["Compound"],
            "tyre_age": laps["TyreLife"].astype("Int64"),
            "is_out_lap": laps["PitOutTime"].notna(),
            "is_in_lap": laps["PitInTime"].notna(),
            "is_pit_lap": laps["PitOutTime"].notna() | laps["PitInTime"].notna(),
            "track_status": laps["TrackStatus"].astype("string"),
            "sector_1_time": laps["Sector1Time"],
            "sector_2_time": laps["Sector2Time"],
            "sector_3_time": laps["Sector3Time"],
            "speed_trap": laps["SpeedST"],
            # keep these for gap calculations
            "_lap_end_time": laps["Time"],
        }
    )

    # Lap end time must exist for gap calculations
    df = df[df["_lap_end_time"].notna()].copy()

    # Compute deltas and gaps per lap using end of lap session time
    # Leader for a lap = minimum lap end time among classified cars on that lap
    df["_leader_end_time"] = df.groupby("lap_number")["_lap_end_time"].transform("min")
    df["lap_time_delta_to_leader"] = df["_lap_end_time"] - df["_leader_end_time"]

    # Gap ahead and behind based on position order at lap end
    df = df.sort_values(["lap_number", "position", "_lap_end_time"]).copy()

    df["_ahead_end_time"] = df.groupby("lap_number")["_lap_end_time"].shift(1)
    df["_behind_end_time"] = df.groupby("lap_number")["_lap_end_time"].shift(-1)

    df["gap_ahead"] = df["_lap_end_time"] - df["_ahead_end_time"]
    df["gap_behind"] = df["_behind_end_time"] - df["_lap_end_time"]

    # Safety car flags derived from TrackStatus
    sc_flags = df["track_status"].apply(_map_track_status_flags)
    df["is_under_safety_car"] = sc_flags.apply(lambda x: x[0])
    df["is_under_virtual_safety_car"] = sc_flags.apply(lambda x: x[1])

    # Final column order exactly like your spec
    final_cols = [
        "race_id",
        "season",
        "lap_number",
        "driver_id",
        "team_id",
        "position",
        "lap_time",
        "lap_time_delta_to_leader",
        "gap_ahead",
        "gap_behind",
        "stint_number",
        "tyre_compound",
        "tyre_age",
        "is_pit_lap",
        "is_out_lap",
        "is_in_lap",
        "track_status",
        "sector_1_time",
        "sector_2_time",
        "sector_3_time",
        "speed_trap",
        "is_under_safety_car",
        "is_under_virtual_safety_car",
    ]

    df = df[final_cols].copy()

    # Optional: drop rows where position missing (rare edge cases)
    df = df[df["position"].notna()].copy()

    return df


def main():
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("--year", type=int, required=True)
    parser.add_argument("--round", type=int, required=True)
    parser.add_argument("--session", type=str, default="R", choices=["R", "S", "Q", "SQ"])
    parser.add_argument("--cache-dir", type=str, default="fastf1_cache")
    parser.add_argument("--out", type=str, default="")
    args = parser.parse_args()

    cfg = ExtractConfig(cache_dir=args.cache_dir, session_type=args.session)
    df = extract_lap_by_lap(args.year, args.round, cfg)

    print(df.head(10))
    print(f"Rows: {len(df):,}")

    if args.out:
        out = args.out
        if out.endswith(".parquet"):
            df.to_parquet(out, index=False)
        elif out.endswith(".csv"):
            df.to_csv(out, index=False)
        else:
            raise ValueError("Output must end with .parquet or .csv")
        print(f"Wrote {out}")


if __name__ == "__main__":
    main()
