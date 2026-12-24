"""Tests for src/models/wind.py. Every expected number can be checked by hand."""
import copy

import pandas as pd
import pytest

from src.config import load_config
from src.models.wind import (
    BETZ_LIMIT,
    claim_check,
    required_efficiency,
    turbine_energy_kwh,
    wind_at_height,
    wind_energy_kwh,
)


def series(*values) -> pd.Series:
    return pd.Series(values, dtype=float)


# ---------- wind_at_height ----------

def test_same_height_changes_nothing():
    assert wind_at_height(series(5), 10, 10, 0.25).iloc[0] == pytest.approx(5.0)


def test_height_follows_the_power_law():
    # 32 m is 16 times 2 m, and 16 ** 0.25 = 2
    assert wind_at_height(series(3), 2, 32, 0.25).iloc[0] == pytest.approx(6.0)


def test_lower_is_slower():
    assert wind_at_height(series(5), 10, 8, 0.25).iloc[0] < 5.0


# ---------- wind_energy_kwh ----------

def test_wind_energy_matches_the_formula_in_kwh():
    # 0.5 * 1.2 * 2 * 10 ** 3 = 1200 W for one hour = 1.2 kWh
    assert wind_energy_kwh(series(10), 2.0, 1.2).iloc[0] == pytest.approx(1.2)


def test_double_speed_gives_eight_times_the_energy():
    energy = wind_energy_kwh(series(4, 8), 1.0, 1.225)
    assert energy.iloc[1] == pytest.approx(8 * energy.iloc[0])


# ---------- turbine_energy_kwh ----------

def test_turbine_follows_its_operating_range():
    speed = series(2.9, 3, 10, 12, 20, 20.1)
    energy = turbine_energy_kwh(speed, 2.0, 1.2, efficiency=0.5, cut_in=3, rated=10, cut_out=20)
    # At 3 m/s: 0.5 * 1.2 * 2 * 27 / 1000 * 0.5 = 0.0162.  At 10 m/s: 0.6.
    assert energy.tolist() == pytest.approx([0.0, 0.0162, 0.6, 0.6, 0.6, 0.0])


# ---------- required_efficiency ----------

def test_required_efficiency():
    assert required_efficiency(50, 200) == pytest.approx(0.25)


def test_required_efficiency_needs_some_wind():
    with pytest.raises(ValueError):
        required_efficiency(2200, 0)


def test_betz_limit():
    assert BETZ_LIMIT == pytest.approx(0.593, abs=0.001)


# ---------- claim_check ----------

def test_claim_check_corrects_each_site_from_its_own_height():
    cfg = copy.deepcopy(load_config())
    cfg["wind_station"]["measurement_height_m"] = 10
    cfg["home"]["rooftop_height_m"] = 32
    cfg["wind_model"].update({
        "nsrdb_height_m": 2, "shear": 0.25, "air_density": 1.2,
        "cut_in_ms": 3, "rated_ms": 11, "cut_out_ms": 20,
        "efficiency": {"low": 0.1, "base": 0.2, "high": 0.3},
    })
    cfg["wind_wall"].update({"unit_width_m": 4.0, "unit_height_m": 2.0})
    cfg["wind_wall"]["annual_kwh_per_unit"]["claimed"] = 100
    df = pd.DataFrame({"wind_lax_ms": [5.0] * 10, "wind_nsrdb_ms": [5.0] * 10})

    table = claim_check(df, cfg)
    assert list(table.index) == ["LAX", "Downtown"]
    assert list(table.columns) == [
        "rooftop_ms", "available_kwh", "low_kwh", "base_kwh", "high_kwh",
        "claimed_kwh", "required_efficiency"]

    # Downtown: 5 m/s at 2 m becomes 10 m/s at 32 m.
    # 0.5 * 1.2 * 8 * 1000 / 1000 = 4.8 kWh an hour, for 10 hours
    town = table.loc["Downtown"]
    assert town["rooftop_ms"] == pytest.approx(10.0)
    assert town["available_kwh"] == pytest.approx(48.0)
    assert town["low_kwh"] == pytest.approx(4.8)
    assert town["high_kwh"] == pytest.approx(14.4)
    assert town["required_efficiency"] == pytest.approx(100 / 48)
    # LAX starts at 10 m, so the same reading grows less.
    assert table.loc["LAX", "rooftop_ms"] == pytest.approx(5 * 3.2 ** 0.25)
