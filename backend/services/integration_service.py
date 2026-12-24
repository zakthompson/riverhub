import asyncio
import logging
import time
from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Tuple, Union

from fastapi import WebSocket

from .card_mapping_service import CardMapping, CardMappingService
from .feature_service import MUSIC, FeatureService
from .rfid_service import RFIDService
from .routine_service import RoutineService
from .settings_service import SettingsNotSavedError
from .sonos_service import (
    ACTIVE_STATES,
    SonosService,
    SonosState,
    SpeakerUnreachableError,
)
from .websocket_service import WebSocketManager

logger = logging.getLogger(__name__)

URL_PREFIX = "url:"
TITLE_PREFIX = "title:"

SAVE_FAILED = "Couldn't save this, so it will be undone when the hub restarts."


@dataclass(frozen=True)
class TapResult:
    """What came of a tap, worded for whoever tapped from the phone page"""

    ok: bool
    message: str


def is_uri(value: str) -> bool:
    """Check if string looks like a URI (has a scheme)"""
    return value.startswith(("x-", "spotify:")) or "://" in value


class IntegrationService:
    """
    Orchestration layer connecting all services.
    Routes events between RFID, Sonos, Card Mappings, and WebSocket, and keeps
    features that are switched off from doing anything.
    """

    def __init__(
        self,
        rfid: RFIDService,
        sonos: SonosService,
        card_mappings: CardMappingService,
        features: FeatureService,
        routines: RoutineService,
        ws_manager: WebSocketManager,
    ):
        self.rfid = rfid
        self.sonos = sonos
        self.card_mappings = card_mappings
        self.features = features
        self.routines = routines
        self.ws_manager = ws_manager
        # The card that started the current music, if a card did, and what it played
        self._played_card: Optional[Tuple[str, Union[str, dict]]] = None
        # Real and remote taps, stopping for good and switching speaker take turns
        self._tap_lock = asyncio.Lock()
        # Music was turned off, but the speaker hasn't obeyed yet
        self._stop_pending = False
        self._last_speaker_message: Optional[Dict[str, Any]] = None

    async def setup(self) -> None:
        """Setup event handlers and start services"""
        await self.rfid.start_polling(self.handle_card_read)
        await self.sonos.start_polling(self.handle_sonos_state)
        logger.info("Integration service event handlers setup complete")

    async def handle_card_read(self, card_id: str, data: str = "") -> TapResult:
        """Handle a real or remote tap by executing the card's configured action."""
        async with self._tap_lock:
            return await self._handle_tap(card_id)

    async def _handle_tap(self, card_id: str) -> TapResult:
        event = {"type": "card_read", "cardId": card_id, "timestamp": time.time()}

        mapping = self.card_mappings.get_mapping(card_id)
        if not mapping:
            logger.warning(f"No mapping found for card {card_id}")
            await self.ws_manager.broadcast(
                {**event, "data": None, "error": "Card not registered"}
            )
            return TapResult(False, "Card not registered")

        event |= {
            "data": mapping.data,
            "actionType": mapping.type,
            "name": mapping.name,
        }
        label = mapping.name or f"Card {card_id}"

        disabled = self.features.disabled_feature_for(mapping.type)
        if disabled:
            reason = f"{disabled.name} is off"
            logger.info(f"Ignoring card {card_id}: {reason}")
            await self.ws_manager.broadcast(
                {**event, "ignored": True, "reason": reason}
            )
            return TapResult(False, reason)

        if await self._is_still_playing(card_id, mapping):
            logger.info(f"Card {card_id} is already playing, ignoring tap")
            await self.ws_manager.broadcast(
                {**event, "ignored": True, "reason": "Already playing"}
            )
            return TapResult(True, f"{label} is already playing")

        logger.info(f"Card {card_id} mapped to {mapping.type} action")
        await self.ws_manager.broadcast(event)

        # A failed action can leave the queue half replaced, so forget the old card
        self._played_card = None
        try:
            await self.execute_card_action(mapping)
            self._played_card = (card_id, mapping.data)
            return TapResult(True, f"Tapped {label}")
        except Exception as error:
            logger.error(f"Card {card_id} failed: {error}")
            await self.ws_manager.broadcast(
                {"type": "error", "source": mapping.type, "message": str(error)}
            )
            return TapResult(False, str(error))

    async def _is_still_playing(self, card_id: str, mapping: CardMapping) -> bool:
        """
        Check with the speaker rather than trusting memory: music may have been
        stopped, finished, or lost to an outage since the card was tapped.
        """
        if (card_id, mapping.data) != self._played_card:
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

    async def set_feature(self, feature_id: str, enabled: bool) -> List[str]:
        """Switch a feature on or off. Returns anything that didn't go to plan."""
        warnings = []
        try:
            self.features.set_enabled(feature_id, enabled)
        except SettingsNotSavedError:
            warnings.append(SAVE_FAILED)

        if feature_id == MUSIC:
            self._stop_pending = False
            # The clock shouldn't have to wait for a slow speaker, or vice versa
            await asyncio.gather(self._broadcast_features(), self._stop_music_if_off())
        else:
            await self._broadcast_features()
        return warnings

    async def set_routine(self, routine_id: str, items: List[str]) -> List[str]:
        """Replace a routine's items. Returns anything that didn't go to plan."""
        warnings = []
        try:
            self.routines.set_items(routine_id, items)
        except SettingsNotSavedError:
            warnings.append(SAVE_FAILED)
        await self.ws_manager.broadcast(self._routines_message())
        return warnings

    async def _stop_music_if_off(self) -> None:
        """Stop the speaker if Music is off, or leave that pending if it can't be"""
        was_pending = self._stop_pending
        async with self._tap_lock:
            if self.features.is_enabled(MUSIC):
                return
            self._played_card = None
            try:
                await self.sonos.stop()
                self._stop_pending = False
            except Exception as error:
                if not self._stop_pending:
                    logger.warning(f"Will stop the speaker when it's back: {error!r}")
                self._stop_pending = True

        if self._stop_pending != was_pending:
            await self._broadcast_features()

    async def select_speaker(self, name: str) -> List[str]:
        """Switch to another speaker. Returns anything that didn't go to plan."""
        async with self._tap_lock:
            previous = self.sonos.speaker_name
            if name == previous:
                return []
            if name not in await self.sonos.selectable_speakers():
                raise SpeakerUnreachableError(f"{name} can't be found right now")

            warnings = []
            try:
                # Its music would play on, with nothing left on the hub to stop it
                if await self.sonos.get_playback_state() in ACTIVE_STATES:
                    await self.sonos.stop()
            except Exception as error:
                logger.warning(f"Could not stop {previous}: {error!r}")
                warnings.append(
                    f"{previous} couldn't be stopped, so it may still be playing."
                )

            # Before switching: a stop still pending would wait for this lock
            self.forget_playback()
            try:
                await self.sonos.select(name)
            except SettingsNotSavedError:
                warnings.append(SAVE_FAILED)

        await self._broadcast_features()
        return warnings

    def forget_playback(self) -> None:
        """Start afresh, for when a different speaker takes over"""
        self._played_card = None
        self._stop_pending = False

    def _features_message(self) -> Dict[str, Any]:
        return {
            "type": "features",
            "features": self.features.describe(),
            "stopPending": self._stop_pending,
        }

    def _routines_message(self) -> Dict[str, Any]:
        return {"type": "routines", "routines": self.routines.describe()}

    async def _broadcast_features(self) -> None:
        await self.ws_manager.broadcast(self._features_message())

    async def send_current_state(self, websocket: WebSocket) -> None:
        """Bring a newly connected page up to date without waiting for a change"""
        await self.ws_manager.send_personal(self._features_message(), websocket)
        await self.ws_manager.send_personal(self._routines_message(), websocket)
        if self._last_speaker_message:
            await self.ws_manager.send_personal(self._last_speaker_message, websocket)

    async def handle_sonos_state(self, state: SonosState) -> None:
        """Broadcast speaker state to all WebSocket clients."""
        track = state.current_track
        self._last_speaker_message = {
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
        await self.ws_manager.broadcast(self._last_speaker_message)

        if self._stop_pending and state.is_reachable:
            await self._stop_music_if_off()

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

            if str(msg_type).startswith("sonos_") and not self.features.is_enabled(
                MUSIC
            ):
                raise RuntimeError("Music is off")

            if msg_type in controls:
                await controls[msg_type]()
            elif msg_type == "sonos_volume":
                await self.sonos.set_volume(message["volume"])
            elif msg_type == "sonos_play_url":
                self._played_card = None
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
