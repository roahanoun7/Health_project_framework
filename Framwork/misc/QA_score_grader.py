# Copyright 2026 Team D.A.V.E.Y. Contributors
# This project is licensed under GNU GENERAL PUBLIC LICENSE
# See LICENSE.txt

"""Recalculate comprehension totals in the fresh, anonymous analysis tables."""

from pathlib import Path

import pandas as pd
import yaml

CONFIG_PATH = Path(__file__).resolve().parents[1] / "config.yaml"
# Read the configured data folder and build paths to the grading input files.
with CONFIG_PATH.open(encoding="utf-8") as config_file:
    config = yaml.safe_load(config_file)

data_folder_path = Path(config["data_folder_path"])
if not data_folder_path.is_absolute():
    data_folder_path = CONFIG_PATH.parent / data_folder_path
df_path_read = data_folder_path / "read_df_v2.csv"
df_path_main = data_folder_path / "main_df_v2.csv"

print(df_path_main)
print(df_path_read)
print()

if not df_path_read.exists() or not df_path_main.exists():
    print("Both fresh analysis CSV files must exist before scores can be recalculated.")
    raise SystemExit(1)

df_read = pd.read_csv(df_path_read)
df_main = pd.read_csv(df_path_main)
required_read_columns = {"session_id", "is_correct"}
required_main_columns = {"session_id"}
if not required_read_columns.issubset(df_read.columns):
    raise ValueError(
        "read_df_v2.csv must contain session_id and is_correct columns."
    )
if not required_main_columns.issubset(df_main.columns):
    raise ValueError("main_df_v2.csv must contain a session_id column.")

df_read["_is_correct"] = df_read["is_correct"].map(
    lambda value: str(value).strip().casefold() == "true"
)
scores = df_read.groupby("session_id")["_is_correct"].sum()
df_main["QA_score"] = (
    df_main["session_id"].map(scores).fillna(0).astype(int)
)
df_main.to_csv(df_path_main, index=False)
print("Updated QA_score in main_df_v2.csv.")