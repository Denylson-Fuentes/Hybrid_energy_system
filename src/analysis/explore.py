"""
Measure how well sun, wind and household load fit together.

Purpose
-------
The average-day table hinted that LAX wind could help after sunset. An average can
mislead, so this module measures it hour by hour. It answers three questions:

  1. When it is dark and the home needs power, how often is it windy enough?
  2. How often is the wind strong enough to turn a turbine, at LAX and downtown?
  3. How wrong is it to estimate wind power from the AVERAGE wind speed?

The calculations live here, where they can be tested. The notebook
notebooks/01_explore.ipynb uses them and holds the charts and conclusions.

Definitions used here
---------------------
    dark         ghi is below `dark_ghi_wm2`
    needs power  load is above the year's median hour (so half of all hours)
    windy        wind speed is at or above `cut_in_ms`, where a turbine starts turning

Both limits are set in config.yaml, under `explore`.

Wind speeds are used as recorded. Adjusting them to rooftop height is Phase 3.

Run it:  python -m src.analysis.explore
"""

# TODO (imports): you will need
#   - pandas
#   - matplotlib.pyplot as plt, and Figure from matplotlib.figure
#   - load_config, get_path          from src.config
#   - LOCAL_TZ, dataset_path         from src.data.build_dataset

import pandas as pd
import matplotlib.pyplot as plt
from matplotlib.figure import Figure
from src.config import load_config, get_path
from src.data.build_dataset import LOCAL_TZ, dataset_path


WIND_COLUMNS = ["wind_lax_ms", "wind_nsrdb_ms"]


def load_dataset(cfg: dict) -> "pd.DataFrame":
    """Read the finished hourly table, with its index back on the shared clock.

    A CSV stores only text, so the timestamps have to be parsed again.
    Raises FileNotFoundError, saying which command to run, if the file is missing.
    """
    # TODO:
    #   1. Get the path from dataset_path(cfg). If it does not exist, raise
    #      FileNotFoundError with a message that names the command that builds it.
    #   2. pd.read_csv(...) with index_col=0 and parse_dates=True
    #   3. Convert the index with tz_convert(LOCAL_TZ), then return the table.
    
    df_path = dataset_path(cfg)
    if not df_path.exists():
        raise FileNotFoundError("dataset_path is not returning the dataset path")

    df = pd.read_csv(df_path, index_col=0, parse_dates=True)
    df.index = df.index.tz_convert(LOCAL_TZ)
    
    return df


def daily_profile(df: "pd.DataFrame") -> "pd.DataFrame":
    """Return the average day: 24 rows (hour 0 to 23), one column per measurement."""
    # TODO: you have already seen this line at the bottom of build_dataset.py.
    #   Do not round here. Round only when you display a result.
    daily = df.groupby(df.index.hour).mean()
    
    return daily
    


def is_dark(df: "pd.DataFrame", dark_ghi: float) -> "pd.Series":
    """Return True for each hour with ghi below `dark_ghi`."""
    # TODO: one comparison on one column gives a Series of True/False (a "mask").
    
    darkness_mask = df["ghi"] <= dark_ghi
    
    return darkness_mask


def needs_power(df: "pd.DataFrame") -> "pd.Series":
    """Return True for each hour with load above the median hour of the table."""
    # TODO: compare load_kwh with its own .median()
    
    power_mask = df["load_kwh"] > df["load_kwh"].median()
    
    return power_mask


def windy_share(wind: "pd.Series", cut_in: float) -> float:
    """Return the share of hours (0 to 1) with wind at or above `cut_in`.

    Raises ValueError if `wind` is empty, because a share of nothing has no meaning.
    """
    # TODO:
    #   1. Raise ValueError if there are no rows.
    #   2. Compare, then average. True counts as 1 and False as 0, so the
    #      mean of a mask IS the share of True values.
    #   Watch the boundary: exactly cut_in counts as windy.
    if wind.empty():
        raise ValueError("There is no wind data")
    
    mask = wind >= cut_in
    mask_avg = mask.mean()
    
    return mask_avg


def cube_factor(wind: "pd.Series") -> float:
    """Return (average of speed cubed) / (cube of average speed).

    Wind power depends on speed cubed. This factor says how many times more energy
    the wind really holds than its average speed suggests.

    Example: half the hours at 0 m/s and half at 10 m/s
        average speed = 5          ->  5 cubed         = 125
        cube each hour, then average -> (0 + 1000) / 2 = 500
        factor = 500 / 125 = 4

    Steady wind gives exactly 1. Real wind gives more.
    """
    # TODO: ** 3 works on a whole Series. The ORDER of cube and mean is the lesson.
    
    speed_cubed = wind ** 3
    avg_of_cubed_speed = speed_cubed.mean()
    avg_speed_cubed = wind.mean() ** 3
    
    return float(avg_of_cubed_speed / avg_speed_cubed)
    


def wind_summary(df: "pd.DataFrame", dark_ghi: float, cut_in: float) -> "pd.DataFrame":
    """Return one row per wind column, answering the three questions.

    Columns:
        mean_ms            average wind speed
        windy_all          share of ALL hours that are windy
        windy_when_needed  share of dark hours needing power that are windy
        cube_factor        see cube_factor()
    """
    # TODO:
    #   1. Build one mask for hours that are dark AND need power.
    #      Combine masks with &, not the word `and`.
    #   2. Loop over WIND_COLUMNS. For each one build a dict of the four values,
    #      reusing your functions. df.loc[mask, col] picks the masked hours.
    #   3. Return pd.DataFrame(rows, index=WIND_COLUMNS), where rows is your list of dicts.
    #
    #   Think about it: why must needs_power see the FULL table, and not only the
    #   dark hours?
    
    dark_mask = is_dark(df, dark_ghi)
    power_mask = needs_power(df)
    
    dark_power_mask = dark_mask & power_mask
    
    
    summary = []
    for wind_col in WIND_COLUMNS:
        summary.append(df[wind_col].mean(), windy_share(df[wind_col, cut_in]), windy_share(dark_power_mask, cut_in) , cube_factor())
    
    df_summary = pd.DataFrame(summary, index=WIND_COLUMNS, columns= ["mean_ms", "windy_all", "windy_when_needed", "cube_factor"])
    
    return df_summary


def plot_daily_profile(profile: "pd.DataFrame") -> "Figure":
    """Draw the average day as three stacked charts sharing one time axis.

        top      sunlight (ghi)
        middle   wind at LAX and downtown, with a legend
        bottom   household load

    Three charts, not one, because the units differ (W/m^2, m/s, kWh).
    """
    # TODO:
    #   1. fig, axes = plt.subplots(3, 1, sharex=True, figsize=(8, 8))
    #   2. Draw on each one, e.g. axes[0].plot(profile.index, profile["ghi"])
    #   3. Give every chart a y label WITH its unit. Add a legend to the wind chart.
    #   4. Label the shared x axis on the bottom chart, and say it is standard time.
    #   5. Return fig. Do not call plt.show() here; the caller decides what to do.
    
    fig, axes = plt.subplots(3, 1, sharex=True, figsize=(8, 8))
    
    axes[0].plot(profile.index, profile["ghi"])
    axes[0].set_ylabel("W/m^2")
    
    
    axes[1].plot(profile.index, profile["wind_lax_ms"], profile["wind_nsrdb_ms"], stacked = True)
    axes[1].set_ylabel("m/s")
    axes[1].legend()
    
    axes[2].plot(profile.index, profile["load_kwh"])
    axes[2].set_ylabel["kWh"]
    
    axes[2].set_xlabel("Standard Time")
    
    return fig
    


if __name__ == "__main__":
    cfg = load_config()
    settings = cfg["explore"]
    data = load_dataset(cfg)

    print(wind_summary(data, settings["dark_ghi_wm2"], settings["cut_in_ms"]).round(2))

    figure = plot_daily_profile(daily_profile(data))
    out = get_path(cfg, "figures") / "daily_profile.png"
    figure.savefig(out, dpi=150, bbox_inches="tight")
    print("Saved", out)
