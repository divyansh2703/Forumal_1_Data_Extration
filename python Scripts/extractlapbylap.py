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
    drop_inaccurate_laps: bool = True
    drop_deleted_laps: bool = True


def _race_id(year: int, round_number: int, session_type: str) -> str:
    return f"{year}_{int(round_number):02d}_{session_type}"


def _parse_track_status_codes(v: object) -> set[str]:
    if pd.isna(v):
        return set()
    s = str(v)
    return {c for c in s if c.isdigit()}


def _union_codes(series: pd.Series) -> set[str]:
    out: set[str] = set()
    for v in series.dropna():
        out |= _parse_track_status_codes(v)
    return out


def _sc_vsc_from_codes(codes: set[str]) -> tuple[bool, bool]:
    # 4 = Safety Car
    # 6 = VSC deployed
    # 7 = VSC ending
    return ("4" in codes), (("6" in codes) or ("7" in codes))


def _build_lap_level_trackstatus(laps: pd.DataFrame) -> pd.DataFrame:
    if "LapNumber" not in laps.columns or "TrackStatus" not in laps.columns:
        return pd.DataFrame(columns=["lap_number", "track_status_union", "is_under_safety_car", "is_under_virtual_safety_car"])

    per_lap = (
        laps[laps["LapNumber"].notna()][["LapNumber", "TrackStatus"]]
        .assign(lap_number=lambda d: d["LapNumber"].astype(int))
        .groupby("lap_number", as_index=False)["TrackStatus"]
        .agg(_union_codes)
        .rename(columns={"TrackStatus": "codes"})
        .sort_values("lap_number")
        .reset_index(drop=True)
    )

    flags = per_lap["codes"].apply(_sc_vsc_from_codes)
    per_lap["is_under_safety_car"] = flags.apply(lambda x: bool(x[0]))
    per_lap["is_under_virtual_safety_car"] = flags.apply(lambda x: bool(x[1]))
    per_lap["track_status_union"] = per_lap["codes"].apply(lambda s: "".join(sorted(s)) if isinstance(s, set) else "")

    return per_lap[["lap_number", "track_status_union", "is_under_safety_car", "is_under_virtual_safety_car"]]


def _make_driver_team_ids(session: fastf1.core.Session, laps: pd.DataFrame) -> tuple[pd.Series, pd.Series]:
    """
    Make driver_id compatible with your pitstops file.
    Prefer LastName lowercased if available, else abbreviation lowercased.
    """
    res = session.results.copy()

    if "Abbreviation" in res.columns:
        abbr = res["Abbreviation"].astype(str)
    else:
        abbr = pd.Series([], dtype=str)

    if "DriverId" in res.columns:
        driver_id_map = dict(zip(abbr, res["DriverId"].astype(str)))
    elif "LastName" in res.columns:
        driver_id_map = dict(zip(abbr, res["LastName"].astype(str).str.lower()))
    else:
        driver_id_map = dict(zip(abbr, abbr.str.lower()))

    if "TeamId" in res.columns:
        team_id_map = dict(zip(abbr, res["TeamId"].astype(str)))
    elif "TeamName" in res.columns:
        team_id_map = dict(zip(abbr, res["TeamName"].astype(str).str.lower().str.replace(" ", "_")))
    else:
        team_id_map = dict(zip(abbr, pd.Series(["unknown"] * len(abbr))))

    driver_id = laps["Driver"].astype(str).map(driver_id_map)
    team_id = laps["Driver"].astype(str).map(team_id_map)
    return driver_id, team_id


def _load_pitstop_keys_and_fields(pitstops_path: str) -> tuple[set[tuple[str, int]], pd.DataFrame]:
    ps = pd.read_csv(pitstops_path)
    ps = ps.copy()

    if "driver_id" not in ps.columns or "lap_number" not in ps.columns:
        return set(), pd.DataFrame()

    ps["driver_id"] = ps["driver_id"].astype(str)
    ps["lap_number"] = pd.to_numeric(ps["lap_number"], errors="coerce")
    ps = ps[ps["lap_number"].notna()].copy()
    ps["lap_number"] = ps["lap_number"].astype(int)

    keys = set(zip(ps["driver_id"], ps["lap_number"]))

    keep_cols = ["driver_id", "lap_number"]
    for c in ["pit_stop_number", "pit_entry_time", "pit_exit_time", "pit_lane_time", "stationary_time"]:
        if c in ps.columns:
            keep_cols.append(c)

    return keys, ps[keep_cols].copy()


def extract_lap_by_lap(
    year: int,
    round_number: int,
    config: ExtractConfig = ExtractConfig(),
    pitstops_file: Optional[str] = None,
) -> pd.DataFrame:
    os.makedirs(config.cache_dir, exist_ok=True)
    fastf1.Cache.enable_cache(config.cache_dir)

    session = fastf1.get_session(year, round_number, config.session_type)
    session.load()

    laps_raw = session.laps.copy()

    # Build driver_id and team_id first so we can protect pit laps during cleaning
    driver_id, team_id = _make_driver_team_ids(session, laps_raw)
    laps_raw["driver_id"] = driver_id.astype("string")
    laps_raw["team_id"] = team_id.astype("string")

    pit_keys: set[tuple[str, int]] = set()
    pit_fields = pd.DataFrame()
    if pitstops_file:
        pit_keys, pit_fields = _load_pitstop_keys_and_fields(pitstops_file)

    # Cleaning but NEVER drop pit laps
    laps = laps_raw.copy()

    if (config.drop_inaccurate_laps and "IsAccurate" in laps.columns) or (config.drop_deleted_laps and "Deleted" in laps.columns):
        keep = pd.Series(True, index=laps.index)

        if config.drop_inaccurate_laps and "IsAccurate" in laps.columns:
            keep &= (laps["IsAccurate"] == True) | laps.apply(
                lambda r: (str(r["driver_id"]), int(r["LapNumber"])) in pit_keys if pd.notna(r["LapNumber"]) and pit_keys else False,
                axis=1,
            )

        if config.drop_deleted_laps and "Deleted" in laps.columns:
            keep &= (laps["Deleted"] == False) | laps.apply(
                lambda r: (str(r["driver_id"]), int(r["LapNumber"])) in pit_keys if pd.notna(r["LapNumber"]) and pit_keys else False,
                axis=1,
            )

        laps = laps[keep].copy()

    # Lap end time, but DO NOT drop rows if missing
    lap_end_time = laps["Time"] if "Time" in laps.columns else pd.NaT
    if "LapStartTime" in laps.columns and "LapTime" in laps.columns:
        lap_end_time = lap_end_time.fillna(laps["LapStartTime"] + laps["LapTime"])

    df = pd.DataFrame(
        {
            "race_id": _race_id(year, round_number, config.session_type),
            "season": year,
            "lap_number": laps["LapNumber"].astype("Int64"),
            "driver_id": laps["driver_id"].astype("string"),
            "team_id": laps["team_id"].astype("string"),
            "position": laps["Position"].astype("Int64") if "Position" in laps.columns else pd.NA,
            "lap_time": laps["LapTime"] if "LapTime" in laps.columns else pd.NA,
            "stint_number": laps["Stint"].astype("Int64") if "Stint" in laps.columns else pd.NA,
            "tyre_compound": laps["Compound"] if "Compound" in laps.columns else pd.NA,
            "tyre_age": laps["TyreLife"].astype("Int64") if "TyreLife" in laps.columns else pd.NA,
            "track_status": laps["TrackStatus"].astype("string") if "TrackStatus" in laps.columns else pd.NA,
            "sector_1_time": laps["Sector1Time"] if "Sector1Time" in laps.columns else pd.NA,
            "sector_2_time": laps["Sector2Time"] if "Sector2Time" in laps.columns else pd.NA,
            "sector_3_time": laps["Sector3Time"] if "Sector3Time" in laps.columns else pd.NA,
            "speed_trap": laps["SpeedST"] if "SpeedST" in laps.columns else pd.NA,
            "_lap_end_time": lap_end_time,
        }
    )

    # SC and VSC from lap union
    lap_level = _build_lap_level_trackstatus(laps)
    df = df.merge(lap_level, on="lap_number", how="left")
    df["is_under_safety_car"] = df["is_under_safety_car"].fillna(False).astype(bool)
    df["is_under_virtual_safety_car"] = df["is_under_virtual_safety_car"].fillna(False).astype(bool)
    df["track_status"] = df["track_status_union"].fillna(df["track_status"]).astype("string")
    df = df.drop(columns=["track_status_union"])

    # Pit columns and flags using pitstops file
    df["pit_stop_number"] = pd.NA
    df["pit_entry_time"] = pd.NA
    df["pit_exit_time"] = pd.NA
    df["pit_lane_time"] = pd.NA
    df["stationary_time"] = pd.NA

    df["is_in_lap"] = False
    df["is_out_lap"] = False
    df["is_pit_lap"] = False

    if pitstops_file and not pit_fields.empty:
        df = df.merge(pit_fields, on=["driver_id", "lap_number"], how="left", suffixes=("", "_pitmerge"))

        # pit lap = lap in pitstops file
        df["is_in_lap"] = df["pit_lane_time"].notna()
        df["is_pit_lap"] = df["is_in_lap"]

        # out lap = next lap after pit lap
        out_keys = df.loc[df["is_in_lap"], ["driver_id", "lap_number"]].copy()
        out_keys = out_keys[out_keys["lap_number"].notna()].copy()
        out_keys["lap_number"] = out_keys["lap_number"].astype(int) + 1
        out_set = set(zip(out_keys["driver_id"].astype(str), out_keys["lap_number"].astype(int)))

        df_keys = list(zip(df["driver_id"].astype(str), df["lap_number"].fillna(-999999).astype(int)))
        df["is_out_lap"] = [k in out_set for k in df_keys]
        df["is_pit_lap"] = df["is_pit_lap"] | df["is_out_lap"]

    # gaps only where timing exists
    df["lap_time_delta_to_leader"] = pd.NA
    df["gap_ahead"] = pd.NA
    df["gap_behind"] = pd.NA

    ok = df["lap_number"].notna() & df["position"].notna() & df["_lap_end_time"].notna()
    tmp = df.loc[ok, ["lap_number", "position", "_lap_end_time"]].copy()

    tmp["_leader_end_time"] = tmp.groupby("lap_number")["_lap_end_time"].transform("min")
    tmp["lap_time_delta_to_leader"] = tmp["_lap_end_time"] - tmp["_leader_end_time"]

    tmp = tmp.sort_values(["lap_number", "position", "_lap_end_time"]).copy()
    tmp["_ahead_end_time"] = tmp.groupby("lap_number")["_lap_end_time"].shift(1)
    tmp["_behind_end_time"] = tmp.groupby("lap_number")["_lap_end_time"].shift(-1)
    tmp["gap_ahead"] = tmp["_lap_end_time"] - tmp["_ahead_end_time"]
    tmp["gap_behind"] = tmp["_behind_end_time"] - tmp["_lap_end_time"]

    df.loc[ok, "lap_time_delta_to_leader"] = tmp["lap_time_delta_to_leader"].values
    df.loc[ok, "gap_ahead"] = tmp["gap_ahead"].values
    df.loc[ok, "gap_behind"] = tmp["gap_behind"].values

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
        "pit_stop_number",
        "pit_entry_time",
        "pit_exit_time",
        "pit_lane_time",
        "stationary_time",
        "track_status",
        "sector_1_time",
        "sector_2_time",
        "sector_3_time",
        "speed_trap",
        "is_under_safety_car",
        "is_under_virtual_safety_car",
    ]

    df = df[final_cols].copy()
    df = df.sort_values(["lap_number", "position", "driver_id"], na_position="last").reset_index(drop=True)
    return df


def main():
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("--year", type=int, required=True)
    parser.add_argument("--round", type=int, required=True)
    parser.add_argument("--session", type=str, default="R", choices=["R", "S"])
    parser.add_argument("--cache-dir", type=str, default="fastf1_cache")
    parser.add_argument("--pitstops-file", type=str, default="")
    parser.add_argument("--out", type=str, default="")
    parser.add_argument("--keep-inaccurate", action="store_true")
    parser.add_argument("--keep-deleted", action="store_true")
    args = parser.parse_args()

    cfg = ExtractConfig(
        cache_dir=args.cache_dir,
        session_type=args.session,
        drop_inaccurate_laps=not args.keep_inaccurate,
        drop_deleted_laps=not args.keep_deleted,
    )

    pitstops_file = args.pitstops_file.strip() or None
    df = extract_lap_by_lap(args.year, args.round, cfg, pitstops_file=pitstops_file)

    print(df.head(20))
    print(f"Rows: {len(df):,}")

    if args.out:
        if args.out.endswith(".parquet"):
            df.to_parquet(args.out, index=False)
        elif args.out.endswith(".csv"):
            df.to_csv(args.out, index=False)
        else:
            raise ValueError("Output must end with .parquet or .csv")


if __name__ == "__main__":
    main()
