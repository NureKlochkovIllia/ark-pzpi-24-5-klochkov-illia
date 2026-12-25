"""Fixtures that run every test against both versions of the code."""

from importlib import import_module
from types import ModuleType

import pytest

VERSIONS = ("before", "after")


@pytest.fixture(params=VERSIONS)
def working_hours(request: pytest.FixtureRequest) -> ModuleType:
    return import_module(f"{request.param}.working_hours")


@pytest.fixture(params=VERSIONS)
def badges(request: pytest.FixtureRequest) -> ModuleType:
    return import_module(f"{request.param}.badges")
