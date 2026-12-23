import json

import pytest

from services.settings_service import SettingsNotSavedError, SettingsService


@pytest.fixture
def path(tmp_path):
    return tmp_path / "settings.json"


def test_settings_survive_a_restart(path):
    SettingsService(str(path)).save("speaker", "Office")
    assert SettingsService(str(path)).get("speaker") == "Office"


def test_saving_one_setting_keeps_the_others(path):
    path.write_text(json.dumps({"features": {"music": False}}))
    SettingsService(str(path)).save("speaker", "Office")
    assert json.loads(path.read_text()) == {
        "features": {"music": False},
        "speaker": "Office",
    }


@pytest.mark.parametrize("content", ["{not json", "[]", "", "null"])
def test_unusable_settings_are_ignored_and_can_be_replaced(path, content):
    path.write_text(content)
    settings = SettingsService(str(path))
    assert settings.get("speaker") is None
    settings.save("speaker", "Office")
    assert json.loads(path.read_text()) == {"speaker": "Office"}


def test_a_setting_that_cannot_be_saved_still_applies(tmp_path):
    settings = SettingsService(str(tmp_path / "missing" / "settings.json"))
    with pytest.raises(SettingsNotSavedError):
        settings.save("speaker", "Office")
    assert settings.get("speaker") == "Office"
