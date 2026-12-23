import logging
import time
from typing import Any, Dict, Optional

from fastapi import WebSocket

from .card_mapping_service import CardMapping, CardMappingService
from .rfid_service import RFIDService
from .sonos_service import ACTIVE_STATES, SonosService, SonosState
from .websocket_service import WebSocketManager

logger = logging.getLogger(__name__)

URL_PREFIX = "url:"
TITLE_PREFIX = "title:"


def is_uri(value: str) -> bool:
    """Check if string looks like a URI (has a scheme)"""
    return value.startswith(("x-", "spotify:")) or "://" in value


class IntegrationService:
    """
    Orchestration layer connecting all services.
    Routes events between RFID, Sonos, Card Mappings, and WebSocket.
    """

    def __init__(
        self,
        rfid: RFIDService,
        sonos: SonosService,
        card_mappings: CardMappingService,
        ws_manager: WebSocketManager,
    ):
        self.rfid = rfid
        self.sonos = sonos
        self.card_mappings = card_mappings
        self.ws_manager = ws_manager
        # The card that started the current music, if a card did
        self.current_card_id: Optional[str] = None

    async def setup(self) -> None:
        """Setup event handlers and start services"""
        await self.rfid.start_polling(self.handle_card_read)
        await self.sonos.start_polling(self.handle_sonos_state)
        logger.info("Integration service event handlers setup complete")

    async def handle_card_read(self, card_id: str, data: str) -> None:
        """Handle a card being tapped by executing its configured action."""
        event = {"type": "card_read", "cardId": card_id, "timestamp": time.time()}

        mapping = self.card_mappings.get_mapping(card_id)
        if not mapping:
            logger.warning(f"No mapping found for card {card_id}")
            await self.ws_manager.broadcast(
                {**event, "data": None, "error": "Card not registered"}
            )
            return

        event |= {
            "data": mapping.data,
            "actionType": mapping.type,
            "name": mapping.name,
        }

        if await self._is_still_playing(card_id):
            logger.info(f"Card {card_id} is already playing, ignoring tap")
            await self.ws_manager.broadcast(
                {**event, "ignored": True, "reason": "Already playing"}
            )
            return

        logger.info(f"Card {card_id} mapped to {mapping.type} action")
        await self.ws_manager.broadcast(event)

        # A failed action can leave the queue half replaced, so forget the old card
        self.current_card_id = None
        try:
            await self.execute_card_action(mapping)
            self.current_card_id = card_id
        except Exception as error:
            logger.error(f"Card {card_id} failed: {error}")
            await self.ws_manager.broadcast(
                {"type": "error", "source": mapping.type, "message": str(error)}
            )

    async def _is_still_playing(self, card_id: str) -> bool:
        """
        Check with the speaker rather than trusting memory: music may have been
        stopped, finished, or lost to an outage since the card was tapped.
        """
        if card_id != self.current_card_id:
            return False
        try:
            return await self.sonos.get_playback_state() in ACTIVE_STATES
        except Exception as error:
            logger.warning(f"Could not check playback state: {error}")
            return False

    async def execute_card_action(self, mapping: CardMapping) -> None:
        """Execute the action configured for a card"""
        if mapping.type != "sonos" or not isinstance(mapping.data, str):
            raise ValueError(f"Unsupported card action: {mapping.type}")

        data = mapping.data
        if data.startswith(URL_PREFIX):
            await self.sonos.play_url(data.removeprefix(URL_PREFIX))
        elif data.startswith(TITLE_PREFIX):
            await self.sonos.play_favorite_by_title(data.removeprefix(TITLE_PREFIX))
        elif is_uri(data):
            await self.sonos.play_url(data)
        else:
            await self.sonos.play_favorite_by_title(data)

    async def handle_sonos_state(self, state: SonosState) -> None:
        """Broadcast speaker state to all WebSocket clients."""
        track = state.current_track
        await self.ws_manager.broadcast(
            {
                "type": "sonos_state",
                "isReachable": state.is_reachable,
                "playbackState": state.playback_state,
                "isPlaying": state.is_playing,
                "volume": state.volume,
                "speakerName": state.speaker_name,
                "currentTrack": track
                and {
                    "title": track.title,
                    "artist": track.artist,
                    "album": track.album,
                    "albumArtUri": track.album_art_uri,
                    "duration": track.duration,
                    "position": track.position,
                },
            }
        )

    async def handle_websocket_message(
        self, message: Dict[str, Any], websocket: WebSocket
    ) -> None:
        """Route an incoming frontend message to the appropriate service."""
        controls = {
            "sonos_play": self.sonos.play,
            "sonos_pause": self.sonos.pause,
            "sonos_stop": self.sonos.stop,
            "sonos_next": self.sonos.next,
            "sonos_previous": self.sonos.previous,
        }

        try:
            msg_type = message.get("type")

            if msg_type in controls:
                await controls[msg_type]()
            elif msg_type == "sonos_volume":
                await self.sonos.set_volume(message["volume"])
            elif msg_type == "sonos_play_url":
                self.current_card_id = None
                await self.sonos.play_url(message["url"])
            elif msg_type == "write_request":
                success = await self.rfid.write_card(message["data"])
                await self.ws_manager.send_personal(
                    {"type": "write_complete", "success": success}, websocket
                )
            else:
                logger.warning(f"Unknown message type: {msg_type}")

        except Exception as error:
            logger.error(f"Error handling frontend message: {error}")
            await self.ws_manager.send_personal(
                {"type": "error", "source": "system", "message": str(error)},
                websocket,
            )

    async def shutdown(self) -> None:
        """Cleanup on shutdown"""
        self.rfid.stop_polling()
        self.sonos.stop_polling()
        logger.info("Integration service shutdown complete")
