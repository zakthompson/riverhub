import asyncio
from types import SimpleNamespace

import pytest
from fastapi import FastAPI, WebSocketDisconnect
from fastapi.testclient import TestClient

import main
from services.rfid_service import RFIDService
from services.settings_service import SettingsService


class FakeSpeaker:
    speaker_name = "Fake"

    def is_reachable(self):
        return True

    async def start_polling(self, callback):
        pass

    async def selectable_speakers(self):
        return ["Fake", "Office"]

    async def get_playback_state(self):
        return "STOPPED"

    async def select(self, name):
        self.speaker_name = name

    def stop_polling(self):
        pass

    async def _command(self, *args):
        pass

    play = pause = next = previous = stop = play_url = _command


@pytest.fixture
def start(tmp_path):
    """Start the app. Starting it again is a restart."""
    return lambda: TestClient(
        main.create_app(
            create_rfid=lambda: RFIDService(mode="mock", poll_interval=60),
            create_sonos=lambda card_mappings, settings: FakeSpeaker(),
            card_mappings_file=str(tmp_path / "cards.json"),
            settings_file=str(tmp_path / "settings.json"),
        )
    )


@pytest.fixture
def client(start):
    with start() as client:
        yield client


def test_health_reports_the_injected_speaker(client):
    assert client.get("/health").json()["sonos"] == {
        "connected": True,
        "speaker": "Fake",
    }


def test_cards_can_be_added_listed_and_deleted(client):
    card = {"type": "sonos", "data": "url:a", "name": "A"}
    assert client.post("/api/cards/1", json=card).status_code == 200
    assert client.get("/api/cards").json() == {"cards": {"1": card}}
    assert client.delete("/api/cards/1").status_code == 200
    assert client.delete("/api/cards/1").status_code == 404


def test_websocket_messages_reach_the_services(client):
    with client.websocket_connect("/ws") as websocket:
        assert websocket.receive_json()["type"] == "features"
        assert websocket.receive_json()["type"] == "routines"
        websocket.send_json({"type": "write_request", "data": "x"})
        assert websocket.receive_json() == {"type": "write_complete", "success": True}


def test_real_app_has_no_dev_routes():
    assert not [r.path for r in main.app.routes if r.path.startswith("/dev")]


CARD = {"type": "sonos", "data": "url:a", "name": "A"}
ELSEWHERE = {"origin": "http://evil.example"}


def set_music(client, enabled, **options):
    return client.put("/api/features/music", json={"enabled": enabled}, **options)


def test_a_card_can_be_tapped_remotely(client):
    client.post("/api/cards/1", json=CARD)
    assert client.post("/api/cards/1/tap").json() == {
        "ok": True,
        "message": "Tapped A",
    }
    assert client.post("/api/cards/2/tap").json()["ok"] is False


def test_features_can_be_listed_and_switched(client):
    assert client.get("/api/features").json()["features"][0]["enabled"] is True
    reply = set_music(client, False).json()
    assert reply["features"][0]["enabled"] is False
    assert reply["warnings"] == []
    client.post("/api/cards/1", json=CARD)
    assert client.post("/api/cards/1/tap").json()["message"] == "Music is off"


def test_unknown_features_are_not_found(client):
    reply = client.put("/api/features/nope", json={"enabled": True})
    assert reply.status_code == 404


def test_music_stays_off_after_a_restart(start):
    with start() as client:
        set_music(client, False)
    with start() as client:
        assert client.get("/api/features").json()["features"][0]["enabled"] is False


def test_speakers_can_be_listed_and_switched(client):
    assert client.get("/api/speakers").json() == {"speakers": ["Fake", "Office"]}
    reply = client.put("/api/speaker", json={"name": "Office"})
    assert reply.json() == {"name": "Office", "warnings": []}
    assert client.get("/health").json()["sonos"]["speaker"] == "Office"


def test_unknown_speakers_are_not_found(client):
    reply = client.put("/api/speaker", json={"name": "Den"})
    assert reply.status_code == 404
    assert "Den" in reply.json()["detail"]


@pytest.mark.parametrize("method, path", [("GET", "speakers"), ("PUT", "speaker")])
def test_a_failed_speaker_search_is_reported(client, monkeypatch, method, path):
    async def fail(self):
        raise OSError("network is down")

    monkeypatch.setattr(FakeSpeaker, "selectable_speakers", fail)
    reply = client.request(method, f"/api/{path}", json={"name": "Office"})
    assert reply.status_code == 502
    assert "network is down" in reply.json()["detail"]


@pytest.mark.parametrize("saved", [None, "", 5])
def test_starts_on_the_configured_speaker_until_one_is_chosen(tmp_path, saved):
    settings = SettingsService(str(tmp_path / "settings.json"))
    if saved is not None:
        settings.save("speaker", saved)
    speaker = main.create_sonos_service(None, settings)
    assert speaker.speaker_name == main.SONOS_SPEAKER_NAME


def test_the_chosen_speaker_is_kept_after_a_restart(tmp_path, monkeypatch):
    path = str(tmp_path / "settings.json")
    speaker = main.create_sonos_service(None, SettingsService(path))
    speaker._speaker = SimpleNamespace(ip_address="10.0.0.1")
    monkeypatch.setattr(speaker, "_switch_to", lambda name: None)
    monkeypatch.setattr(speaker, "_read_state", lambda: None)
    asyncio.run(speaker.select("Den"))
    restarted = main.create_sonos_service(None, SettingsService(path))
    assert restarted.speaker_name == "Den"


def test_pages_get_the_features_on_connecting(client):
    with client.websocket_connect("/ws") as websocket:
        message = websocket.receive_json()
    assert message["type"] == "features"
    assert message["features"][0]["id"] == "music"


def set_night(client, items, **options):
    return client.put("/api/routines/night", json={"items": items}, **options)


def test_pages_get_the_routines_on_connecting(client):
    set_night(client, ["bath"])
    with client.websocket_connect("/ws") as websocket:
        websocket.receive_json()
        assert websocket.receive_json() == {
            "type": "routines",
            "routines": {"morning": [], "night": ["bath"]},
        }


def test_routines_stay_off_until_switched_on(client):
    features = client.get("/api/features").json()["features"]
    assert [f["enabled"] for f in features if f["id"] == "routines"] == [False]


def test_a_routine_can_be_changed(client):
    assert set_night(client, ["bath", "pray"]).json() == {
        "routines": {"morning": [], "night": ["bath", "pray"]},
        "warnings": [],
    }


def test_unusable_routine_changes_are_refused(client):
    reply = client.put("/api/routines/afternoon", json={"items": []})
    assert reply.status_code == 404
    assert set_night(client, ["bath", "bath"]).status_code == 422
    assert set_night(client, "bath").status_code == 422
    assert set_night(client, ["bath"], headers=ELSEWHERE).status_code == 403


def test_other_websites_cannot_control_the_hub(client):
    client.post("/api/cards/1", json=CARD)
    assert client.post("/api/cards/1/tap", headers=ELSEWHERE).status_code == 403
    assert set_music(client, False, headers=ELSEWHERE).status_code == 403
    with pytest.raises(WebSocketDisconnect) as refusal:
        with client.websocket_connect("/ws", headers=ELSEWHERE):
            pass
    assert refusal.value.code == 1008


def test_the_hubs_own_pages_can_control_it(client):
    headers = {"origin": "http://riverhub.local:8765", "host": "riverhub.local:8765"}
    assert set_music(client, False, headers=headers).status_code == 200
    with client.websocket_connect("/ws", headers=headers) as websocket:
        assert websocket.receive_json()["type"] == "features"


def test_serves_a_separate_page_for_the_phone(tmp_path):
    (tmp_path / "assets").mkdir()
    (tmp_path / "index.html").write_text("hub")
    (tmp_path / "remote.html").write_text("phone")
    app = FastAPI()
    main.serve_frontend(app, tmp_path)
    client = TestClient(app)
    for path, content in [
        ("/remote", "phone"),
        ("/remote.html", "phone"),
        ("/", "hub"),
        ("/other", "hub"),
    ]:
        reply = client.get(path)
        assert reply.text == content
        # An old cached page would ask for files that the new build no longer has
        assert reply.headers["cache-control"] == "no-cache"
