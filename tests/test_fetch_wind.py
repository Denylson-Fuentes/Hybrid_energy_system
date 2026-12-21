"""
Tests for src/data/fetch_wind.py.

All offline: small hand-made NOAA-style tables, no downloads.
"""
import numpy as np
import pandas as pd
import pytest

from src.config import load_config
from src.data.fetch_wind import (
    clean_wind,
    parse_wind_field,
    raw_wind_path,
    station_id,
    validate_wind,
)


# ---------- helpers ----------

def make_fake_raw(year: int = 2022, speed_code: str = "0050") -> pd.DataFrame:
    """A year of hourly FM-15 reports at :53, plus some FM-12 rows that must be ignored."""
    times = pd.date_range(f"{year - 1}-12-31 23:53", periods=8760, freq="h")
    fm15 = pd.DataFrame({
        "DATE": times.strftime("%Y-%m-%dT%H:%M:%S"),
        "REPORT_TYPE": "FM-15",
        "WND": f"260,1,N,{speed_code},1",
    })
    # Synoptic reports every 6 hours with a very different speed (20 m/s).
    fm12 = pd.DataFrame({
        "DATE": pd.date_range(f"{year}-01-01", periods=100, freq="6h").strftime("%Y-%m-%dT%H:%M:%S"),
        "REPORT_TYPE": "FM-12",
        "WND": "260,1,N,0200,1",
    })
    return pd.concat([fm15, fm12], ignore_index=True)


def make_fake_clean(n_rows: int = 8760) -> pd.DataFrame:
    index = pd.date_range("2022-01-01", periods=n_rows, freq="h", tz="UTC")
    return pd.DataFrame({"wind_speed_ms": np.full(n_rows, 3.0)}, index=index)


# ---------- station id and path ----------

def test_station_id_joins_codes():
    assert station_id(load_config()) == "72295023174"


def test_raw_wind_path_has_station_and_year():
    cfg = load_config()
    path = raw_wind_path(cfg)
    assert "72295023174" in path.name
    assert str(cfg["analysis"]["year"]) in path.name
    assert path.parent.name == "raw"


# ---------- parse_wind_field ----------

def test_parse_normal_reading():
    assert parse_wind_field(pd.Series(["260,1,N,0062,1"])).iloc[0] == pytest.approx(6.2)


def test_parse_calm_is_zero_not_missing():
    assert parse_wind_field(pd.Series(["999,9,C,0000,1"])).iloc[0] == 0.0


def test_parse_missing_9999_is_nan():
    assert np.isnan(parse_wind_field(pd.Series(["260,1,N,9999,9"])).iloc[0])


def test_parse_bad_quality_is_nan():
    assert np.isnan(parse_wind_field(pd.Series(["260,1,N,0050,3"])).iloc[0])


# ---------- clean_wind ----------

def test_clean_keeps_only_fm15_and_makes_full_utc_year():
    df = clean_wind(make_fake_raw(), year=2022, max_gap_hours=3)
    assert len(df) == 8760
    assert str(df.index.tz) == "UTC"
    assert df.index[0] == pd.Timestamp("2022-01-01 00:00", tz="UTC")
    # If FM-12 rows (20 m/s) leaked in, the max would be 20.
    assert df["wind_speed_ms"].max() == pytest.approx(5.0)


def test_clean_fills_short_gap_but_not_long_gap():
    raw = make_fake_raw()
    fm15 = raw["REPORT_TYPE"] == "FM-15"
    idx = raw.index[fm15]
    raw = raw.drop(idx[100:102])   # 2-hour gap  -> should be filled
    raw = raw.drop(idx[500:510])   # 10-hour gap -> partly left missing
    df = clean_wind(raw, year=2022, max_gap_hours=3)
    assert df["wind_speed_ms"].iloc[100:102].notna().all()
    assert df["wind_speed_ms"].iloc[500:510].isna().any()


# ---------- validate_wind ----------

def test_validate_accepts_good_data():
    validate_wind(make_fake_clean())


def test_validate_rejects_wrong_row_count():
    with pytest.raises(ValueError):
        validate_wind(make_fake_clean(n_rows=500))


def test_validate_rejects_impossible_speed():
    df = make_fake_clean()
    df.iloc[0, 0] = 99.0
    with pytest.raises(ValueError):
        validate_wind(df)


def test_validate_rejects_too_many_missing():
    df = make_fake_clean()
    df.iloc[:500, 0] = np.nan   # ~5.7% missing
    with pytest.raises(ValueError):
        validate_wind(df)
