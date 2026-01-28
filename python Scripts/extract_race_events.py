# extract_race_events.py

from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Literal, Optional

import pandas as pd
import fastf1


SessionType = Literal["R", "S"]


@dataclass
class ExtractConfig:
    cache_dir: str = "fastf1_cache"
    session_type: SessionType = "R"
    drop_deleted_laps: bool = True
    drop_inaccurate_laps: bool = True


def _race_id(year: int, round_number: int, session_type: str) -> str:
    return f"{year}_{int(round_number):02d}_{session_type}"


def _parse_track_status_codes(v: object) -> set[str]:
    if pd.isna(v):
        return set()
    s = str(v)
    return set([c for c in s if c.isdigit()])


def _event_type_from_codes(codes: set[str]) -> Optional[str]:
    # 4 = Safety Car
    # 6 = VSC deployed
    # 7 = VSC ending
    # Red flag: FastF1 track status codes for red flag are not always consistent across years,
    # but '2' is commonly used as "yellow flag" and does not mean red flag.
    # We'll detect red flag primarily from RaceControlMessages if available.
    if "4" in codes:
        return "safety_car"
    if "6" in codes or "7" in codes:
        return "virtual_safety_car"
    return None


def _extract_intervals_from_laps(laps: pd.DataFrame) -> pd.DataFrame:
    base = laps[["LapNumber", "TrackStatus"]].drop_duplicates().copy()
    base = base[base["LapNumber"].notna()].copy()
    base["lap"] = base["LapNumber"].astype(int)
    base["codes"] = base["TrackStatus"].apply(_parse_track_status_codes)
    base["event_type"] = base["codes"].apply(_event_type_from_codes)

    base = base.sort_values("lap").reset_index(drop=True)

    intervals = []
    current_type = None
    start_lap = None

    for _, r in base.iterrows():
        et = r["event_type"]
        lap = int(r["lap"])

        if current_type is None:
            if et is not None:
                current_type = et
                start_lap = lap
            continue

        # if currently in an event
        if et == current_type:
            continue

        # event ended or changed
        intervals.append({"lap_start": start_lap, "lap_end": lap - 1, "event_type": current_type, "cause": pd.NA})
        current_type = None
        start_lap = None

        # start new event if needed
        if et is not None:
            current_type = et
            start_lap = lap

    if current_type is not None and start_lap is not None:
        last_lap = int(base["lap"].max())
        intervals.append({"lap_start": start_lap, "lap_end": last_lap, "event_type": current_type, "cause": pd.NA})

    return pd.DataFrame(intervals)


def _extract_red_flags_from_messages(session: fastf1.core.Session) -> pd.DataFrame:
    """
    Best effort:
    If RaceControlMessages exist, find messages that indicate a RED FLAG and map them to lap numbers.
    Some events include a lap number in the message data.
    """
    try:
        rcm = session.race_control_messages
    except Exception:
        rcm = None

    if rcm is None or len(rcm) == 0:
        return pd.DataFrame(columns=["lap_start", "lap_end", "event_type", "cause"])

    dfm = pd.DataFrame(rcm)
    if dfm.empty:
        return pd.DataFrame(columns=["lap_start", "lap_end", "event_type", "cause"])

    # try common columns
    msg_col = None
    for c in ["Message", "message", "Text", "text"]:
        if c in dfm.columns:
            msg_col = c
            break
    if msg_col is None:
        return pd.DataFrame(columns=["lap_start", "lap_end", "event_type", "cause"])

    # Lap column sometimes exists
    lap_col = None
    for c in ["Lap", "lap", "LapNumber", "lapNumber"]:
        if c in dfm.columns:
            lap_col = c
            break

    red = dfm[dfm[msg_col].astype(str).str.contains("RED FLAG", case=False, na=False)].copy()
    if red.empty:
        return pd.DataFrame(columns=["lap_start", "lap_end", "event_type", "cause"])

    out = []
    for _, r in red.iterrows():
        lap = None
        if lap_col is not None and pd.notna(r[lap_col]):
            try:
                lap = int(r[lap_col])
            except Exception:
                lap = None
        cause = str(r[msg_col])[:200] if pd.notna(r[msg_col]) else pd.NA
        if lap is not None:
            out.append({"lap_start": lap, "lap_end": lap, "event_type": "red_flag", "cause": cause})
        else:
            out.append({"lap_start": pd.NA, "lap_end": pd.NA, "event_type": "red_flag", "cause": cause})

    return pd.DataFrame(out)


def extract_race_events(year: int, round_number: int, config: ExtractConfig = ExtractConfig()) -> pd.DataFrame:
    os.makedirs(config.cache_dir, exist_ok=True)
    fastf1.Cache.enable_cache(config.cache_dir)

    session = fastf1.get_session(year, round_number, config.session_type)
    session.load()

    laps = session.laps.copy()

    if config.drop_inaccurate_laps and "IsAccurate" in laps.columns:
        laps = laps[laps["IsAccurate"] == True].copy()

    if config.drop_deleted_laps and "Deleted" in laps.columns:
        laps = laps[laps["Deleted"] == False].copy()

    intervals = _extract_intervals_from_laps(laps)

    red_flags = _extract_red_flags_from_messages(session)

    all_events = pd.concat([intervals, red_flags], ignore_index=True)

    # Add race_id + season
    all_events.insert(0, "season", year)
    all_events.insert(0, "race_id", _race_id(year, round_number, config.session_type))

    # Clean ordering
    all_events = all_events[["race_id", "season", "lap_start", "lap_end", "event_type", "cause"]].copy()

    return all_events


def main():
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("--year", type=int, required=True)
    parser.add_argument("--round", type=int, required=True)
    parser.add_argument("--session", type=str, default="R", choices=["R", "S"])
    parser.add_argument("--cache-dir", type=str, default="fastf1_cache")
    parser.add_argument("--out", type=str, default="")
    args = parser.parse_args()

    cfg = ExtractConfig(cache_dir=args.cache_dir, session_type=args.session)
    df = extract_race_events(args.year, args.round, cfg)

    print(df.head(50))
    print(f"Rows: {len(df):,}")

    if args.out:
        if args.out.endswith(".csv"):
            df.to_csv(args.out, index=False)
        elif args.out.endswith(".parquet"):
            df.to_parquet(args.out, index=False)
        else:
            raise ValueError("Output must end with .csv or .parquet")


if __name__ == "__main__":
    main()
