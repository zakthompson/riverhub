import asyncio
import threading
import time
from types import SimpleNamespace

import pytest

from dev import switchable_speaker
from dev.switchable_speaker import (
    ConfirmationRequiredError,
    GuardedSonosService,
    ProtectedSpeakerError,
    SwitchableSpeaker,
    discover_speaker_names,
)

OFFICE = "Office"
NURSERY = "Nursery Speaker"
PROTECTED = frozenset({NURSERY})


def guarded_service(name, grouped_with=()):
    """A connected service whose speaker records what it is asked to do."""
    calls = []
    service = GuardedSonosService(name, PROTECTED)
    service._speaker = SimpleNamespace(
        play=lambda: calls.append("play"),
        zone_group_state=SimpleNamespace(clear_cache=lambda: calls.append("refresh")),
        group=SimpleNamespace(
            members=[SimpleNamespace(player_name=n) for n in (name, *grouped_with)]
        ),
    )
    service._reachable = True
    return service, calls


def test_refuses_commands_while_grouped_with_a_protected_speaker():
    service, calls = guarded_service(OFFICE, grouped_with=[NURSERY])
    with pytest.raises(ProtectedSpeakerError, match=f"{OFFICE}.*{NURSERY}"):
        asyncio.run(service.play())
    assert "play" not in calls


def test_allows_commands_when_not_grouped():
    service, calls = guarded_service(OFFICE, grouped_with=["Living Room"])
    asyncio.run(service.play())
    assert calls == ["refresh", "play"]


def test_a_protected_speaker_chosen_on_purpose_works():
    service, calls = guarded_service(NURSERY)
    asyncio.run(service.play())
    assert "play" in calls


class FakeSpeaker:
    def __init__(self, name, log, reachable):
        self.speaker_name = name
        self.log = log
        self.reachable = reachable
        self.release = None

    def is_reachable(self):
        return self.reachable

    async def start_polling(self, callback):
        self.log.append((self.speaker_name, "start_polling", callback))

    def stop_polling(self):
        self.log.append((self.speaker_name, "stop_polling"))

    async def play_url(self, url):
        if self.release:
            await self.release.wait()
        self.log.append((self.speaker_name, "play_url", url))


@pytest.fixture
def log():
    return []


@pytest.fixture
def make_speaker(log):
    def _make(selected=None):
        return SwitchableSpeaker(
            create_simulated=lambda: FakeSpeaker("Simulated", log, reachable=True),
            create_real=lambda name: FakeSpeaker(name, log, reachable=False),
            protected=PROTECTED,
            selected=selected,
        )

    return _make


def test_starts_on_the_simulated_speaker(make_speaker):
    speaker = make_speaker()
    assert speaker.selected is None
    assert speaker.speaker_name == "Simulated"
    assert speaker.is_reachable()


def test_can_start_on_a_restored_speaker(make_speaker, log):
    speaker = make_speaker(selected=NURSERY)
    assert speaker.selected == speaker.speaker_name == NURSERY
    assert log == []


def test_protected_speaker_needs_confirmation(make_speaker):
    speaker = make_speaker()
    assert speaker.needs_confirmation(NURSERY)
    assert not speaker.needs_confirmation(OFFICE)

    with pytest.raises(ConfirmationRequiredError):
        asyncio.run(speaker.select(NURSERY))
    assert speaker.selected is None

    asyncio.run(speaker.select(NURSERY, confirmed=True))
    assert speaker.selected == NURSERY


def test_switching_moves_polling_and_commands(make_speaker, log):
    states = []

    async def callback(state):
        states.append(state)
        log.append("reported")

    async def scenario():
        speaker = make_speaker()
        await speaker.start_polling(callback)
        await speaker.select(OFFICE)
        await speaker.play_url("a")

    asyncio.run(scenario())
    assert log == [
        ("Simulated", "start_polling", callback),
        ("Simulated", "stop_polling"),
        "reported",
        (OFFICE, "start_polling", callback),
        (OFFICE, "play_url", "a"),
    ]
    # The screen must not keep showing the old speaker while the new one is found
    assert [(s.speaker_name, s.is_reachable) for s in states] == [(OFFICE, False)]


def test_switching_to_a_reachable_speaker_shows_no_outage(make_speaker, log):
    async def callback(state):
        log.append("reported")

    async def scenario():
        speaker = make_speaker(selected=OFFICE)
        await speaker.start_polling(callback)
        await speaker.select(None)

    asyncio.run(scenario())
    assert "reported" not in log


def test_switch_waits_for_a_command_in_progress(make_speaker, log):
    """Cutting off a tap mid-play would end the card reader's poll loop."""

    async def scenario():
        speaker = make_speaker()
        release = speaker._current.release = asyncio.Event()
        play = asyncio.create_task(speaker.play_url("a"))
        await asyncio.sleep(0)
        switch = asyncio.create_task(speaker.select(OFFICE))
        await asyncio.sleep(0.01)
        assert not switch.done() and log == []
        release.set()
        await play
        await switch

    asyncio.run(scenario())
    assert log == [("Simulated", "play_url", "a"), ("Simulated", "stop_polling")]


def test_unknown_commands_are_an_attribute_error(make_speaker):
    with pytest.raises(AttributeError):
        make_speaker().explode


def test_discovery_lists_each_name_once(monkeypatch):
    devices = [SimpleNamespace(player_name=n) for n in (OFFICE, "Den", OFFICE)]
    monkeypatch.setattr(switchable_speaker.soco, "discover", lambda timeout: devices)
    assert discover_speaker_names() == ["Den", OFFICE]


def test_discovery_handles_no_speakers(monkeypatch):
    monkeypatch.setattr(switchable_speaker.soco, "discover", lambda timeout: None)
    assert discover_speaker_names() == []


def test_speakers_and_discovery_never_use_soco_at_once(monkeypatch):
    """SoCo's shared caches are unlocked, and the group check relies on them."""
    active, overlaps = [], []

    def use_soco(*args, **kwargs):
        overlaps.extend(active)
        active.append("busy")
        time.sleep(0.02)
        active.pop()

    monkeypatch.setattr(switchable_speaker.soco, "discover", use_soco)

    async def scenario():
        services = [GuardedSonosService(n, PROTECTED) for n in (OFFICE, "Den")]
        speaker = SwitchableSpeaker(lambda: None, lambda name: services[0], PROTECTED)
        await asyncio.gather(
            *(service._run(use_soco) for service in services),
            speaker.list_speakers(),
        )

    asyncio.run(scenario())
    assert overlaps == []


def test_switching_does_not_cancel_a_search(monkeypatch):
    searching, release = threading.Event(), threading.Event()

    def discover(timeout):
        searching.set()
        release.wait(1)
        return [SimpleNamespace(player_name=OFFICE)]

    monkeypatch.setattr(switchable_speaker.soco, "discover", discover)

    async def scenario():
        speaker = SwitchableSpeaker(
            create_simulated=lambda: FakeSpeaker("Simulated", [], reachable=True),
            create_real=lambda name: GuardedSonosService(name, PROTECTED),
            protected=PROTECTED,
            selected=OFFICE,
        )
        blocker = asyncio.create_task(asyncio.to_thread(discover_speaker_names))
        await asyncio.to_thread(searching.wait, 1)
        searches = [asyncio.create_task(speaker.list_speakers()) for _ in range(2)]
        await asyncio.sleep(0.05)
        await speaker.select(None)
        release.set()
        await blocker
        return await asyncio.gather(*searches)

    assert asyncio.run(scenario()) == [[OFFICE], [OFFICE]]
