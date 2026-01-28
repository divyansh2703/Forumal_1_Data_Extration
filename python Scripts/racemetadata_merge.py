import pandas as pd
from pathlib import Path

folder = Path(".")  # change if needed
files = sorted(folder.glob("race_metadata_*.csv"))

if not files:
    raise FileNotFoundError("No files found matching race_metadata_*.csv in this folder")

dfs = []
for f in files:
    df = pd.read_csv(f)
    df["source_file"] = f.name
    dfs.append(df)

combined = pd.concat(dfs, ignore_index=True)

combined.to_csv("race_metadata_2019_2025_all.csv", index=False)

print("Files merged:", len(files))
print("Rows:", len(combined))
print("Saved as: race_metadata_2019_2025_all.csv")
