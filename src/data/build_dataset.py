"""
Join solar, wind and household load into one clean hourly table.

Purpose
-------
Every later phase (analysis, production models, scenarios) starts from this one
table: one row per hour, one column per measurement, all on the same clock.

The problem to solve
--------------------
The three sources describe the same hours in different ways:

    source   time zone   label                  year
    solar    UTC-8       middle of hour (:30)   analysis.year
    wind     UTC         on the hour            analysis.year
    load     UTC         start of hour          load.weather_year

If we get this wrong, nothing crashes. The sun would just "shine" at the wrong
hour, and every result after that would be quietly wrong.

The shared clock
----------------
Pacific STANDARD Time (UTC-8) all year, labelled by the START of the hour.
No daylight saving means no missing or repeated hours in March and November.

Output columns
--------------
    ghi, dni, dhi     sunlight (W/m^2)
    temp_air          air temperature (deg C)
    wind_nsrdb_ms     modeled wind at the downtown site (m/s), conservative case
    wind_lax_ms       measured wind at LAX (m/s), optimistic coastal case
    load_kwh          electricity used by an average home (kWh)

Run it:  python -m src.data.build_dataset
"""

import pandas as pd
from pathlib import Path
from src.config import load_config, get_path
from src.data.fetch_wind import load_wind
from src.data.fetch_solar import load_solar
from src.data.fetch_load import load_household


# UTC-8 all year. Remember: the sign in these names is reversed.
LOCAL_TZ = "Etc/GMT+8"

DATASET_COLUMNS = [
    "ghi", "dni", "dhi", "temp_air", "wind_nsrdb_ms", "wind_lax_ms", "load_kwh",
]


def dataset_path(cfg: dict) -> Path:
    """Return where the finished table is saved, e.g. data/processed/hourly_2022.csv
    """
    year = cfg["analysis"]["year"]
    processed_path = get_path(cfg, "processed")
    processed_data_path = processed_path / f"hourly_{year}.csv"
    
    return processed_data_path


def hourly_index(year: int) -> pd.DatetimeIndex:
    """Return the 8760 hours of `year` on the shared clock.
    """
    
    dates = pd.date_range(start=f"{year}-01-01", periods=8760, freq="h", tz=LOCAL_TZ)
    
    return dates
    


def to_local_year(df: pd.DataFrame, year: int) -> pd.DataFrame:
    """Move a table onto the shared clock and relabel every row with `year`.

    Two problems, one function:
      - Load is from 2018, but the table is for analysis.year.
      - A UTC year is not a Pacific year. The first 8 hours of the UTC year are
        still December 31 of the year before in LA.

    Example with year=2022:
        2022-01-01 03:00 UTC  =  2021-12-31 19:00 Pacific  ->  2022-12-31 19:00

    Those few hours move from one end of the year to the other. That is a small
    approximation (at most 8 of 8760 hours), and it leaves no gaps.
    """
    
    df = df.tz_convert(LOCAL_TZ)
    df.index = df.index.map(lambda ts: ts.replace(year=year))
    sorted_df = df.sort_index()
    
    return sorted_df

def prepare_solar(solar: pd.DataFrame) -> pd.DataFrame:
    """Keep the solar columns we need and label each row by the start of its hour.
    """
    
    df = solar[["ghi", "dni", "dhi", "temp_air", "wind_speed"]].copy()
    df = df.rename(columns={"wind_speed": "wind_nsrdb_ms"})
    df.index = df.index.floor("h")
    
    return df


def combine(
    solar: pd.DataFrame, wind: pd.DataFrame, load: pd.DataFrame, year: int
) -> pd.DataFrame:
    """Join the three sources into one table with DATASET_COLUMNS.
    """
    
    solar_df = prepare_solar(solar)
    wind_df = wind.rename(columns={"wind_speed_ms" : "wind_lax_ms"})
    
    solar_local_df = to_local_year(solar_df, year)
    wind_local_df = to_local_year(wind_df, year)
    load_local_df = to_local_year(load, year)
    
    merged_df = pd.concat([solar_local_df, wind_local_df, load_local_df], axis=1)
    
    return merged_df[DATASET_COLUMNS]
    
    


def validate_dataset(df: pd.DataFrame, year: int) -> None:
    """Raise ValueError with a clear message if the joined table looks wrong.
    """
    
    missing_cols = [col for col in DATASET_COLUMNS if col not in df.columns]
    if missing_cols:
        raise ValueError(f"There are missing columns from the merged dataset: {missing_cols}")
    
    index_matches = df.index.equals(hourly_index(year))
    if not index_matches:
        raise ValueError(
            f"Expected 8760 hours of {year}, but found {len(df)} rows from {df.index.min()} to {df.index.max()}"
        )
    
    if df.isna().sum().sum() != 0:
        raise ValueError("Dataset are missing values")
    
    peak = df.groupby(df.index.hour)["ghi"].mean().idxmax()
    if peak != 11 and peak != 12:
        raise ValueError(f"Sun peaks at hour {peak}, expected 11 or 12")



def build_dataset(cfg: dict) -> pd.DataFrame:
    """Load all three sources, join them, validate, save and return the table.

    TODO: call load_solar, load_wind and load_household, then combine, validate,
    and save with to_csv. Validate before saving, as in load_solar.

    There is no cache check here. Rebuilding is quick, and it guarantees the
    table always matches your current cleaning code.
    """
    
    solar_df = load_solar(cfg=cfg)
    wind_df = load_wind(cfg=cfg)
    household_df = load_household(cfg=cfg)
    
    full_df = combine(solar=solar_df, wind=wind_df, load=household_df, year=cfg["analysis"]["year"])
    
    validate_dataset(df=full_df, year=cfg["analysis"]["year"])
    
    full_df.to_csv(path_or_buf=dataset_path(cfg))
    
    return full_df


if __name__ == "__main__":
    cfg = load_config()
    data = build_dataset(cfg)
    print(data.head())
    print(data.describe().T)

    # The average day: is the sun strong when the home needs power? Is the wind?
    print(data.groupby(data.index.hour).mean().round(2))
