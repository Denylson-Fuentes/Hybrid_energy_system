"""
Tests for src/data/fetch_load.py.

All offline: a small hand-made ResStock-style table, no downloads.
"""
import warnings

import numpy as np
import pandas as pd
import pytest

from src.config import load_config
from src.data.fetch_load import (
    check_weather_year,
    clean_load,
    raw_load_path,
    validate_load,
)

ENERGY = "out.electricity.total.energy_consumption"
N_HOMES = 1000.0


# ---------- helpers ----------

def make_fake_raw() -> pd.DataFrame:
    """A year of 15-minute data where hours alternate between 1.0 and 2.0 kWh per home."""
    times = pd.date_range("2018-01-01 00:15", periods=35040, freq="15min")
    quarters = np.tile([0.1, 0.2, 0.3, 0.4, 0.2, 0.4, 0.6, 0.8], 35040 // 8)
    return pd.DataFrame({
        "timestamp": times.strftime("%Y-%m-%d %H:%M:%S"),
        "units_represented": N_HOMES,
        ENERGY: quarters * N_HOMES,
    })


def make_fake_clean(n_rows: int = 8760, kwh: float = 1.0) -> pd.DataFrame:
    index = pd.date_range("2018-01-01 05:00", periods=n_rows, freq="h", tz="UTC")
    return pd.DataFrame({"load_kwh": np.full(n_rows, kwh)}, index=index)


# ---------- path and year check ----------

def test_raw_load_path_describes_the_data():
    path = raw_load_path(load_config())
    assert "g0600370" in path.name
    assert "single-family_detached" in path.name
    assert "2018" in path.name
    assert path.parent.name == "raw"


def test_different_years_give_a_warning():
    cfg = {"load": {"weather_year": 2018}, "analysis": {"year": 2022}}
    with pytest.warns(UserWarning, match="2018"):
        check_weather_year(cfg)


def test_same_year_gives_no_warning():
    cfg = {"load": {"weather_year": 2018}, "analysis": {"year": 2018}}
    with warnings.catch_warnings():
        warnings.simplefilter("error")  # turn any warning into a failure
        check_weather_year(cfg)


# ---------- clean_load ----------

def test_clean_returns_one_column_and_8760_hours():
    df = clean_load(make_fake_raw())
    assert list(df.columns) == ["load_kwh"]
    assert len(df) == 8760


def test_clean_converts_eastern_time_to_utc():
    df = clean_load(make_fake_raw())
    assert str(df.index.tz) == "UTC"
    # Midnight Eastern Standard Time is 05:00 UTC.
    assert df.index[0] == pd.Timestamp("2018-01-01 05:00", tz="UTC")


def test_clean_sums_the_right_quarters_per_home():
    df = clean_load(make_fake_raw())
    # Wrong if the 15-minute shift, the sum or the division by homes is missing.
    assert df["load_kwh"].iloc[0] == pytest.approx(1.0)
    assert df["load_kwh"].iloc[1] == pytest.approx(2.0)


def test_clean_does_not_hide_missing_data():
    raw = make_fake_raw()
    raw.loc[0:3, ENERGY] = np.nan  # the whole first hour
    df = clean_load(raw)
    assert np.isnan(df["load_kwh"].iloc[0])


# ---------- validate_load ----------

def test_validate_accepts_good_data():
    validate_load(make_fake_clean())


def test_validate_rejects_missing_column():
    with pytest.raises(ValueError):
        validate_load(make_fake_clean().rename(columns={"load_kwh": "other"}))


def test_validate_rejects_wrong_row_count():
    # 8000 hours of 1 kWh is a plausible yearly total, so only the row count is wrong.
    with pytest.raises(ValueError):
        validate_load(make_fake_clean(n_rows=8000))


def test_validate_rejects_missing_values():
    df = make_fake_clean()
    df.iloc[10, 0] = np.nan
    with pytest.raises(ValueError):
        validate_load(df)


def test_validate_rejects_zero_load():
    df = make_fake_clean()
    df.iloc[10, 0] = 0.0
    with pytest.raises(ValueError):
        validate_load(df)


def test_validate_rejects_county_total():
    with pytest.raises(ValueError):
        validate_load(make_fake_clean(kwh=1_700_000.0))
