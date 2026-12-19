"""0.7: finding psutil (the real import, not the tests' stand-in)."""

from __future__ import annotations

import importlib
from typing import Any

import pytest

from custom_components.watchfor import host


@pytest.fixture(autouse=True)
def no_host_source() -> None:
    """This module looks for psutil for real."""


def test_psutil_is_found_or_not(monkeypatch: pytest.MonkeyPatch) -> None:
    """Where it is installed (the official image): found; else None."""
    found = host._load_psutil()
    assert found is not None
    assert hasattr(found, "cpu_percent")

    def missing(name: str, *args: Any) -> Any:
        raise ImportError(name)

    monkeypatch.setattr(importlib, "import_module", missing)
    assert host._load_psutil() is None


def test_home_assistants_own_copy_first(monkeypatch: pytest.MonkeyPatch) -> None:
    """psutil_home_assistant's copy (never shared CPU %); else psutil itself."""
    import psutil  # noqa: PLC0415

    found = host._load_psutil()
    assert found is not None
    assert found is not psutil
    real = importlib.import_module

    def no_wrapper(name: str, *args: Any) -> Any:
        if name == "psutil_home_assistant":
            raise ImportError(name)
        return real(name, *args)

    monkeypatch.setattr(importlib, "import_module", no_wrapper)
    assert host._load_psutil() is psutil
