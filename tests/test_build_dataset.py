"""
Tests for src/data/build_dataset.py.

All offline. The fake tables copy the clocks of the real sources: solar at :30 in
UTC-8, wind on the hour in UTC, load from 2018 in UTC.
"""
import numpy as np
import pandas as pd
import pytest

from src.config import load_config
from src.data.build_dataset import (
    DATASET_COLUMNS,
    combine,
    dataset_path,
    hourly_index,
    prepare_solar,
    to_local_year,
    validate_dataset,
)

YEAR = 2022


# ---------- helpers ----------

def make_solar() -> pd.DataFrame:
    """Sunlight that peaks in the hour from 12:00 to 13:00 Pacific."""
    index = pd.date_range(f"{YEAR}-01-01 00:30", periods=8760, freq="h", tz="Etc/GMT+8")
    sun = np.clip(1000 - 150 * np.abs(index.hour - 12), 0, None).astype(float)
    return pd.DataFrame({
        "Year": YEAR,  # an extra column that must be dropped
        "ghi": sun, "dni": sun, "dhi": sun / 10,
        "temp_air": 20.0, "wind_speed": 2.0,
    }, index=index)


def make_wind() -> pd.DataFrame:
    """Each value is its own UTC hour, so a shifted clock is easy to spot."""
    index = pd.date_range(f"{YEAR}-01-01", periods=8760, freq="h", tz="UTC")
    return pd.DataFrame({"wind_speed_ms": index.hour.astype(float)}, index=index)


def make_load() -> pd.DataFrame:
    """Each value is its own UTC hour plus 1."""
    index = pd.date_range("2018-01-01 05:00", periods=8760, freq="h", tz="UTC")
    return pd.DataFrame({"load_kwh": index.hour + 1.0}, index=index)


def make_combined() -> pd.DataFrame:
    """A correct finished table, built without using combine()."""
    index = pd.date_range(f"{YEAR}-01-01", periods=8760, freq="h", tz="Etc/GMT+8")
    df = pd.DataFrame(1.0, index=index, columns=DATASET_COLUMNS)
    df["ghi"] = np.clip(1000 - 150 * np.abs(index.hour - 12), 0, None).astype(float)
    return df


def local(text: str) -> pd.Timestamp:
    return pd.Timestamp(text, tz="Etc/GMT+8")


# ---------- path and index ----------

def test_dataset_path_is_in_processed_folder():
    cfg = load_config()
    path = dataset_path(cfg)
    assert path.parent.name == "processed"
    assert str(cfg["analysis"]["year"]) in path.name


def test_hourly_index_covers_the_pacific_year():
    index = hourly_index(YEAR)
    assert len(index) == 8760
    assert index[0] == local("2022-01-01 00:00")
    assert index[-1] == local("2022-12-31 23:00")


def test_dataset_path_is_a_csv():
    cfg = load_config()
    path = dataset_path(cfg)
    assert path.suffix == ".csv"
    
    
# ---------- to_local_year ----------

def test_local_year_moves_2018_load_to_target_year_without_gaps():
    df = to_local_year(make_load(), YEAR)
    assert df.index.equals(hourly_index(YEAR))


def test_local_year_moves_early_utc_hours_to_december():
    df = to_local_year(make_wind(), YEAR)
    # 2022-01-01 03:00 UTC is 19:00 on December 31 in LA.
    assert df["wind_speed_ms"].loc[local("2022-12-31 19:00")] == 3.0


def test_local_year_does_not_change_its_input():
    wind = make_wind()
    to_local_year(wind, YEAR)
    pd.testing.assert_frame_equal(wind, make_wind())


# ---------- prepare_solar ----------

def test_prepare_solar_labels_the_start_of_the_hour():
    df = prepare_solar(make_solar())
    assert df.index[0] == local("2022-01-01 00:00")
    assert df.index[-1] == local("2022-12-31 23:00")


def test_prepare_solar_keeps_and_renames_columns():
    df = prepare_solar(make_solar())
    assert set(df.columns) == {"ghi", "dni", "dhi", "temp_air", "wind_nsrdb_ms"}


# ---------- combine ----------

def test_combine_has_all_hours_and_columns():
    df = combine(make_solar(), make_wind(), make_load(), YEAR)
    assert list(df.columns) == DATASET_COLUMNS
    assert len(df) == 8760
    assert df.isna().sum().sum() == 0


def test_combine_puts_every_source_on_the_same_clock():
    row = combine(make_solar(), make_wind(), make_load(), YEAR).loc[local("2022-06-01 12:00")]
    assert row["ghi"] == 1000.0       # the fake sun peaks at 12:00 Pacific
    assert row["wind_lax_ms"] == 20.0  # 12:00 Pacific is 20:00 UTC
    assert row["load_kwh"] == 21.0     # 20:00 UTC, plus 1


# ---------- validate_dataset ----------

def test_validate_accepts_good_data():
    validate_dataset(make_combined(), YEAR)


def test_validate_rejects_missing_column():
    with pytest.raises(ValueError):
        validate_dataset(make_combined().drop(columns=["load_kwh"]), YEAR)


def test_validate_rejects_wrong_year():
    with pytest.raises(ValueError):
        validate_dataset(make_combined(), 2021)


def test_validate_rejects_missing_values():
    df = make_combined()
    df.iloc[10, 5] = np.nan
    with pytest.raises(ValueError):
        validate_dataset(df, YEAR)


def test_validate_rejects_sun_at_the_wrong_hour():
    df = make_combined()
    df["ghi"] = np.roll(df["ghi"].to_numpy(), 8)  # a forgotten UTC conversion
    with pytest.raises(ValueError):
        validate_dataset(df, YEAR)

def test_validate_rejects_duplicate_rows():
    df = make_combined()
    merged_df = pd.concat([df, df])
    with pytest.raises(ValueError):
        validate_dataset(merged_df, YEAR)