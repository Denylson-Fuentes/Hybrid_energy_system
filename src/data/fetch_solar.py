"""
Download hourly solar and weather data for the project site from the NSRDB.

Purpose
-------
To model how much electricity rooftop solar produces each hour, we need hourly
measurements of sunlight and weather. The National Solar Radiation Database
(NSRDB) provides this for free, modeled from satellite images.

Key columns you will get back (pvlib names):
    ghi          Global Horizontal Irradiance: total sunlight on a flat surface (W/m^2)
    dni          Direct Normal Irradiance: sunlight straight from the sun's disk (W/m^2)
    dhi          Diffuse Horizontal Irradiance: scattered sky light (W/m^2)
    temp_air     air temperature (deg C); hot panels produce less power
    wind_speed   modeled wind speed (m/s); we will compare it with NOAA's measured wind later

Workflow
--------
    1. Build the file path where the raw data is saved.
    2. If that file already exists, read it from disk (no download).
    3. Otherwise download from the NSRDB API and save it.
    4. Validate the data before anyone uses it.

Run it:  python -m src.data.fetch_solar
"""

import pandas as pd
import pvlib.iotools as iotools
from pathlib import Path
from src.config import load_config, get_path, get_secret


# Columns every later step depends on. validate_solar() checks they exist.
REQUIRED_COLUMNS = ["ghi", "dni", "dhi", "temp_air", "wind_speed"]


def raw_solar_path(cfg: dict) -> Path:
    """Return where the raw solar file for the configured year is saved.

    Example:
        raw_solar_path(cfg) -> .../data/raw/nsrdb_solar_2022.csv

    TODO:
      - Get the raw folder with get_path(cfg, "raw").
      - Build the file name from the year in cfg["analysis"]["year"]
        (an f-string works well).
      - Return the folder / file name.

    Why put the year in the name? Later we may download several years
    (for the Monte Carlo phase) and they must not overwrite each other.
    """
    year = cfg["analysis"]["year"]
    raw_dir = get_path(cfg, "raw")
    raw_solar_path = raw_dir / f"nsrdb_solar_{year}.csv"
    
    return raw_solar_path
    
    


def download_solar(cfg: dict) -> pd.DataFrame:
    """Download one year of hourly NSRDB data for the site and return it.

    TODO:
      - Read the API key and email with get_secret ("NREL_API_KEY", "NREL_EMAIL").
      - Call get_nsrdb_psm4_aggregated with:
            latitude, longitude  -> from cfg["site"]
            api_key, email       -> your secrets
            year                 -> cfg["analysis"]["year"]
            time_step=60         -> hourly data
            leap_day=False       -> every year gets the same 8760 hours,
                                    which keeps year-to-year comparisons simple
      - The function returns TWO things: (data, metadata). Unpack both.
      - Return only the data DataFrame.

    Optional: print a few metadata values (e.g. elevation, time zone) so you
    can see what else the API tells you about the site.

    Note: never print or log the API key itself.
    """
    api_key, email = get_secret("NREL_API_KEY"), get_secret("NREL_EMAIL")
    
    df, metadata = iotools.get_nsrdb_psm4_aggregated(
        longitude = cfg["site"]["longitude"], latitude = cfg["site"]["latitude"],
        api_key=api_key, email = email, year = cfg["analysis"]["year"],
        time_step=60, leap_day=False)
    
    return df
    
    


def validate_solar(df: pd.DataFrame) -> None:
    """Check the data looks sane. Raise ValueError with a clear message if not.

    Data from the internet can be incomplete or wrong. Checking it right after
    download means problems surface here, not as strange results weeks later.

    TODO: raise ValueError if any of these fail:
      1. Every column in REQUIRED_COLUMNS is present.
      2. There are exactly 8760 rows (one per hour of a non-leap year).
      3. There are no missing values in the required columns
         (hint: .isna().sum()).
      4. Irradiance is never negative: ghi, dni and dhi must all be >= 0.

    Returns nothing when everything passes. (Silence means success.)
    """
    
    missing_cols = [col for col in REQUIRED_COLUMNS if col not in df.columns]
    if missing_cols:
        raise ValueError(f"Missing required columns: {missing_cols}")
    if len(df) != 8760:
            raise ValueError("Dataset doesn't have a row for every hour of the year")
    if df[REQUIRED_COLUMNS].isna().sum().sum() > 0:
        raise ValueError("The required columns have empty/missing values")
    if df['ghi'].min() < 0:
        raise ValueError("ghi has a negative value")
    if df['dni'].min() < 0:
        raise ValueError("dni has a negative value")
    if df['dhi'].min() < 0:
        raise ValueError("dhi has a negative value")



def load_solar(cfg: dict, force_download: bool = False) -> pd.DataFrame:
    """Return the solar data, downloading it only if needed.

    This "cache" pattern saves time and API quota: the first run downloads,
    every later run reads the local file in a fraction of a second.

    TODO:
      - Get the file path with raw_solar_path(cfg).
      - If the file exists and force_download is False:
            read it with pd.read_csv. Use index_col=0 and parse_dates=True so the
            timestamps come back as a proper DatetimeIndex (not plain strings).
      - Otherwise:
            download_solar(cfg), then save it with df.to_csv(path).
      - Call validate_solar(df) in both cases.
      - Return df.
    """
    file_path = raw_solar_path(cfg)
    
    if file_path.exists() and not force_download:
        df = pd.read_csv(file_path, index_col=0, parse_dates=True)
        validate_solar(df)
    else:
        df = download_solar(cfg)
        validate_solar(df)
        df.to_csv(file_path)
    
    return df
        
      


if __name__ == "__main__":
    cfg = load_config()
    solar = load_solar(cfg)
    print(solar.head())
    print(solar.describe().T)
