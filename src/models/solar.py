"""
Turn sunlight into the electricity a rooftop solar system would deliver.

Purpose
-------
The dataset holds sunlight in W/m^2. The scenarios in Phase 4 need kWh per hour.
This module follows the energy through each step where some of it is lost:

    sunlight on flat ground
      -> sunlight on the TILTED panel        (panel angle, sun position)
      -> DC power from the panel             (hot panels work less well)
      -> DC power after dirt, wiring, shade  (losses)
      -> AC power for the home               (inverter, with an upper limit)

The physics comes from pvlib, the standard Python library for solar. Your job is to
connect the steps correctly and check that the answer is believable.

Units: power in kW. Each row is one hour, so average kW in a row = kWh in that row.

Run it:  python -m src.models.solar
"""

# TODO (imports): pandas, pvlib, load_config from src.config,
#                 and load_dataset from src.analysis.explore


def sun_position(index: "pd.DatetimeIndex", latitude: float, longitude: float) -> "pd.DataFrame":
    """Return the sun's position for the MIDDLE of each hour, labelled by its start.

    Our 12:00 row describes 12:00 to 13:00, so the fair sun position is the one at
    12:30. Using 12:00 would shift the sun by half an hour all year.
    """
    # TODO:
    #   1. middle = index + pd.Timedelta(minutes=30)
    #   2. pvlib.solarposition.get_solarposition(middle, latitude, longitude)
    #   3. Put the original index back on the result, so it lines up with the dataset.
    raise NotImplementedError


def panel_sunlight(df: "pd.DataFrame", sun: "pd.DataFrame", tilt: float, azimuth: float) -> "pd.Series":
    """Return the total sunlight reaching the tilted panel (W/m^2).

    tilt: degrees up from flat.   azimuth: compass direction faced (180 = south).
    """
    # TODO:
    #   1. pvlib.irradiance.get_total_irradiance(...) needs the tilt, the azimuth,
    #      two columns of `sun` (apparent_zenith and azimuth), then dni, ghi and dhi.
    #      Use argument NAMES: dni, ghi and dhi are easy to put in the wrong order.
    #   2. Return its "poa_global" column (poa = plane of array, the panel surface).
    raise NotImplementedError


def dc_power_kw(
    sunlight: "pd.Series", temp_air: "pd.Series", wind_ms: "pd.Series",
    size_kw: float, temp_coefficient: float, losses: float,
) -> "pd.Series":
    """Return DC power after system losses.

    `size_kw` is the panel power in the lab: 1000 W/m^2 of sun, cells at 25 deg C.
    `temp_coefficient` is negative: -0.0035 means 0.35% less power per degree above 25.
    `losses` is a share: 0.14 means 14% is lost.
    """
    # TODO:
    #   1. Cell temperature: pvlib.temperature.faiman(sunlight, temp_air, wind_ms)
    #   2. DC power:         pvlib.pvsystem.pvwatts_dc(sunlight, cell_temp, size_kw, temp_coefficient)
    #   3. Keep what is left after the losses.
    raise NotImplementedError


def ac_power_kw(dc_kw: "pd.Series", size_kw: float, dc_ac_ratio: float, inverter_efficiency: float) -> "pd.Series":
    """Return the AC power the home can use.

    Inverters are usually a little smaller than the panels, so on the brightest hours
    the top is cut off ("clipping").
        inverter AC limit = size_kw / dc_ac_ratio
        inverter DC limit = inverter AC limit / inverter_efficiency
    """
    # TODO: work out the DC limit, then
    #   pvlib.inverter.pvwatts(dc_kw, dc_limit, eta_inv_nom=inverter_efficiency)
    #   Careful: pvlib calls the second argument pdc0. Here it is the INVERTER limit,
    #   not the panel size.
    raise NotImplementedError


def solar_energy_kwh(df: "pd.DataFrame", cfg: dict) -> "pd.Series":
    """Run all the steps and return hourly solar energy, named "solar_kwh"."""
    # TODO:
    #   1. Read cfg["site"] and cfg["solar"].
    #   2. Call the four functions above in order. For the wind that cools the
    #      panels, use wind_nsrdb_ms: it comes from the same place as the sunlight.
    #   3. Return the result with .rename("solar_kwh")
    raise NotImplementedError


if __name__ == "__main__":
    cfg = load_config()
    data = load_dataset(cfg)
    solar = solar_energy_kwh(data, cfg)
    size = cfg["solar"]["system_size_kw"]

    print(f"System size:      {size} kW")
    print(f"Yearly energy:    {solar.sum():,.0f} kWh")
    print(f"Per kW of panels: {solar.sum() / size:,.0f} kWh")
    print(f"Home uses:        {data['load_kwh'].sum():,.0f} kWh")
    print(solar.groupby(solar.index.month).sum().round(0).rename_axis("month"))
