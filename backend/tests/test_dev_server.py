import json

import pytest
from fastapi.testclient import TestClient

import dev_server
from dev import routes, switchable_speaker
from dev.hub import HubUnavailableError
from dev.simulated_speaker import SimulatedSpeaker
from services.card_mapping_service import CardMapping

OFFICE = "Office"
NURSERY = "Nursery Speaker"
MOANA = {"type": "sonos", "data": "url:https://x/album/1", "name": "Moana"}
MAX_MESSAGES = 500


@pytest.fixture
def session_file(tmp_path):
    path = tmp_path / "session.json"
    path.touch()  # as mktemp leaves it
    return path


@pytest.fixture
def start(tmp_path, session_file, monkeypatch):
    """Start the dev server. Starting it again is a reload."""
    cards = tmp_path / "cards.json"
    cards.write_text(json.dumps({"cards": {"1": MOANA}}))

    def fake_real_speaker(name):
        speaker = SimulatedSpeaker(dev_server_cards, poll_interval=0.01)
        speaker.speaker_name = name
        return speaker

    class dev_server_cards:
        mappings = {"1": CardMapping(**MOANA)}

    monkeypatch.setattr(dev_server, "CARD_MAPPINGS_FILE", str(cards))
    monkeypatch.setattr(dev_server, "SETTINGS_FILE", str(tmp_path / "settings.json"))
    monkeypatch.setattr(dev_server, "SESSION_FILE", session_file)
    monkeypatch.setattr(dev_server, "RFID_POLL_INTERVAL", 0.01)
    monkeypatch.setattr(dev_server, "RFID_REMOVAL_SECONDS", 0.05)
    monkeypatch.setattr(dev_server, "SONOS_OPTIONS", {"poll_interval": 0.01})
    monkeypatch.setattr(dev_server, "create_real_speaker", fake_real_speaker)
    return lambda: TestClient(dev_server.create_dev_app())


@pytest.fixture
def client(start):
    with start() as client:
        yield client


def wait_for(websocket, **expected):
    """The next message containing the expected values."""
    for _ in range(MAX_MESSAGES):
        message = websocket.receive_json()
        if expected.items() <= message.items():
            return message
    raise AssertionError(f"Never received {expected}")


def tap(client, card_id="1"):
    assert client.post(f"/dev/cards/{card_id}/tap").json() == {"success": True}


def select(client, name, confirmed=False):
    return client.put("/dev/speaker", json={"name": name, "confirmed": confirmed})


def test_starts_on_none(client):
    assert client.get("/dev/speaker").json() == {"name": None, "isReachable": True}


def test_tap_plays_on_the_simulated_speaker(client):
    with client.websocket_connect("/ws") as websocket:
        tap(client)
        assert wait_for(websocket, type="card_read", cardId="1")["name"] == "Moana"
        state = wait_for(websocket, type="sonos_state", playbackState="PLAYING")
    assert state["currentTrack"]["title"] == "Moana – Track 1"


def test_tapping_an_unknown_card_is_reported(client):
    with client.websocket_connect("/ws") as websocket:
        tap(client, "999")
        message = wait_for(websocket, type="card_read", cardId="999")
    assert message["error"] == "Card not registered"


def test_same_card_plays_after_switching_speaker(client):
    with client.websocket_connect("/ws") as websocket:
        tap(client)
        wait_for(websocket, type="sonos_state", playbackState="PLAYING")
        select(client, OFFICE)
        # Playing already, for another reason than the card
        client.app.state.services.sonos._current._load("Something else")
        wait_for(websocket, type="sonos_state", speakerName=OFFICE)
        for _ in range(50):  # let the card count as lifted
            wait_for(websocket, type="sonos_state")
        tap(client)
        assert "ignored" not in wait_for(websocket, type="card_read")


def test_speaker_and_playback_survive_a_reload(start):
    with start() as client, client.websocket_connect("/ws") as websocket:
        tap(client)
        wait_for(websocket, type="sonos_state", playbackState="PLAYING")

    with start() as client:
        with client.websocket_connect("/ws") as websocket:
            state = wait_for(websocket, type="sonos_state")
        assert state["playbackState"] == "PLAYING"
        assert state["currentTrack"]["title"] == "Moana – Track 1"
        select(client, OFFICE)

    with start() as client:
        assert client.get("/dev/speaker").json()["name"] == OFFICE


def test_new_run_starts_on_none(start, monkeypatch, tmp_path):
    with start() as client:
        select(client, OFFICE)
    new_session = tmp_path / "new.json"
    new_session.touch()
    monkeypatch.setattr(dev_server, "SESSION_FILE", new_session)
    with start() as client:
        assert client.get("/dev/speaker").json()["name"] is None


@pytest.mark.parametrize("content", ["{oops", "[]", '{"speaker": "Office"}'])
def test_unreadable_session_starts_on_none(start, session_file, content):
    session_file.write_text(content)
    with start() as client:
        assert client.get("/dev/speaker").json()["name"] is None


def test_works_without_a_session_file(start, monkeypatch):
    monkeypatch.setattr(dev_server, "SESSION_FILE", None)
    with start() as client:
        assert select(client, OFFICE).json()["name"] == OFFICE


def test_nursery_needs_confirmation(client):
    assert select(client, NURSERY).status_code == 409
    assert client.get("/dev/speaker").json()["name"] is None
    assert select(client, NURSERY, confirmed=True).json()["name"] == NURSERY


def test_protected_speakers_are_flagged(client, monkeypatch):
    monkeypatch.setattr(
        switchable_speaker, "discover_speaker_names", lambda: [NURSERY, OFFICE]
    )
    assert client.get("/dev/speakers").json() == {
        "speakers": [
            {"name": NURSERY, "needsConfirmation": True},
            {"name": OFFICE, "needsConfirmation": False},
        ]
    }


def choose_on_phone(client, name):
    return client.put("/api/speaker", json={"name": name})


@pytest.fixture
def nearby(monkeypatch):
    monkeypatch.setattr(
        switchable_speaker, "discover_speaker_names", lambda: [NURSERY, OFFICE]
    )


def test_the_phone_page_is_not_offered_protected_speakers(client, nearby):
    speakers = client.get("/api/speakers").json()["speakers"]
    assert speakers == [SimulatedSpeaker.speaker_name, OFFICE]
    assert choose_on_phone(client, NURSERY).status_code == 404
    assert client.get("/dev/speaker").json()["name"] is None


def test_the_phone_page_can_switch_to_a_real_speaker_and_back(client, nearby):
    assert choose_on_phone(client, OFFICE).status_code == 200
    assert client.get("/dev/speaker").json()["name"] == OFFICE
    assert choose_on_phone(client, SimulatedSpeaker.speaker_name).status_code == 200
    assert client.get("/dev/speaker").json()["name"] is None


def test_a_speaker_chosen_in_development_is_not_saved(client, nearby, tmp_path):
    """The real app, run from the same folder, would start playing on it"""
    choose_on_phone(client, OFFICE)
    assert not (tmp_path / "settings.json").exists()


def test_failed_discovery_is_reported(client, monkeypatch):
    def fail():
        raise ConnectionError("network is down")

    monkeypatch.setattr(switchable_speaker, "discover_speaker_names", fail)
    response = client.get("/dev/speakers")
    assert response.status_code == 502
    assert "network is down" in response.json()["detail"]


def test_pull_merges_hub_cards(client, monkeypatch):
    frozen = CardMapping("sonos", "url:b", "Frozen")
    monkeypatch.setattr(routes, "fetch_hub_cards", lambda url: {"2": frozen})
    assert client.post("/dev/cards/pull").json() == {"pulled": 1, "total": 2}
    assert set(client.get("/api/cards").json()["cards"]) == {"1", "2"}


def test_failed_pull_changes_nothing(client, monkeypatch):
    def fail(url):
        raise HubUnavailableError("Can't reach the hub")

    monkeypatch.setattr(routes, "fetch_hub_cards", fail)
    response = client.post("/dev/cards/pull")
    assert response.status_code == 502
    assert response.json()["detail"] == "Can't reach the hub"
    assert client.get("/api/cards").json() == {"cards": {"1": MOANA}}


def test_blank_protected_speakers_setting_protects_none():
    assert dev_server.parse_names("") == frozenset()
    assert dev_server.parse_names(" Nursery Speaker, Den ") == {NURSERY, "Den"}


def test_tapping_does_nothing_while_music_is_off(client):
    client.put("/api/features/music", json={"enabled": False})
    with client.websocket_connect("/ws") as websocket:
        tap(client)
        assert wait_for(websocket, type="card_read")["reason"] == "Music is off"
        state = wait_for(websocket, type="sonos_state")
    assert state["currentTrack"] is None
