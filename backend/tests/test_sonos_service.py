import asyncio
from types import SimpleNamespace

import pytest

from services import sonos_service
from services.sonos_service import (
    SonosService,
    SpeakerUnreachableError,
    build_magic_packet,
    parse_track,
)

NAME = "Nursery"
MAC = "38-42-0B-00-00-01"


class FakeSpeaker:
    def __init__(self, ip_address, name=NAME):
        self.ip_address = ip_address
        self.name = self.player_name = name
        self.online = True
        self.is_coordinator = True
        self.volume = 20
        self.calls = []
        self.zone_group_state = SimpleNamespace(clear_cache=lambda: None)

    def _require_online(self):
        if not self.online:
            raise ConnectionError("No route to host")

    def get_speaker_info(self, refresh, timeout):
        self._require_online()
        return {"zone_name": self.name, "mac_address": MAC}

    def get_current_transport_info(self):
        self._require_online()
        return {"current_transport_state": "PLAYING"}

    def get_current_track_info(self):
        self._require_online()
        return {"title": "Song", "uri": "x"}

    def __getattr__(self, method):
        if method.startswith("__"):
            raise AttributeError(method)
        return lambda *args, **kwargs: self.calls.append(method)


@pytest.fixture
def network(monkeypatch):
    """Speakers that discovery finds. Mutate to change the network."""
    speakers = []
    wakes = []
    monkeypatch.setattr(
        sonos_service.soco,
        "discover",
        lambda timeout: {s for s in speakers if s.online} or None,
    )
    monkeypatch.setattr(
        sonos_service.socket,
        "create_connection",
        lambda *args: SimpleNamespace(close=lambda: None),
    )
    monkeypatch.setattr(sonos_service, "send_wake_on_lan", wakes.append)
    return SimpleNamespace(speakers=speakers, wakes=wakes)


@pytest.fixture
def service():
    return SonosService(NAME, failure_threshold=2)


def poll(service):
    return asyncio.run(service.poll_once())


def test_connects_by_name(service, network):
    network.speakers += [FakeSpeaker("10.0.0.1", "Office"), FakeSpeaker("10.0.0.2")]
    state = poll(service)
    assert state.is_reachable and state.is_playing
    assert state.current_track.title == "Song"


def test_outage_clears_stale_state_after_threshold(service, network):
    speaker = FakeSpeaker("10.0.0.2")
    network.speakers.append(speaker)
    poll(service)

    speaker.online = False
    assert poll(service) is None  # a single blip is tolerated
    state = poll(service)
    assert not state.is_reachable
    assert state.current_track is None and not state.is_playing


def test_blips_do_not_accumulate(service, network):
    speaker = FakeSpeaker("10.0.0.2")
    network.speakers.append(speaker)
    for _ in range(5):
        speaker.online = True
        assert poll(service).is_reachable
        speaker.online = False
        assert poll(service) is None


def test_recovers_at_the_same_address(service, network):
    speaker = FakeSpeaker("10.0.0.2")
    network.speakers.append(speaker)
    poll(service)
    speaker.online = False
    poll(service), poll(service)
    speaker.online = True
    assert poll(service).is_reachable


def test_recovers_when_address_now_belongs_to_another_speaker(service, network):
    original = FakeSpeaker("10.0.0.2")
    network.speakers.append(original)
    poll(service)
    original.online = False
    poll(service), poll(service)

    original.online, original.name = True, "Office"
    moved = FakeSpeaker("10.0.0.9")
    network.speakers.append(moved)
    assert poll(service).is_reachable
    asyncio.run(service.pause())
    assert moved.calls == ["pause"] and original.calls == []


def test_commands_fail_fast_while_unreachable(service, network):
    with pytest.raises(SpeakerUnreachableError):
        asyncio.run(service.play())


def test_wakes_a_known_speaker_while_reconnecting(service, network):
    speaker = FakeSpeaker("10.0.0.2")
    network.speakers.append(speaker)
    poll(service)
    assert network.wakes == []
    speaker.online = False
    poll(service), poll(service), poll(service)
    assert network.wakes == [MAC]


def test_long_outage_logs_once(service, network, caplog):
    for _ in range(20):
        poll(service)
    assert len(caplog.records) == 1


def test_playing_leaves_a_group_first(service, network):
    speaker = FakeSpeaker("10.0.0.2")
    speaker.is_coordinator = False
    network.speakers.append(speaker)
    poll(service)
    asyncio.run(service.play_url("x-rincon-playlist:1"))
    assert speaker.calls == [
        "unjoin",
        "clear_queue",
        "add_uri_to_queue",
        "play_from_queue",
    ]


def test_stopping_leaves_a_group_first(service, network):
    """A speaker that follows another one refuses to stop"""
    speaker = FakeSpeaker("10.0.0.2")
    speaker.is_coordinator = False
    network.speakers.append(speaker)
    poll(service)
    asyncio.run(service.stop())
    assert speaker.calls == ["unjoin", "stop", "clear_queue"]


def test_lists_the_speakers_to_choose_from(service, network):
    network.speakers += [FakeSpeaker("10.0.0.2"), FakeSpeaker("10.0.0.1", "Den")]
    assert asyncio.run(service.selectable_speakers()) == ["Den", NAME]


def test_switching_speaker_moves_commands_and_reports_it(network):
    old, new = FakeSpeaker("10.0.0.2"), FakeSpeaker("10.0.0.1", "Office")
    network.speakers += [old, new]
    states, chosen = [], []
    service = SonosService(NAME, poll_interval=60, on_select=chosen.append)

    async def report(state):
        states.append(state.speaker_name)

    async def scenario():
        await service.start_polling(report)
        while not states:
            await asyncio.sleep(0.01)
        await service.select("Office")
        await service.pause()
        service.stop_polling()

    asyncio.run(scenario())
    assert old.calls == [] and new.calls == ["pause"]
    # Without waiting for the next poll, which can be seconds away
    assert states == [NAME, "Office"]
    assert chosen == ["Office"]


def test_stays_on_the_current_speaker_if_the_new_one_is_not_found(network):
    speaker = FakeSpeaker("10.0.0.2")
    network.speakers.append(speaker)
    chosen = []
    service = SonosService(NAME, on_select=chosen.append)
    poll(service)
    with pytest.raises(SpeakerUnreachableError):
        asyncio.run(service.select("Office"))
    asyncio.run(service.pause())
    assert service.speaker_name == NAME and speaker.calls == ["pause"]
    assert chosen == []


def test_can_switch_during_an_outage(service, network):
    poll(service)
    assert not service.is_reachable()
    network.speakers.append(FakeSpeaker("10.0.0.1", "Office"))
    asyncio.run(service.select("Office"))
    assert service.is_reachable() and service.speaker_name == "Office"


def test_magic_packet():
    packet = build_magic_packet(MAC)
    assert len(packet) == 102
    assert packet[:6] == b"\xff" * 6 and packet[6:12] == bytes.fromhex("38420B000001")
    with pytest.raises(ValueError):
        build_magic_packet("nope")


def test_parse_track_falls_back_to_filename():
    assert parse_track({"title": "", "uri": "http://x/My%20Song.mp3"}).title == "My Song"
    assert parse_track({"title": "", "uri": ""}) is None
