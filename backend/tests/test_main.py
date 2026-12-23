import pytest
from fastapi.testclient import TestClient

import main
from services.rfid_service import RFIDService


class FakeSpeaker:
    speaker_name = "Fake"

    def is_reachable(self):
        return True

    async def start_polling(self, callback):
        pass

    def stop_polling(self):
        pass

    async def _command(self, *args):
        pass

    play = pause = next = previous = stop = _command


@pytest.fixture
def client(tmp_path):
    app = main.create_app(
        create_rfid=lambda: RFIDService(mode="mock", poll_interval=60),
        create_sonos=lambda card_mappings: FakeSpeaker(),
        card_mappings_file=str(tmp_path / "cards.json"),
        settings_file=str(tmp_path / "settings.json"),
    )
    with TestClient(app) as client:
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
        websocket.send_json({"type": "write_request", "data": "x"})
        assert websocket.receive_json() == {"type": "write_complete", "success": True}


def test_real_app_has_no_dev_routes():
    assert not [r.path for r in main.app.routes if r.path.startswith("/dev")]
