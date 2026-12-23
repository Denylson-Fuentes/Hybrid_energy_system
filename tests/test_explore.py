"""
Tests for src/analysis/explore.py.

All offline. The tables are tiny, so you can check every expected number by hand.
"""
import matplotlib

matplotlib.use("Agg")  # draw without opening a window

import matplotlib.pyplot as plt
import pandas as pd
import pytest

from src.analysis import explore
from src.analysis.explore import (
    cube_factor,
    daily_profile,
    is_dark,
    load_dataset,
    needs_power,
    plot_daily_profile,
    wind_summary,
    windy_share,
)
from src.config import load_config
from src.data.build_dataset import DATASET_COLUMNS, hourly_index


# ---------- helpers ----------

def make_small() -> pd.DataFrame:
    """Eight hours. Median load is 1.5, so hours 4 to 7 need power.

    Hours 0, 1, 5, 6 and 7 are dark. Dark AND needing power: hours 5, 6 and 7.
    """
    index = pd.date_range("2022-01-01", periods=8, freq="h", tz="Etc/GMT+8")
    return pd.DataFrame({
        "ghi":           [0, 0, 500, 500, 500, 0, 0, 0],
        "load_kwh":      [1, 1, 1, 1, 2, 2, 2, 2],
        "wind_lax_ms":   [0, 0, 0, 0, 0, 4, 4, 0],
        "wind_nsrdb_ms": [2, 2, 2, 2, 2, 2, 2, 2],
    }, index=index).astype(float)


def make_year() -> pd.DataFrame:
    """A full year in which every column holds its own hour of the day."""
    index = hourly_index(2022)
    return pd.DataFrame({c: index.hour.astype(float) for c in DATASET_COLUMNS}, index=index)


# ---------- load_dataset ----------

def test_load_dataset_restores_the_saved_table(tmp_path, monkeypatch):
    path = tmp_path / "hourly.csv"
    make_year().to_csv(path)
    monkeypatch.setattr(explore, "dataset_path", lambda cfg: path)
    df = load_dataset(load_config())
    assert list(df.columns) == DATASET_COLUMNS
    assert df.index.equals(hourly_index(2022))
    assert str(df.index.tz) == "Etc/GMT+8"


def test_load_dataset_missing_file_names_the_command(tmp_path, monkeypatch):
    monkeypatch.setattr(explore, "dataset_path", lambda cfg: tmp_path / "nothing.csv")
    with pytest.raises(FileNotFoundError, match="src.data.build_dataset"):
        load_dataset(load_config())


# ---------- daily_profile ----------

def test_daily_profile_has_24_hours_with_the_right_averages():
    profile = daily_profile(make_year())
    assert list(profile.index) == list(range(24))
    assert profile.loc[15, "ghi"] == pytest.approx(15.0)


# ---------- masks ----------

def test_is_dark():
    assert is_dark(make_small(), dark_ghi=10).tolist() == [
        True, True, False, False, False, True, True, True]


def test_needs_power():
    assert needs_power(make_small()).tolist() == [False] * 4 + [True] * 4


# ---------- windy_share ----------

def test_windy_share_counts_the_boundary_as_windy():
    assert windy_share(pd.Series([1.0, 2.9, 3.0, 5.0]), cut_in=3.0) == pytest.approx(0.5)


def test_windy_share_rejects_empty_input():
    with pytest.raises(ValueError):
        windy_share(pd.Series([], dtype=float), cut_in=3.0)


# ---------- cube_factor ----------

def test_cube_factor_is_one_for_steady_wind():
    assert cube_factor(pd.Series([4.0, 4.0, 4.0])) == pytest.approx(1.0)


def test_cube_factor_matches_the_docstring_example():
    assert cube_factor(pd.Series([0.0, 10.0])) == pytest.approx(4.0)


# ---------- wind_summary ----------

def test_wind_summary_values():
    table = wind_summary(make_small(), dark_ghi=10, cut_in=3.0)
    assert list(table.index) == ["wind_lax_ms", "wind_nsrdb_ms"]
    assert list(table.columns) == ["mean_ms", "windy_all", "windy_when_needed", "cube_factor"]
    lax = table.loc["wind_lax_ms"]
    assert lax["mean_ms"] == pytest.approx(1.0)
    assert lax["windy_all"] == pytest.approx(2 / 8)
    assert lax["windy_when_needed"] == pytest.approx(2 / 3)  # hours 5 and 6 of 5, 6, 7
    assert lax["cube_factor"] == pytest.approx(16.0)
    assert table.loc["wind_nsrdb_ms", "windy_all"] == 0


# ---------- plot_daily_profile ----------

def test_plot_has_three_labelled_charts():
    fig = plot_daily_profile(daily_profile(make_year()))
    try:
        assert len(fig.axes) == 3
        assert all(ax.get_ylabel() for ax in fig.axes)
        assert [len(ax.lines) for ax in fig.axes] == [1, 2, 1]
        assert fig.axes[1].get_legend() is not None
        assert fig.axes[2].get_xlabel()
    finally:
        plt.close(fig)
