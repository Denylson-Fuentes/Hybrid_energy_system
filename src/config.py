"""
Project configuration loader.

Purpose
-------
Every other module (data fetching, models, notebooks) needs the same settings:
the site location, the analysis year, file paths and secret API keys.
This module is the ONE place that knows how to read them, so nothing else
has to hard-code values or file locations.

It reads two sources:
  1. config/config.yaml  -> non-secret project settings (safe to commit)
  2. .env                -> secrets such as your NREL API key (never committed)
"""

from pathlib import Path
import yaml
import os
from dotenv import load_dotenv


# The project root is two levels up from this file: src/config.py -> src -> project root.
# Using this instead of relative paths means the code works no matter which folder
# you run it from (a notebook in notebooks/, a script in src/, pytest in tests/...).
PROJECT_ROOT = Path(__file__).resolve().parents[1]
CONFIG_PATH = PROJECT_ROOT / "config" / "config.yaml"


def load_config(path: Path = CONFIG_PATH) -> dict:
    """Read config.yaml and return its contents as a Python dictionary."""
    
    with open(path, 'r') as file:
        config = yaml.safe_load(file)
    return config


def get_path(cfg: dict, key: str) -> Path:
    """Turn a relative path from the config's `paths` section into an absolute Path,
    creating the folder if it does not exist yet.

    Example:
        get_path(cfg, "raw")  -> D:/.../Hyrid_energy_system/data/raw
    """
    
    key_path = cfg["paths"][key]
    abs_path = PROJECT_ROOT / key_path
    abs_path.mkdir(exist_ok=True, parents=True)
    return abs_path


def get_secret(name: str) -> str:
    """Return a secret value (e.g. "NREL_API_KEY") from the .env file."""
    
    load_dotenv(PROJECT_ROOT / '.env')
    key = os.getenv(name)
    if not key: 
        raise ValueError(f"No {name} added")
    
    return key


if __name__ == "__main__":
    # Quick manual check: run `python -m src.config` from the project root.
    cfg = load_config()
    print("Site:", cfg["site"]["name"])
    print("Raw data folder:", get_path(cfg, "raw"))