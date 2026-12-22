"""
Download and clean the hourly electricity use of an average LA County house.

Purpose
-------
Solar and wind only save money if the energy is there when the house needs it.
This file provides that demand side: how many kWh the home uses in each hour.

The source is NREL's ResStock, a large set of simulated US homes. We use the
file for single-family detached houses in Los Angeles County.

What the raw file looks like
----------------------------
  * One row per 15 MINUTES (35,040 rows) and 59 columns. We need three:
        timestamp
        units_represented                          number of real homes covered
        out.electricity.total.energy_consumption   kWh used by ALL those homes

  * The kWh are a TOTAL for about 1.7 million homes, not for one house.

  * Timestamps are in EASTERN Standard Time (UTC-5), even for California.

  * Timestamps mark the END of each period: 00:15 covers 00:00 to 00:15, so
    the row stamped 01:00 belongs to the hour that STARTED at 00:00.

  * The total does not subtract the solar panels some homes already have,
    which is what we want: we add our own solar later.

Workflow
--------
    download raw CSV -> fix time zone -> shift to period start
    -> kWh per home -> sum to hourly -> validate

Run it:  python -m src.data.fetch_load
"""

import pandas as pd
import requests
from pathlib import Path
from src.config import load_config, get_path
import warnings


ENERGY_COLUMN = "out.electricity.total.energy_consumption"
RAW_COLUMNS = ["timestamp", "units_represented", ENERGY_COLUMN]

# Plausible yearly electricity use (kWh) for an average detached house.
MIN_ANNUAL_KWH = 3_000
MAX_ANNUAL_KWH = 20_000


def raw_load_path(cfg: dict) -> Path:
    """Return e.g. data/raw/resstock_g0600370_single-family_detached_2018.csv
    """
    
    county_id = cfg["load"]["county_id"]
    building_type = cfg["load"]["building_type"]
    weather_year = cfg["load"]["weather_year"]
    
    raw_dir = get_path(cfg, "raw")
    raw_load_data_path = raw_dir / f"resstock_{county_id}_{building_type}_{weather_year}.csv"
    
    return raw_load_data_path



def download_load(cfg: dict, path: Path) -> None:
    """Download the raw ResStock CSV (about 30 MB) and save it unchanged.
    """
    url = cfg["load"]["url_template"].format(
        county_id = cfg["load"]["county_id"],
        building_type = cfg["load"]["building_type"]
    )
    
    response = requests.get(url, timeout=60)
    response.raise_for_status()
    
    path.write_bytes(response.content)


def check_weather_year(cfg: dict) -> None:
    """Warn if the load data and the solar/wind data come from different years.

    On a hot, sunny day the air conditioning runs hard AND the solar panels
    produce a lot. That link is lost if load and solar come from different years.
    """
    load_year = cfg["load"]["weather_year"]
    analysis_year = cfg["analysis"]["year"]
    
    if load_year != analysis_year:
        warnings.warn(f"Load year data {load_year} differs from main analysis year {analysis_year}. Outcome will be less realistic")
    


def clean_load(raw: pd.DataFrame) -> pd.DataFrame:
    """Turn the raw 15-minute county totals into hourly kWh for one average home.

    Returns a DataFrame with a UTC DatetimeIndex (each label is the START of the
    hour) and one column: load_kwh.
    """
    
    df = raw.copy()
    df["timestamp"] = pd.to_datetime(df["timestamp"])
    df["timestamp"] = df["timestamp"].dt.tz_localize("Etc/GMT+5")
    df["timestamp"] = df["timestamp"].dt.tz_convert("UTC")
    
    df["timestamp"] = df["timestamp"] - pd.Timedelta(minutes=15)
    df["kWh_per_home"] = df[ENERGY_COLUMN] / df["units_represented"]
    
    clean_df = pd.DataFrame(index=df["timestamp"], data={"load_kwh": df["kWh_per_home"].values})
    clean_df = clean_df.resample("h").sum(min_count=4)
    
    return clean_df
    
    


def validate_load(df: pd.DataFrame) -> None:
    """Raise ValueError with a clear message if the cleaned data looks wrong.
    """
    
    if "load_kwh" not in df.columns:
        raise ValueError("The 'load_kwh' column doesn't exist in data")
      
    if len(df) != 8760:
        raise ValueError(f"Wrong number of rows: {len(df)}")
      
    if df["load_kwh"].isna().sum() > 0:
        raise ValueError("There are missing or incomplete entries in the data")
      
    if df["load_kwh"].min() <= 0:
        raise ValueError("House is using no power for an hour")
      
    total = df["load_kwh"].sum()
    if total > MAX_ANNUAL_KWH or total < MIN_ANNUAL_KWH:
        raise ValueError(f"Yearly total of {total:.0f} kWh is outside the expected range")


def load_household(cfg: dict, force_download: bool = False) -> pd.DataFrame:
    """Return clean hourly household load, downloading the raw file only if needed.
    """
    check_weather_year(cfg)
    raw_load_data_path = raw_load_path(cfg)
    if not raw_load_data_path.exists() or force_download:
        download_load(cfg, raw_load_data_path)
    
    df_raw = pd.read_csv(raw_load_data_path, usecols=RAW_COLUMNS)
    df_clean = clean_load(df_raw)
    validate_load(df_clean)
    
    return df_clean


if __name__ == "__main__":
    cfg = load_config()
    load = load_household(cfg)
    print(load.head())
    print(load.describe().T)
    print("Yearly total (kWh):", round(load["load_kwh"].sum()))

    # Average use by hour of day, in Pacific Standard Time (UTC-8).
    pacific = load.tz_convert("Etc/GMT+8")
    print(pacific.groupby(pacific.index.hour)["load_kwh"].mean().round(2))
