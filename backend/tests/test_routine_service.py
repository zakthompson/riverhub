import json

import pytest

from services.routine_service import RoutineService
from services.settings_service import SettingsNotSavedError, SettingsService

EMPTY = {"morning": [], "night": []}


@pytest.fixture
def path(tmp_path):
    return tmp_path / "settings.json"


@pytest.fixture
def start(path):
    """Load the routines. Starting again is a restart of the hub."""
    return lambda: RoutineService(SettingsService(str(path)))


def test_routines_start_empty(start):
    assert start().describe() == EMPTY


def test_a_routine_keeps_its_order_after_a_restart(start):
    start().set_items("night", ["teeth", "bath", "pray"])
    assert start().describe() == {"morning": [], "night": ["teeth", "bath", "pray"]}


def test_changing_one_routine_keeps_the_other(start):
    routines = start()
    routines.set_items("morning", ["potty"])
    routines.set_items("night", ["bath"])
    routines.set_items("night", [])
    assert start().describe() == {"morning": ["potty"], "night": []}


def test_unknown_routines_are_rejected(start):
    with pytest.raises(KeyError):
        start().set_items("afternoon", [])


def test_repeated_items_are_rejected(start):
    routines = start()
    routines.set_items("night", ["bath"])
    with pytest.raises(ValueError):
        routines.set_items("night", ["pray", "teeth", "pray"])
    assert routines.describe()["night"] == ["bath"]


@pytest.mark.parametrize(
    "saved",
    [
        [],
        {"morning": "potty"},
        {"morning": [1]},
        {"morning": ["potty", "potty"]},
        {"afternoon": ["potty"]},
    ],
)
def test_unusable_saved_routines_count_as_empty(path, start, saved):
    path.write_text(json.dumps({"routines": saved}))
    assert start().describe() == EMPTY


def test_a_change_that_cannot_be_saved_still_applies(tmp_path):
    settings = SettingsService(str(tmp_path / "missing" / "settings.json"))
    routines = RoutineService(settings)
    with pytest.raises(SettingsNotSavedError):
        routines.set_items("night", ["bath"])
    assert routines.describe()["night"] == ["bath"]
