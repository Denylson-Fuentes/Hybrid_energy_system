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

# TODO (imports): you will need
#   - pandas and Path
#   - load_config, get_path   from src.config
#   - load_solar, load_wind, load_household   from your three fetch modules


# UTC-8 all year. Remember: the sign in these names is reversed.
LOCAL_TZ = "Etc/GMT+8"

DATASET_COLUMNS = [
    "ghi", "dni", "dhi", "temp_air", "wind_nsrdb_ms", "wind_lax_ms", "load_kwh",
]


def dataset_path(cfg: dict) -> Path:
    """Return where the finished table is saved, e.g. data/processed/hourly_2022.csv

    TODO: note the folder: "processed", not "raw". This is our own finished product.
    """
    raise NotImplementedError


def hourly_index(year: int) -> pd.DatetimeIndex:
    """Return the 8760 hours of `year` on the shared clock.

    TODO: use pd.date_range, as in clean_wind, but with tz=LOCAL_TZ.
    """
    raise NotImplementedError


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

    TODO:
      1. df = df.tz_convert(LOCAL_TZ)     (this returns a new table)
      2. Replace the year in every index label. One timestamp is changed with
         ts.replace(year=year), and df.index.map(...) applies a function to each.
      3. Sort by the index and return the table.
    """
    raise NotImplementedError


def prepare_solar(solar: pd.DataFrame) -> pd.DataFrame:
    """Keep the solar columns we need and label each row by the start of its hour.

    TODO:
      1. Select ghi, dni, dhi, temp_air and wind_speed (add .copy()).
      2. Rename wind_speed to wind_nsrdb_ms.
      3. Move the labels from :30 to :00 with df.index.floor("h").

    Think about it: in clean_wind we ROUNDED the times. Why must we FLOOR here?
    """
    raise NotImplementedError


def combine(
    solar: pd.DataFrame, wind: pd.DataFrame, load: pd.DataFrame, year: int
) -> pd.DataFrame:
    """Join the three sources into one table with DATASET_COLUMNS.

    TODO:
      1. Run prepare_solar on the solar table.
      2. Rename the wind column wind_speed_ms to wind_lax_ms.
      3. Run to_local_year on all three tables.
      4. Join them side by side: pd.concat([...], axis=1). Rows are matched by timestamp.
      5. Return the columns in the order of DATASET_COLUMNS.
    """
    raise NotImplementedError


def validate_dataset(df: pd.DataFrame, year: int) -> None:
    """Raise ValueError with a clear message if the joined table looks wrong.

    TODO: check that
      1. every column in DATASET_COLUMNS exists
      2. the index is exactly hourly_index(year)   (hint: df.index.equals(...))
      3. there are no missing values
      4. the sun peaks at the right time: average ghi by hour of day must be
         highest at hour 11 or 12
         (hint: df.groupby(df.index.hour)["ghi"].mean().idxmax())

    Check 4 is the important one. In LA the sun is highest just before noon,
    standard time. If it peaks at 4 or 20 instead, a time zone went wrong.
    """
    raise NotImplementedError


def build_dataset(cfg: dict) -> pd.DataFrame:
    """Load all three sources, join them, validate, save and return the table.

    TODO: call load_solar, load_wind and load_household, then combine, validate,
    and save with to_csv. Validate before saving, as in load_solar.

    There is no cache check here. Rebuilding is quick, and it guarantees the
    table always matches your current cleaning code.
    """
    raise NotImplementedError


if __name__ == "__main__":
    cfg = load_config()
    data = build_dataset(cfg)
    print(data.head())
    print(data.describe().T)

    # The average day: is the sun strong when the home needs power? Is the wind?
    print(data.groupby(data.index.hour).mean().round(2))
