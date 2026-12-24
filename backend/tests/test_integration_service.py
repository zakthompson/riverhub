import asyncio

import pytest

from services.card_mapping_service import CardMapping
from services.feature_service import FEATURES, MUSIC, Feature, FeatureService
from services.integration_service import IntegrationService, TapResult
from services.routine_service import RoutineService
from services.settings_service import SettingsNotSavedError, SettingsService
from services.sonos_service import SonosState, SpeakerUnreachableError

CARD_A = "111"
CARD_B = "222"
LIGHTS = Feature("lights", "Lights", "Bedside lamp")


class FakeSonos:
    """Speaker stand-in: records what was played and can be taken offline."""

    def __init__(self):
        self.online = True
        self.speaker_name = "Bedroom"
        self.nearby = ["Bedroom", "Office"]
        self.select_error = None
        self.on_state = None
        self.playback_state = "STOPPED"
        self.played = []
        self.commands = []
        self.stop_errors = []
        self.may_play = None

    def _require_online(self):
        if not self.online:
            raise ConnectionError("No route to host")

    async def play_url(self, url):
        self._require_online()
        if self.may_play:
            await self.may_play.wait()
        self.played.append(url)
        self.playback_state = "PLAYING"

    async def get_playback_state(self):
        self._require_online()
        return self.playback_state

    async def selectable_speakers(self):
        return self.nearby

    async def select(self, name):
        self.commands.append(f"select {name}")
        self.speaker_name = name
        self.playback_state = "STOPPED"
        if self.on_state:
            await self.on_state(SonosState(name, True))
        if self.select_error:
            raise self.select_error

    async def pause(self):
        self.commands.append("pause")

    play = next = previous = pause

    async def stop(self):
        self.commands.append("stop")
        self._require_online()
        if self.stop_errors:
            raise self.stop_errors.pop()
        self.playback_state = "STOPPED"


class FakeRfid:
    async def write_card(self, data):
        return True


class FakeMappings:
    def __init__(self):
        self.cards = {
            CARD_A: CardMapping("sonos", "url:a", "Moana"),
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

    async def send_personal(self, message, websocket):
        self.messages.append(message)


@pytest.fixture
def sonos():
    return FakeSonos()


@pytest.fixture
def sockets():
    return FakeWebSockets()


@pytest.fixture
def settings(tmp_path):
    return SettingsService(str(tmp_path / "settings.json"))


@pytest.fixture
def features(settings):
    return FeatureService(settings, (*FEATURES, LIGHTS))


@pytest.fixture
def service(sonos, sockets, features, settings):
    return IntegrationService(
        FakeRfid(), sonos, FakeMappings(), features, RoutineService(settings), sockets
    )


@pytest.fixture
def tap(service):
    return lambda card_id: asyncio.run(service.handle_card_read(card_id, ""))


@pytest.fixture
def set_music(service):
    return lambda enabled: asyncio.run(service.set_feature(MUSIC, enabled))


@pytest.fixture
def stop_pending(sockets):
    """Whether the pages were last told that the speaker still has to be stopped."""
    return lambda: [
        m["stopPending"] for m in sockets.messages if m["type"] == "features"
    ][-1]


@pytest.fixture
def report(service):
    """The poll loop reporting what it found."""

    def _report(is_reachable):
        state = SonosState("Fake", is_reachable, volume=14)
        asyncio.run(service.handle_sonos_state(state))

    return _report


@pytest.fixture
def send(service):
    return lambda message: asyncio.run(service.handle_websocket_message(message, None))


def test_tapping_the_playing_card_does_not_restart_it(tap, sonos):
    tap(CARD_A)
    tap(CARD_A)
    assert sonos.played == ["a"]


def test_the_playing_card_can_be_tried_again_after_editing_it(tap, service, sonos):
    tap(CARD_A)
    service.card_mappings.cards[CARD_A] = CardMapping("sonos", "url:new", "Moana")
    tap(CARD_A)
    assert sonos.played == ["a", "new"]


def test_renaming_the_playing_card_does_not_restart_it(tap, service, sonos):
    tap(CARD_A)
    service.card_mappings.cards[CARD_A] = CardMapping("sonos", "url:a", "Renamed")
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


def test_taps_report_their_outcome(tap, sonos):
    assert tap(CARD_A) == TapResult(True, "Tapped Moana")
    assert tap(CARD_A) == TapResult(True, "Moana is already playing")
    assert tap("999") == TapResult(False, "Card not registered")
    sonos.online = False
    assert tap(CARD_B) == TapResult(False, "No route to host")


def test_cards_do_nothing_while_music_is_off(tap, set_music, sonos, sockets):
    set_music(False)
    sonos.commands.clear()
    assert tap(CARD_A) == TapResult(False, "Music is off")
    assert sonos.played == [] and sonos.commands == []
    message = sockets.messages[-1]
    assert message["ignored"] and message["reason"] == "Music is off"


def test_cards_of_other_types_ignore_the_music_switch(tap, set_music):
    set_music(False)
    assert "Unsupported" in tap("lights").message


def test_turning_music_off_stops_it_and_tells_every_page(
    tap, set_music, sonos, sockets
):
    tap(CARD_A)
    assert set_music(False) == []
    assert sonos.playback_state == "STOPPED"
    assert sockets.messages[-1]["features"][0]["enabled"] is False


def test_turning_music_back_on_resumes_nothing(tap, set_music, sonos):
    tap(CARD_A)
    set_music(False)
    set_music(True)
    assert sonos.playback_state == "STOPPED"
    tap(CARD_A)
    assert sonos.played == ["a", "a"]


def test_turning_music_off_beats_a_tap_that_is_still_starting(
    service, features, sonos
):
    async def scenario():
        sonos.may_play = asyncio.Event()
        starting = asyncio.create_task(service.handle_card_read(CARD_A))
        await asyncio.sleep(0)
        waiting = asyncio.create_task(service.handle_card_read(CARD_B))
        turning_off = asyncio.create_task(service.set_feature(MUSIC, False))
        await asyncio.sleep(0.01)
        assert not features.is_enabled(MUSIC)
        sonos.may_play.set()
        await asyncio.gather(starting, waiting, turning_off)

    asyncio.run(scenario())
    assert sonos.played == ["a"]
    assert sonos.playback_state == "STOPPED"


def test_a_failed_stop_is_retried_until_it_works(
    tap, set_music, report, sonos, stop_pending
):
    tap(CARD_A)
    sonos.stop_errors = [TimeoutError(), TimeoutError()]
    set_music(False)
    assert stop_pending()
    report(is_reachable=False)
    assert sonos.commands == ["stop"]
    for _ in range(4):
        report(is_reachable=True)
    assert sonos.commands == ["stop"] * 3
    assert sonos.playback_state == "STOPPED"
    assert not stop_pending()


def test_switching_another_feature_leaves_the_speaker_alone(
    service, set_music, report, sonos
):
    set_music(False)
    sonos.commands.clear()
    sonos.stop_errors = [TimeoutError()]
    asyncio.run(service.set_feature("lights", True))
    report(is_reachable=True)
    assert sonos.commands == []


def test_switching_another_feature_keeps_a_pending_stop(
    service, set_music, report, sonos
):
    sonos.stop_errors = [TimeoutError()]
    set_music(False)
    asyncio.run(service.set_feature("lights", True))
    report(is_reachable=True)
    assert sonos.commands == ["stop", "stop"]


@pytest.mark.parametrize("forget", ["set_music", "forget_playback"])
def test_a_pending_stop_can_be_called_off(service, set_music, report, sonos, forget):
    sonos.stop_errors = [TimeoutError()]
    set_music(False)
    if forget == "set_music":
        set_music(True)
    else:
        service.forget_playback()
    report(is_reachable=True)
    assert sonos.commands == ["stop"]


def test_music_turns_off_even_if_the_choice_is_not_saved(
    tap, set_music, sonos, features, monkeypatch
):
    def fail(key, value):
        raise SettingsNotSavedError("disk full")

    monkeypatch.setattr(features._settings, "save", fail)
    tap(CARD_A)
    assert "Couldn't save" in set_music(False)[0]
    assert sonos.playback_state == "STOPPED"


@pytest.mark.parametrize(
    "message", [{"type": "sonos_pause"}, {"type": "sonos_play_url", "url": "a"}]
)
def test_playback_commands_are_refused_while_music_is_off(
    set_music, send, sonos, sockets, message
):
    set_music(False)
    sonos.commands.clear()
    send(message)
    assert sonos.commands == [] and sonos.played == []
    assert sockets.messages[-1]["message"] == "Music is off"


def test_other_messages_still_work_while_music_is_off(set_music, send, sockets):
    set_music(False)
    send({"type": "write_request", "data": "x"})
    assert sockets.messages[-1]["type"] == "write_complete"


def test_a_new_page_gets_the_current_state_at_once(service, report, sockets):
    asyncio.run(service.send_current_state(None))
    assert [m["type"] for m in sockets.messages] == ["features", "routines"]
    report(is_reachable=True)
    sockets.messages.clear()
    asyncio.run(service.send_current_state(None))
    assert [m["type"] for m in sockets.messages] == [
        "features",
        "routines",
        "sonos_state",
    ]
    assert sockets.messages[2]["volume"] == 14


@pytest.fixture
def select_speaker(service, sonos):
    sonos.on_state = service.handle_sonos_state
    # Waiting for itself would hang the hub, so don't let it hang the tests
    return lambda name: asyncio.run(asyncio.wait_for(service.select_speaker(name), 1))


def test_switching_speaker_stops_the_old_one_first(tap, select_speaker, sonos):
    tap(CARD_A)
    assert select_speaker("Office") == []
    assert sonos.commands == ["stop", "select Office"]


def test_switching_speaker_leaves_an_idle_one_alone(select_speaker, sonos):
    """Stopping also clears the queue, which may be someone else's"""
    select_speaker("Office")
    assert sonos.commands == ["select Office"]


def test_the_same_card_plays_on_the_new_speaker(tap, select_speaker, sonos):
    tap(CARD_A)
    select_speaker("Office")
    sonos.playback_state = "PLAYING"  # for another reason than the card
    tap(CARD_A)
    assert sonos.played == ["a", "a"]


def test_a_speaker_that_cannot_be_found_changes_nothing(tap, select_speaker, sonos):
    tap(CARD_A)
    with pytest.raises(SpeakerUnreachableError, match="Den"):
        select_speaker("Den")
    assert sonos.commands == []


def test_choosing_the_current_speaker_does_not_interrupt_it(
    tap, select_speaker, sonos
):
    tap(CARD_A)
    assert select_speaker("Bedroom") == []
    assert sonos.commands == []


def test_can_switch_away_from_an_unreachable_speaker(select_speaker, sonos):
    sonos.online = False
    [warning] = select_speaker("Office")
    assert "Bedroom" in warning
    assert sonos.speaker_name == "Office"


def test_switching_speaker_calls_off_a_pending_stop(
    set_music, select_speaker, sonos, stop_pending
):
    """The new speaker did nothing wrong, and the old one is out of reach"""
    sonos.online = False
    set_music(False)
    assert stop_pending()
    sonos.commands.clear()
    select_speaker("Office")
    assert sonos.commands == ["select Office"]
    assert not stop_pending()


def test_a_speaker_choice_that_is_not_saved_still_applies(select_speaker, sonos):
    sonos.select_error = SettingsNotSavedError("disk full")
    assert "Couldn't save" in select_speaker("Office")[0]
    assert sonos.speaker_name == "Office"


def test_switching_speaker_waits_for_a_tap_that_is_still_starting(service, sonos):
    async def scenario():
        sonos.may_play = asyncio.Event()
        starting = asyncio.create_task(service.handle_card_read(CARD_A))
        await asyncio.sleep(0)
        switching = asyncio.create_task(service.select_speaker("Office"))
        await asyncio.sleep(0.01)
        assert sonos.speaker_name == "Bedroom"
        sonos.may_play.set()
        await asyncio.gather(starting, switching)

    asyncio.run(scenario())
    assert sonos.commands == ["stop", "select Office"]


def test_a_changed_routine_is_sent_to_every_page(service, sockets):
    warnings = asyncio.run(service.set_routine("night", ["bath", "pray"]))
    assert warnings == []
    assert sockets.messages == [
        {"type": "routines", "routines": {"morning": [], "night": ["bath", "pray"]}}
    ]


def test_a_routine_that_cannot_be_saved_still_changes(
    service, sockets, settings, monkeypatch
):
    def fail(key, value):
        raise SettingsNotSavedError("disk full")

    monkeypatch.setattr(settings, "save", fail)
    warnings = asyncio.run(service.set_routine("night", ["bath"]))
    assert "undone when the hub restarts" in warnings[0]
    assert sockets.messages[-1]["routines"]["night"] == ["bath"]
