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
