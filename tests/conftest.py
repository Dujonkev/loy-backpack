"""Pytest configuration for LOY Backpack tests."""

from __future__ import annotations

import importlib.util
from pathlib import Path
import sys
import types

import pytest

_HAS_HA = importlib.util.find_spec("pytest_homeassistant_custom_component") is not None

if _HAS_HA:
    pytest_plugins = ["pytest_homeassistant_custom_component"]

    @pytest.fixture(autouse=True)
    def auto_enable_custom_integrations(enable_custom_integrations):
        yield

    @pytest.fixture(autouse=True)
    def mock_bt(enable_bluetooth):
        yield
else:
    # Local pure-Python test mode (without Home Assistant installed):
    # skip HA-dependent integration tests and expose package stubs so
    # pure modules (`const`, `protocol`, `render`) can be imported cleanly.
    collect_ignore = ["test_integration.py"]

    _root = Path(__file__).resolve().parent.parent
    _cc_dir = _root / "custom_components"
    _pkg_dir = _cc_dir / "loy_backpack"

    if "custom_components" not in sys.modules:
        _cc_mod = types.ModuleType("custom_components")
        _cc_mod.__path__ = [str(_cc_dir)]
        sys.modules["custom_components"] = _cc_mod

    if "custom_components.loy_backpack" not in sys.modules:
        _pkg_mod = types.ModuleType("custom_components.loy_backpack")
        _pkg_mod.__path__ = [str(_pkg_dir)]
        sys.modules["custom_components.loy_backpack"] = _pkg_mod
