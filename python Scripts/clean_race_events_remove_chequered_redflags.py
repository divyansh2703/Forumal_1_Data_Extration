# clean_race_events_remove_chequered_redflags.py

from __future__ import annotations

import argparse
import pandas as pd


def clean_race_events(input_csv: str, output_csv: str) -> None:
    df = pd.read_csv(input_csv)

    required = {"race_id", "season", "lap_start", "lap_end", "event_type"}
    missing = required - set(df.columns)
    if missing:
        raise ValueError(f"Missing required columns: {sorted(missing)}")

    if "cause" not in df.columns:
        df["cause"] = ""

    df["event_type"] = df["event_type"].astype("string")
    df["cause"] = df["cause"].astype("string")

    is_red_flag = df["event_type"].str.lower().fillna("") == "red_flag"
    has_chequered = df["cause"].fillna("").str.contains(r"chequered|checkered", case=False, regex=True)

    to_drop = is_red_flag & has_chequered

    before_rows = len(df)
    before_redflags = int(is_red_flag.sum())

    df_clean = df.loc[~to_drop].copy()

    after_rows = len(df_clean)
    after_redflags = int((df_clean["event_type"].str.lower().fillna("") == "red_flag").sum())

    df_clean.to_csv(output_csv, index=False)

    print(f"Input rows: {before_rows}")
    print(f"Input red_flag rows: {before_redflags}")
    print(f"Removed red_flag rows caused by chequered or checkered flag: {int(to_drop.sum())}")
    print(f"Output rows: {after_rows}")
    print(f"Output red_flag rows: {after_redflags}")
    print(f"Wrote: {output_csv}")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--in", dest="input_csv", required=True)
    parser.add_argument("--out", dest="output_csv", required=True)
    args = parser.parse_args()

    clean_race_events(args.input_csv, args.output_csv)


if __name__ == "__main__":
    main()
