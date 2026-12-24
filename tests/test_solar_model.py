"""Tests for src/models/solar.py. Offline, with small made-up inputs."""
import numpy as np
import pandas as pd
import pvlib
import pytest

from src.config import load_config
from src.models.solar import (
    ac_power_kw,
    dc_power_kw,
    panel_sunlight,
    solar_energy_kwh,
    sun_position,
)

LAT, LON = 34.05, -118.25


def make_day(date: str = "2022-06-21") -> pd.DataFrame:
    """One clear day in Los Angeles, on the dataset's clock."""
    index = pd.date_range(date, periods=24, freq="h", tz="Etc/GMT+8")
    middle = index + pd.Timedelta(minutes=30)
    clear = pvlib.location.Location(LAT, LON, tz="Etc/GMT+8").get_clearsky(
        middle, model="haurwitz")["ghi"].to_numpy()
    return pd.DataFrame({
        "ghi": clear, "dni": clear * 0.8, "dhi": clear * 0.15,
        "temp_air": 20.0, "wind_nsrdb_ms": 2.0,
    }, index=index)


# ---------- sun_position ----------

def test_sun_position_uses_the_middle_of_the_hour():
    index = make_day().index
    sun = sun_position(index, LAT, LON)
    expected = pvlib.solarposition.get_solarposition(
        pd.DatetimeIndex(["2022-06-21 12:30"], tz="Etc/GMT+8"), LAT, LON)
    assert sun.index.equals(index)
    assert sun["apparent_zenith"].iloc[12] == pytest.approx(expected["apparent_zenith"].iloc[0])


# ---------- panel_sunlight ----------

def test_flat_panel_gets_the_direct_plus_diffuse_sunlight():
    df = make_day()
    sun = sun_position(df.index, LAT, LON)
    flat = panel_sunlight(df, sun, tilt=0, azimuth=180)
    # Flat ground: dni * cos(zenith) + dhi
    expected = df["dni"].iloc[12] * np.cos(np.radians(sun["apparent_zenith"].iloc[12])) + df["dhi"].iloc[12]
    assert flat.iloc[12] == pytest.approx(expected, rel=1e-6)


def test_south_beats_north_in_winter():
    df = make_day("2022-12-21")
    sun = sun_position(df.index, LAT, LON)
    south = panel_sunlight(df, sun, tilt=20, azimuth=180).sum()
    north = panel_sunlight(df, sun, tilt=20, azimuth=0).sum()
    assert south > north


# ---------- dc_power_kw ----------

def dc(sunlight, temp, wind=2.0, losses=0.0):
    return dc_power_kw(pd.Series([sunlight]), pd.Series([temp]), pd.Series([wind]),
                       size_kw=6.0, temp_coefficient=-0.0035, losses=losses).iloc[0]


def test_dc_power_matches_a_hand_calculation():
    # Cell = 20 + 1000 / (25 + 6.84 * 2) = 45.853 deg C, so 20.853 above 25
    assert dc(1000.0, 20.0) == pytest.approx(6.0 * (1 - 0.0035 * 20.853), rel=1e-4)


def test_losses_are_a_share_that_is_removed():
    assert dc(800.0, 20.0, losses=0.14) == pytest.approx(0.86 * dc(800.0, 20.0))


def test_hot_panels_make_less():
    assert dc(1000.0, 40.0) < dc(1000.0, 10.0)


# ---------- ac_power_kw ----------

def test_inverter_clips_at_its_ac_limit():
    ac = ac_power_kw(pd.Series([0.0, 3.0, 20.0]), size_kw=6.0, dc_ac_ratio=1.2, inverter_efficiency=0.96)
    assert ac.iloc[0] == pytest.approx(0.0)
    assert 2.7 < ac.iloc[1] < 3.0           # a few percent is lost
    assert ac.iloc[2] == pytest.approx(5.0)  # 6.0 / 1.2


# ---------- solar_energy_kwh ----------

def test_solar_energy_is_zero_at_night_and_believable_by_day():
    df = make_day()
    energy = solar_energy_kwh(df, load_config())
    assert energy.name == "solar_kwh"
    assert energy.index.equals(df.index)
    assert energy.iloc[0] == pytest.approx(0.0)
    assert energy.min() >= 0
    assert energy.idxmax().hour in (11, 12)
    assert 25 < energy.sum() < 50            # kWh from 6 kW on a clear June day
