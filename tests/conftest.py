"""Shared pytest configuration and fixtures for Smart Warehouse AI Forecast (SCRUM-62)."""

from __future__ import annotations

from pathlib import Path
import sys

import pytest

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))


def pytest_collection_modifyitems(items: list[pytest.Item]) -> None:
    """Auto-apply unit/integration/e2e markers based on test directory."""
    for item in items:
        path = Path(str(item.fspath)).resolve()
        parts = set(path.parts)
        if "unit" in parts:
            item.add_marker(pytest.mark.unit)
        elif "integration" in parts:
            item.add_marker(pytest.mark.integration)
        elif "e2e" in parts:
            item.add_marker(pytest.mark.e2e)
