import asyncio

import pytest

from services.card_mapping_service import CardMapping
from services.integration_service import IntegrationService

CARD_A = "111"
CARD_B = "222"


class FakeSonos:
    """Speaker stand-in: records what was played and can be taken offline."""

    def __init__(self):
        self.online = True
        self.playback_state = "STOPPED"
        self.played = []

    def _require_online(self):
        if not self.online:
            raise ConnectionError("No route to host")

    async def play_url(self, url):
        self._require_online()
        self.played.append(url)
        self.playback_state = "PLAYING"

    async def get_playback_state(self):
        self._require_online()
        return self.playback_state


class FakeMappings:
    cards = {
        CARD_A: CardMapping("sonos", "url:a"),
        CARD_B: CardMapping("sonos", "url:b"),
        "lights": CardMapping("lights", "on"),
    }

    def get_mapping(self, card_id):
        return self.cards.get(card_id)


class FakeWebSockets:
    def __init__(self):
        self.messages = []

    async def broadcast(self, message):
        self.messages.append(message)


@pytest.fixture
def sonos():
    return FakeSonos()


@pytest.fixture
def sockets():
    return FakeWebSockets()


@pytest.fixture
def tap(sonos, sockets):
    service = IntegrationService(None, sonos, FakeMappings(), sockets)

    def _tap(card_id):
        try:
            asyncio.run(service.handle_card_read(card_id, ""))
        except ConnectionError:
            pass  # the RFID poll loop logs whatever a tap raises

    return _tap


def test_tapping_the_playing_card_does_not_restart_it(tap, sonos):
    tap(CARD_A)
    tap(CARD_A)
    assert sonos.played == ["a"]


def test_same_card_plays_again_after_music_stopped(tap, sonos):
    tap(CARD_A)
    sonos.playback_state = "STOPPED"
    tap(CARD_A)
    assert sonos.played == ["a", "a"]


def test_same_card_plays_again_after_speaker_outage(tap, sonos):
    tap(CARD_A)
    sonos.online = False
    tap(CARD_A)
    sonos.online = True
    sonos.playback_state = "STOPPED"
    tap(CARD_A)
    assert sonos.played == ["a", "a"]


def test_failed_switch_forgets_the_previous_card(tap, sonos):
    """The old queue may already be cleared, so the old card must work again."""
    tap(CARD_A)
    sonos.online = False
    tap(CARD_B)
    sonos.online = True
    tap(CARD_A)
    assert sonos.played == ["a", "a"]


def test_failed_tap_is_reported_once(tap, sonos, sockets):
    sonos.online = False
    tap(CARD_A)
    assert [m["type"] for m in sockets.messages] == ["card_read", "error"]


def test_unknown_card_reports_not_registered(tap, sockets):
    tap("999")
    assert sockets.messages[0]["error"] == "Card not registered"


def test_unsupported_action_is_reported(tap, sockets):
    tap("lights")
    assert sockets.messages[-1]["type"] == "error"
