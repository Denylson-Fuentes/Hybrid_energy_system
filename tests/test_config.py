"""
Tests for src/config.py.

These tests are already written so you can check your own implementation:
run `pytest` from the project root.
"""
import pytest

from src.config import PROJECT_ROOT, get_path, load_config, get_secret



def test_load_config_returns_dict_with_site():
    cfg = load_config()
    assert isinstance(cfg, dict)
    assert "site" in cfg
    assert -90 <= cfg["site"]["latitude"] <= 90


def test_get_path_is_absolute_and_exists():
    cfg = load_config()
    raw = get_path(cfg, "raw")
    assert raw.is_absolute()
    assert raw.exists()
    assert PROJECT_ROOT in raw.parents
    
    
def test_get_secret_returns_non_empty_string():
    value = get_secret("NREL_API_KEY")
    assert isinstance(value, str)
    assert value.strip()
    
    
def test_get_secret_raises_for_missing_key():
    with pytest.raises(ValueError):
        get_secret("THIS_DOES_NOT_EXIST")
    
