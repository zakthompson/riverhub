import asyncio
import logging
from contextlib import suppress
from typing import List, Dict, Any
from fastapi import WebSocket

logger = logging.getLogger(__name__)

SEND_TIMEOUT_SECONDS = 2.0


class WebSocketManager:
    """
    Manages WebSocket connections and broadcasting.
    Handles multiple client connections and message distribution.
    """

    def __init__(self):
        self.active_connections: List[WebSocket] = []

    async def connect(self, websocket: WebSocket) -> None:
        """Accept and register a new WebSocket connection"""
        await websocket.accept()
        self.active_connections.append(websocket)
        logger.info(f"WebSocket client connected. Total clients: {len(self.active_connections)}")

    def disconnect(self, websocket: WebSocket) -> None:
        """Remove a WebSocket connection"""
        if websocket in self.active_connections:
            self.active_connections.remove(websocket)
            logger.info(
                f"WebSocket client disconnected. Total clients: {len(self.active_connections)}"
            )

    async def broadcast(self, message: Dict[str, Any]) -> None:
        """Broadcast message to all connected clients"""
        # Clients can come and go while we wait on a send, so iterate over a copy
        for connection in list(self.active_connections):
            await self.send_personal(message, connection)

    async def send_personal(self, message: Dict[str, Any], websocket: WebSocket) -> None:
        """Send message to a client, dropping it if it is gone or has stalled"""
        try:
            await asyncio.wait_for(websocket.send_json(message), SEND_TIMEOUT_SECONDS)
        except Exception as error:
            logger.warning(f"Dropping unresponsive client: {error!r}")
            self.disconnect(websocket)
            # Left open, the client would sit there waiting for updates forever
            with suppress(Exception):
                await asyncio.wait_for(websocket.close(), SEND_TIMEOUT_SECONDS)

    def get_client_count(self) -> int:
        """Get number of connected clients"""
        return len(self.active_connections)
