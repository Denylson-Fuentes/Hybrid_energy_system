"""
Download and clean hourly measured wind speed at LAX from NOAA.

Purpose
-------
The NSRDB wind speed we already have is *modeled*. To judge whether an urban
wind turbine makes sense, we want *measured* wind from a real anemometer.
NOAA's Integrated Surface Database (ISD, also called "Global Hourly") has
airport weather observations going back decades.

Why this file is harder than fetch_solar.py
-------------------------------------------
The raw NOAA file is messy, the way real-world sensor data usually is:

  * It mixes several report types. We keep only FM-15: the routine hourly
    airport report (METAR), issued around :53 past every hour.
    (FM-12 = international synoptic reports, FM-16 = special reports issued
    when weather changes suddenly, SOD/SOM = daily/monthly summaries.)

  * All wind info is packed into ONE text column, WND, like "260,1,N,0062,1":
        position 0   direction in degrees        "260"   (999 = missing/variable)
        position 1   direction quality code      "1"
        position 2   observation type            "N" normal, "C" calm, "V" variable
        position 3   speed in m/s TIMES 10       "0062"  -> 6.2 m/s (9999 = missing)
        position 4   speed quality code          "1"

  * Quality codes: 2, 3, 6, 7 mean suspect or erroneous. Treat those as missing.

  * Timestamps are UTC, at :53, and a few hours are missing entirely.

Workflow
--------
    download raw CSV -> keep FM-15 rows -> parse WND -> round to the hour
    -> complete hourly index (missing hours become NaN) -> fill short gaps -> validate

Run it:  python -m src.data.fetch_wind
"""
import numpy as np
import pandas as pd
import requests
from pathlib import Path
from src.config import load_config, get_path


# Speed quality codes NOAA marks as suspect or erroneous.
BAD_QUALITY_CODES = {"2", "3", "6", "7"}

# Highest wind speed (m/s) we accept as physically plausible at a city airport.
# Anything above is a sensor error. (16 m/s ~ 36 mph is already a strong wind for LA.)
MAX_PLAUSIBLE_SPEED = 40.0


def station_id(cfg: dict) -> str:
    """Return the NOAA station id: the USAF and WBAN codes joined together.

    Example: "722950" + "23174" -> "72295023174"
    """
    usaf = cfg["wind_station"]["usaf"]
    wban = cfg["wind_station"]["wban"]
    
    return usaf+wban


def raw_wind_path(cfg: dict) -> Path:
    """Return where the raw NOAA file is saved, e.g. data/raw/noaa_72295023174_2022.csv

    Same idea as raw_solar_path. Put the station id AND the year in the name.
    """
    
    year = cfg["analysis"]["year"]
    sid = station_id(cfg)
    raw_dir = get_path(cfg, "raw")
    raw_wind_data_path = raw_dir / f"noaa_{sid}_{year}.csv"
    
    return raw_wind_data_path

def download_wind(cfg: dict, path: Path) -> None:
    """Download the raw NOAA CSV and save it to `path`, unchanged.

    Unlike pvlib, there is no helper library here: you make the web request yourself.

    Why save it unchanged? Raw data is your source of truth. If you later find a
    bug in your cleaning code, you fix the code and re-run, with no re-download.
    """
    
    url = cfg["wind_station"]["url_template"].format(
        year=cfg["analysis"]["year"], station=station_id(cfg)
    )
    
    response = requests.get(url, timeout=60)
    response.raise_for_status()
    
    path.write_bytes(response.content)
    
    

def parse_wind_field(wnd: pd.Series) -> pd.Series:
    """Turn the packed WND text column into wind speed in m/s.

    Example input:            Output:
        "260,1,N,0062,1"  ->   6.2
        "999,9,C,0000,1"  ->   0.0   (calm: a real measurement of zero wind)
        "260,1,N,9999,9"  ->   NaN   (missing)
        "260,1,N,0050,3"  ->   NaN   (bad quality code)

    TODO:
      - Split the strings on "," into separate columns
        (hint: wnd.str.split(",", expand=True)).
      - Take position 3 (speed) and position 4 (quality).
      - Convert speed to a number and divide by 10.
      - Set speed to NaN where the raw value is 9999 OR the quality code is in
        BAD_QUALITY_CODES (hint: .mask() or .where(), or boolean indexing with np.nan).
      - Return the speed Series (keep the same index as the input).
    """
    parts = wnd.str.split(",", expand=True)
    speed_ms = pd.to_numeric(parts[3])/10.0
    bad_speed = (parts[3] == "9999") | (parts[4].isin(BAD_QUALITY_CODES))
    speed = speed_ms.mask(bad_speed, np.nan)
    
    return speed
    
    
    
    


def clean_wind(raw: pd.DataFrame, year: int, max_gap_hours: int) -> pd.DataFrame:
    """Turn the raw NOAA table into one clean row per hour of `year` (UTC).

    Returns a DataFrame with a UTC DatetimeIndex and one column: wind_speed_ms.

    TODO, step by step:
      1. Keep only rows where REPORT_TYPE is "FM-15".
         Hint: .str.strip() first; NOAA pads some text fields with spaces.
      2. Convert DATE to datetime as UTC (pd.to_datetime(..., utc=True)).
      3. Round each timestamp to the nearest hour (:53 -> next hour) with .dt.round("h").
         Why round, not floor? A report at 00:53 describes conditions near 01:00.
      4. Build the DataFrame: index = rounded time, column wind_speed_ms = parse_wind_field(WND).
      5. Drop duplicate timestamps, keeping the first (hint: index.duplicated()).
      6. Reindex to a complete hourly range for the year:
             pd.date_range(f"{year}-01-01", periods=8760, freq="h", tz="UTC")
         Hours with no report now show up as NaN, so you can SEE the gaps.
      7. Fill short gaps only: .interpolate(limit=max_gap_hours, limit_direction="both").
         Filling a 2-hour gap by drawing a line between neighbors is reasonable;
         inventing a whole missing day is not, so long gaps stay NaN.

    Tip: print how many NaNs exist after step 6 and after step 7. Knowing how much
    of your data is filled in is something to report in your write-up.
    """
    
    df = raw[raw["REPORT_TYPE"].str.strip() == "FM-15"].copy()
    df['DATE'] = pd.to_datetime(df['DATE'], utc=True)
    df["DATE"] = df["DATE"].dt.round("h")
    df["wind_speed_ms"] = parse_wind_field(df["WND"])
    df = df.drop_duplicates(subset="DATE")
    dates = pd.date_range(start=f"{year}-01-01", periods=8760, freq="h", tz="UTC")
    df = df.set_index("DATE").reindex(dates)
    df["wind_speed_ms"] = df["wind_speed_ms"].interpolate(
        limit=max_gap_hours,
        limit_direction="both"
    )
    
    return df[["wind_speed_ms"]]


def validate_wind(df: pd.DataFrame) -> None:
    """Raise ValueError with a clear message if the cleaned data looks wrong.

    TODO: check that
      1. the column "wind_speed_ms" exists
      2. there are exactly 8760 rows
      3. no speed is negative or above MAX_PLAUSIBLE_SPEED (ignore NaNs: min()/max() do)
      4. at most 2% of hours are still missing after gap filling
         (hint: .isna().mean() gives the FRACTION missing)
    """
    
    if "wind_speed_ms" not in df.columns:
            raise ValueError("The columns 'wind_speed_ms' doesn't exist")
    row_count = len(df)
    negative_speed = df['wind_speed_ms'].min() < 0
    above_max_speed = df["wind_speed_ms"].max() > MAX_PLAUSIBLE_SPEED
    missing_timestamps = df["wind_speed_ms"].isna().mean()
    if row_count != 8760:
        raise ValueError(f"Row count is {row_count}")
    if negative_speed:
        raise ValueError("There are negative speed values")
    if above_max_speed:
        raise ValueError("There are above max wind speeds")
    if missing_timestamps > 0.02:
        raise ValueError("Missing more than 2 percent of hours in dataset")
    


def load_wind(cfg: dict, force_download: bool = False) -> pd.DataFrame:
    """Return clean hourly LAX wind, downloading the raw file only if needed.

    TODO:
      - path = raw_wind_path(cfg)
      - If the file is missing or force_download: download_wind(cfg, path)
      - Read the raw file. Only load what you need, and keep everything as text:
            pd.read_csv(path, usecols=["DATE", "REPORT_TYPE", "WND"], dtype=str)
        (dtype=str stops pandas turning "0062" into 62 and losing the format.)
      - clean_wind(...) using the year and cfg["wind_station"]["max_gap_fill_hours"]
      - validate_wind(df), then return df

    Notice the difference from load_solar: here we cache the RAW file and clean it
    every run. Cleaning takes under a second, and you can change the cleaning
    rules without re-downloading.
    """
    raw_data_path = raw_wind_path(cfg)
    if not raw_data_path.exists() or force_download:
        download_wind(cfg, raw_data_path)
    
    df_raw = pd.read_csv(raw_data_path, usecols=["DATE", "REPORT_TYPE", "WND"], dtype=str)
    
    df = clean_wind(df_raw, year=cfg["analysis"]["year"], max_gap_hours=cfg["wind_station"]["max_gap_fill_hours"])
    validate_wind(df)
    return df


if __name__ == "__main__":
    cfg = load_config()
    wind = load_wind(cfg)
    print(wind.head())
    print(wind.describe().T)
