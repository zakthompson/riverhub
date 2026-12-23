import asyncio

from services import websocket_service
from services.websocket_service import WebSocketManager


class FakeSocket:
    def __init__(self, stalled=False):
        self.stalled = stalled
        self.received = []
        self.closed = False

    async def send_json(self, message):
        if self.stalled:
            await asyncio.sleep(60)
        self.received.append(message)

    async def close(self):
        self.closed = True


def test_stalled_client_is_closed_without_blocking_others(monkeypatch):
    monkeypatch.setattr(websocket_service, "SEND_TIMEOUT_SECONDS", 0.01)
    manager = WebSocketManager()
    stalled, healthy = FakeSocket(stalled=True), FakeSocket()
    manager.active_connections = [stalled, healthy]

    asyncio.run(manager.broadcast({"n": 1}))

    assert healthy.received == [{"n": 1}]
    assert stalled.closed
    assert manager.active_connections == [healthy]
