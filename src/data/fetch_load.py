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

# TODO (imports): the same ones as fetch_wind.py, except numpy.
# Also add `warnings` (built into Python) for check_weather_year().


ENERGY_COLUMN = "out.electricity.total.energy_consumption"
RAW_COLUMNS = ["timestamp", "units_represented", ENERGY_COLUMN]

# Plausible yearly electricity use (kWh) for an average detached house.
MIN_ANNUAL_KWH = 3_000
MAX_ANNUAL_KWH = 20_000


def raw_load_path(cfg: dict) -> Path:
    """Return e.g. data/raw/resstock_g0600370_single-family_detached_2018.csv

    TODO: build the name from county_id, building_type and weather_year,
    all in cfg["load"].
    """
    raise NotImplementedError


def download_load(cfg: dict, path: Path) -> None:
    """Download the raw ResStock CSV (about 30 MB) and save it unchanged.

    TODO: same steps as download_wind. The url_template in cfg["load"] needs
    county_id and building_type.
    """
    raise NotImplementedError


def check_weather_year(cfg: dict) -> None:
    """Warn if the load data and the solar/wind data come from different years.

    On a hot, sunny day the air conditioning runs hard AND the solar panels
    produce a lot. That link is lost if load and solar come from different years.

    TODO: if cfg["load"]["weather_year"] differs from cfg["analysis"]["year"],
    call warnings.warn("...") with a message that names both years.

    Why warn and not raise? The code still works; the result is just less realistic.
    """
    raise NotImplementedError


def clean_load(raw: pd.DataFrame) -> pd.DataFrame:
    """Turn the raw 15-minute county totals into hourly kWh for one average home.

    Returns a DataFrame with a UTC DatetimeIndex (each label is the START of the
    hour) and one column: load_kwh.

    TODO, step by step:
      1. Convert "timestamp" to datetime with pd.to_datetime.
      2. Declare the zone it is already in: .dt.tz_localize("Etc/GMT+5").
         Careful: the sign in these names is reversed, so GMT+5 means UTC-5.
      3. Convert to UTC: .dt.tz_convert("UTC").
         (localize = "this clock is Eastern"; convert = "show the same moment in UTC")
      4. Subtract pd.Timedelta(minutes=15) so each label marks the period START.
      5. Divide the energy column by units_represented to get kWh per home.
      6. Build a DataFrame with a load_kwh column and the timestamps as its index.
      7. Add up the four quarter-hours: .resample("h").sum(min_count=4)

    Think about it:
      - Why sum in step 7, and not take the mean? (kWh is an amount, not a rate.)
      - What does a plain .sum() return if all four values are NaN? Try it.
        That is why we use min_count=4.
    """
    raise NotImplementedError


def validate_load(df: pd.DataFrame) -> None:
    """Raise ValueError with a clear message if the cleaned data looks wrong.

    TODO: check that
      1. the column "load_kwh" exists
      2. there are exactly 8760 rows
      3. there are no missing values
      4. every hour is above 0 (a home always uses some power, e.g. the fridge)
      5. the yearly total is between MIN_ANNUAL_KWH and MAX_ANNUAL_KWH

    Check 5 catches unit mistakes, such as forgetting to divide by the number of homes.
    """
    raise NotImplementedError


def load_household(cfg: dict, force_download: bool = False) -> pd.DataFrame:
    """Return clean hourly household load, downloading the raw file only if needed.

    TODO:
      - Call check_weather_year(cfg).
      - Then use the same structure as load_wind: path, download if needed,
        read, clean, validate, return.
      - Read with usecols=RAW_COLUMNS, but WITHOUT dtype=str. Here we want numbers.
    """
    raise NotImplementedError


if __name__ == "__main__":
    cfg = load_config()
    load = load_household(cfg)
    print(load.head())
    print(load.describe().T)
    print("Yearly total (kWh):", round(load["load_kwh"].sum()))

    # Average use by hour of day, in Pacific Standard Time (UTC-8).
    pacific = load.tz_convert("Etc/GMT+8")
    print(pacific.groupby(pacific.index.hour)["load_kwh"].mean().round(2))
