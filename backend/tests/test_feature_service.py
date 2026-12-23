import json

import pytest

from services.feature_service import FEATURES, MUSIC, Feature, FeatureService
from services.settings_service import SettingsNotSavedError, SettingsService

LIGHTS = Feature("lights", "Lights", "Bedside lamp", frozenset({"lights"}))


@pytest.fixture
def path(tmp_path):
    return tmp_path / "settings.json"


@pytest.fixture
def start(path):
    """Load the features. Starting again is a restart of the hub."""

    return lambda: FeatureService(SettingsService(str(path)), (*FEATURES, LIGHTS))


def test_music_starts_on(start):
    assert start().is_enabled(MUSIC)


def test_other_features_start_off(start):
    assert not start().is_enabled("lights")


def test_choices_survive_a_restart(start):
    features = start()
    features.set_enabled(MUSIC, False)
    features.set_enabled("lights", True)
    restarted = start()
    assert not restarted.is_enabled(MUSIC)
    assert restarted.is_enabled("lights")


def test_finds_the_disabled_feature_behind_a_card(start):
    features = start()
    assert features.disabled_feature_for("sonos") is None
    features.set_enabled(MUSIC, False)
    assert features.disabled_feature_for("sonos").name == "Music"
    assert features.disabled_feature_for("unowned") is None


def test_describes_features_for_the_pages(start):
    assert start().describe()[0] == {
        "id": "music",
        "name": "Music",
        "description": "Cards that play music, and the playback controls",
        "enabled": True,
        "cardTypes": ["sonos"],
    }


def test_unknown_features_are_rejected(start):
    features = start()
    with pytest.raises(KeyError):
        features.is_enabled("nope")
    with pytest.raises(KeyError):
        features.set_enabled("nope", True)


@pytest.mark.parametrize(
    "content",
    [
        "{not json",
        "[]",
        '{"features": []}',
        '{"features": {"music": "off"}}',
        '{"features": {"removed": true}}',
    ],
)
def test_unusable_settings_fall_back_to_defaults(path, start, content):
    path.write_text(content)
    features = start()
    assert features.is_enabled(MUSIC)
    assert not features.is_enabled("lights")


def test_unusable_settings_can_be_replaced(path, start):
    path.write_text("{not json")
    start().set_enabled(MUSIC, False)
    assert json.loads(path.read_text())["features"]["music"] is False


def test_a_choice_that_cannot_be_saved_still_applies(tmp_path):
    settings = SettingsService(str(tmp_path / "missing" / "settings.json"))
    features = FeatureService(settings)
    with pytest.raises(SettingsNotSavedError):
        features.set_enabled(MUSIC, False)
    assert not features.is_enabled(MUSIC)
