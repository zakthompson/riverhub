import asyncio
import logging
from dataclasses import dataclass, replace
from typing import Any, Awaitable, Callable, Dict, List, Optional

from services.card_mapping_service import CardMappingService
from services.integration_service import TITLE_PREFIX, URL_PREFIX
from services.sonos_service import (
    STATE_PLAYING,
    STATE_STOPPED,
    SonosState,
    TrackInfo,
    extract_title_from_url,
)

logger = logging.getLogger(__name__)

STATE_PAUSED = "PAUSED_PLAYBACK"
TRACK_COUNT = 5
ARTIST = "Simulated artist"


@dataclass(frozen=True)
class SimulatedPlayback:
    """What the pretend speaker is doing. No name means nothing is loaded."""

    name: Optional[str] = None
    track_number: int = 1
    playback_state: str = STATE_STOPPED
    volume: int = 20


class SimulatedSpeaker:
    """
    Stands in for SonosService when no speaker is selected. State is reported on a
    poll loop, not after each command, so the screen lags as it does on the hub.
    """

    speaker_name = "Simulated speaker"

    def __init__(
        self,
        card_mappings: CardMappingService,
        poll_interval: float = 1.5,
        playback: SimulatedPlayback = SimulatedPlayback(),
        on_change: Callable[[SimulatedPlayback], None] = lambda playback: None,
    ):
        self._card_mappings = card_mappings
        self._poll_interval = poll_interval
        self._playback = playback
        self._on_change = on_change
        self._polling_task: Optional[asyncio.Task] = None

    def is_reachable(self) -> bool:
        return True

    def state(self) -> SonosState:
        playback = self._playback
        return SonosState(
            speaker_name=self.speaker_name,
            is_reachable=True,
            playback_state=playback.playback_state,
            current_track=playback.name
            and TrackInfo(
                title=f"{playback.name} – Track {playback.track_number}",
                artist=ARTIST,
                album=playback.name,
            ),
            volume=playback.volume,
        )

    async def play_url(self, url: str) -> None:
        self._load(self._card_name(url) or extract_title_from_url(url))

    async def play_favorite_by_title(self, title: str) -> None:
        self._load(self._card_name(title) or title)

    async def get_favorites(self) -> List[Dict[str, str]]:
        return []

    async def get_playback_state(self) -> str:
        return self._playback.playback_state

    async def play(self) -> None:
        if self._playback.name:
            self._update(playback_state=STATE_PLAYING)

    async def pause(self) -> None:
        if self._playback.name:
            self._update(playback_state=STATE_PAUSED)

    async def next(self) -> None:
        self._update(track_number=min(self._playback.track_number + 1, TRACK_COUNT))

    async def previous(self) -> None:
        self._update(track_number=max(self._playback.track_number - 1, 1))

    async def stop(self) -> None:
        self._update(name=None, track_number=1, playback_state=STATE_STOPPED)

    async def set_volume(self, volume: int) -> None:
        self._update(volume=volume)

    async def start_polling(
        self, callback: Callable[[SonosState], Awaitable[None]]
    ) -> None:
        if not self._polling_task:
            self._polling_task = asyncio.create_task(self._poll_loop(callback))

    def stop_polling(self) -> None:
        if self._polling_task:
            self._polling_task.cancel()
            self._polling_task = None

    async def _poll_loop(
        self, callback: Callable[[SonosState], Awaitable[None]]
    ) -> None:
        while True:
            try:
                await callback(self.state())
            except Exception:
                logger.exception("Error reporting simulated speaker state")
            await asyncio.sleep(self._poll_interval)

    def _load(self, name: str) -> None:
        self._update(name=name, track_number=1, playback_state=STATE_PLAYING)

    def _update(self, **changes: Any) -> None:
        self._playback = replace(self._playback, **changes)
        self._on_change(self._playback)

    def _card_name(self, source: str) -> Optional[str]:
        """The name of the card that plays this, since commands don't carry it"""
        return next(
            (
                mapping.name
                for mapping in self._card_mappings.mappings.values()
                if isinstance(mapping.data, str)
                and _without_prefix(mapping.data) == source
            ),
            None,
        )


def _without_prefix(data: str) -> str:
    return data.removeprefix(URL_PREFIX).removeprefix(TITLE_PREFIX)
