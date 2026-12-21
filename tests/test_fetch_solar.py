"""
Tests for src/data/fetch_solar.py.

These run offline: they use small fake DataFrames instead of calling the API,
so they are fast and never use up your API quota.
"""
import numpy as np
import pandas as pd
import pytest

from src.config import load_config
from src.data.fetch_solar import REQUIRED_COLUMNS, raw_solar_path, validate_solar


def make_fake_solar(n_rows: int = 8760) -> pd.DataFrame:
    """A year of hourly, valid-looking solar data."""
    index = pd.date_range("2022-01-01", periods=n_rows, freq="h")
    data = {col: np.full(n_rows, 100.0) for col in REQUIRED_COLUMNS}
    return pd.DataFrame(data, index=index)


def test_raw_solar_path_includes_year_and_is_in_raw_folder():
    cfg = load_config()
    path = raw_solar_path(cfg)
    assert str(cfg["analysis"]["year"]) in path.name
    assert path.parent.name == "raw"


def test_validate_accepts_good_data():
    validate_solar(make_fake_solar())  # should not raise


def test_validate_rejects_missing_column():
    df = make_fake_solar().drop(columns=["ghi"])
    with pytest.raises(ValueError):
        validate_solar(df)


def test_validate_rejects_wrong_row_count():
    with pytest.raises(ValueError):
        validate_solar(make_fake_solar(n_rows=100))


def test_validate_rejects_missing_values():
    df = make_fake_solar()
    df.iloc[10, 0] = np.nan
    with pytest.raises(ValueError):
        validate_solar(df)


def test_validate_rejects_negative_irradiance():
    df = make_fake_solar()
    df.loc[df.index[5], "dni"] = -1.0
    with pytest.raises(ValueError):
        validate_solar(df)
