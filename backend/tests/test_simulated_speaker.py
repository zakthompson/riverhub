import asyncio
from types import SimpleNamespace

import pytest

from dev.simulated_speaker import SimulatedPlayback, SimulatedSpeaker
from services.card_mapping_service import CardMapping

ALBUM = "https://x/album/1"
UNNAMED = "https://x/My%20Song.mp3"

CARDS = SimpleNamespace(
    mappings={
        "1": CardMapping("lights", {"scene": "bed"}, "Bed"),
        "2": CardMapping("sonos", f"url:{ALBUM}", "Moana"),
        "3": CardMapping("sonos", f"url:{UNNAMED}"),
    }
)


@pytest.fixture
def speaker():
    return SimulatedSpeaker(CARDS)


def run(*commands):
    async def _run():
        for command in commands:
            await command

    asyncio.run(_run())


def test_starts_idle_and_reachable(speaker):
    state = speaker.state()
    assert speaker.is_reachable() and state.is_reachable
    assert state.playback_state == "STOPPED"
    assert state.current_track is None
    assert state.volume == 20


def test_playing_a_card_shows_its_name(speaker):
    run(speaker.play_url(ALBUM))
    state = speaker.state()
    assert state.playback_state == "PLAYING"
    assert state.current_track.title == "Moana – Track 1"
    assert state.current_track.artist == "Simulated artist"
    assert state.current_track.album == "Moana"


def test_unnamed_card_falls_back_to_the_link(speaker):
    run(speaker.play_url(UNNAMED))
    assert speaker.state().current_track.title == "My Song – Track 1"


def test_favorite_uses_its_title(speaker):
    run(speaker.play_favorite_by_title("Mr. Bean"))
    assert speaker.state().current_track.title == "Mr. Bean – Track 1"


def test_pause_and_resume(speaker):
    run(speaker.play_url(ALBUM), speaker.pause())
    assert speaker.state().playback_state == "PAUSED_PLAYBACK"
    assert speaker.state().current_track.title == "Moana – Track 1"
    run(speaker.play())
    assert speaker.state().playback_state == "PLAYING"


def test_next_and_previous_stop_at_the_ends(speaker):
    run(speaker.play_url(ALBUM), speaker.previous())
    assert speaker.state().current_track.title == "Moana – Track 1"
    run(*[speaker.next() for _ in range(10)])
    assert speaker.state().current_track.title == "Moana – Track 5"


def test_new_card_starts_from_its_first_track(speaker):
    run(speaker.play_url(ALBUM), speaker.next(), speaker.play_url(UNNAMED))
    assert speaker.state().current_track.title == "My Song – Track 1"


def test_stop_clears_the_track(speaker):
    run(speaker.play_url(ALBUM), speaker.stop())
    assert speaker.state().playback_state == "STOPPED"
    assert speaker.state().current_track is None


def test_play_and_pause_with_nothing_loaded_do_nothing(speaker):
    run(speaker.play(), speaker.pause())
    assert speaker.state().playback_state == "STOPPED"


def test_volume(speaker):
    run(speaker.set_volume(35))
    assert speaker.state().volume == 35


def test_resumes_saved_playback():
    speaker = SimulatedSpeaker(
        CARDS, playback=SimulatedPlayback("Moana", 3, "PLAYING", 35)
    )
    assert speaker.state().current_track.title == "Moana – Track 3"
    assert speaker.state().volume == 35
    assert asyncio.run(speaker.get_playback_state()) == "PLAYING"


def test_reports_each_change():
    changes = []
    speaker = SimulatedSpeaker(CARDS, on_change=changes.append)
    run(speaker.play_url(ALBUM), speaker.set_volume(35))
    assert [c.volume for c in changes] == [20, 35]
    assert changes[-1] == SimulatedPlayback("Moana", 1, "PLAYING", 35)


def test_polling_reports_state():
    async def first_state():
        states = asyncio.Queue()
        speaker = SimulatedSpeaker(CARDS, poll_interval=0.01)
        await speaker.start_polling(states.put)
        try:
            return await asyncio.wait_for(states.get(), 1)
        finally:
            speaker.stop_polling()

    assert asyncio.run(first_state()).is_reachable


def test_polling_survives_a_failed_callback():
    async def count_calls():
        calls = []

        async def failing(state):
            calls.append(state)
            raise ConnectionError("client went away")

        speaker = SimulatedSpeaker(CARDS, poll_interval=0.001)
        await speaker.start_polling(failing)
        await asyncio.sleep(0.05)
        speaker.stop_polling()
        return len(calls)

    assert asyncio.run(count_calls()) > 1
