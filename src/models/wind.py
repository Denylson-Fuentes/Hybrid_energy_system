"""
Turn wind speed into turbine electricity, and test Airiva's published claim.

Purpose
-------
Airiva is reported to make about 2,200 kWh per unit per year. We found no power curve
from the company, so we work from physics instead and ask two questions:

  1. How much energy would a turbine this size make here, for a range of efficiencies?
  2. How efficient would it HAVE to be to reach the claim?

The physics
-----------
    power in the wind (W) = 0.5 * air density * area * speed ** 3

A turbine catches only part of that. The share it catches is its efficiency (engineers
call it Cp). No open-air rotor can beat 16/27, about 59%: the BETZ LIMIT. If a claim
needs more than that, something about the claim or the wind does not add up.

Two approximations to remember
------------------------------
  - `area` is the whole unit frame, so it is an upper limit: gaps between rotors count.
  - Wind is adjusted to rooftop height with a simple rule. Real roofs are turbulent.

Units: each row is one hour, so average kW in a row = kWh in that row.

Run it:  python -m src.models.wind
"""

# TODO (imports): pandas, load_config from src.config,
#                 and load_dataset from src.analysis.explore


BETZ_LIMIT = 16 / 27


def wind_at_height(speed: "pd.Series", from_m: float, to_m: float, shear: float) -> "pd.Series":
    """Move wind speed from one height to another with the power law.

        new speed = speed * (to_m / from_m) ** shear

    Wind is slower near the ground. `shear` says how strongly: about 0.14 over open
    land, higher over a city.
    """
    # TODO: one line, straight from the formula.
    raise NotImplementedError


def wind_energy_kwh(speed: "pd.Series", area_m2: float, air_density: float) -> "pd.Series":
    """Return ALL the energy in the wind through `area_m2`, hour by hour, in kWh."""
    # TODO: use the power formula above, then turn W into kW.
    #   Cube each hour, never the average. That is what cube_factor taught us.
    raise NotImplementedError


def turbine_energy_kwh(
    speed: "pd.Series", area_m2: float, air_density: float, efficiency: float,
    cut_in: float, rated: float, cut_out: float,
) -> "pd.Series":
    """Return the energy a turbine delivers, hour by hour, in kWh.

        below cut_in             0, too weak to turn it
        cut_in up to rated       efficiency * energy in the wind
        rated up to cut_out      stays at its value for `rated` (the generator is full)
        above cut_out            0, stopped for safety

    Exactly cut_in and exactly cut_out both count as running.
    """
    # TODO:
    #   1. Cap the speed at `rated` with .clip(upper=...).
    #   2. Reuse wind_energy_kwh on the capped speed and apply the efficiency.
    #   3. Set the stopped hours to 0: energy.where(running, 0.0), where `running` is
    #      a mask. Should that mask use the capped speed or the original speed?
    raise NotImplementedError


def required_efficiency(claimed_kwh: float, available_kwh: float) -> float:
    """Return the efficiency a turbine needs to make `claimed_kwh` from `available_kwh`.

    Raises ValueError if there is no energy available.
    """
    # TODO: check first, then one division. Compare the answer with BETZ_LIMIT.
    raise NotImplementedError


def claim_check(df: "pd.DataFrame", cfg: dict) -> "pd.DataFrame":
    """Return one row per site ("LAX", "Downtown") for ONE unit over the year.

    Columns:
        rooftop_ms           average wind speed at rooftop height
        available_kwh        all the energy in the wind through the unit
        low_kwh, base_kwh, high_kwh   what a turbine delivers at each efficiency
        claimed_kwh          the published figure
        required_efficiency  what the claim needs, to compare with BETZ_LIMIT
    """
    # TODO:
    #   1. The two sites start at DIFFERENT heights, both in the config:
    #        LAX       wind_lax_ms     cfg["wind_station"]["measurement_height_m"]
    #        Downtown  wind_nsrdb_ms   cfg["wind_model"]["nsrdb_height_m"]
    #      Move both to cfg["home"]["rooftop_height_m"].
    #   2. area = unit_width_m * unit_height_m    (in cfg["wind_wall"])
    #   3. Loop over the two sites and build one dict per site. The efficiencies are
    #      in cfg["wind_model"]["efficiency"], under low, base and high.
    #   4. Return pd.DataFrame(rows, index=["LAX", "Downtown"])
    raise NotImplementedError


if __name__ == "__main__":
    cfg = load_config()
    table = claim_check(load_dataset(cfg), cfg)
    print(table.T.round(2).to_string())
    print(f"\nBetz limit: {BETZ_LIMIT:.2f}")
