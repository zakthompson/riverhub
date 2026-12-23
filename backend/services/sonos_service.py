import asyncio
import logging
import re
import socket
import time
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import PurePosixPath
from typing import Any, Awaitable, Callable, Dict, Iterator, List, Optional

import soco
from soco.plugins.sharelink import ShareLinkPlugin

logger = logging.getLogger(__name__)

SONOS_PORT = 1400
DISCOVERY_TIMEOUT_SECONDS = 5
REDIRECT_TIMEOUT_SECONDS = 10
WAKE_ON_LAN_ADDRESS = ("255.255.255.255", 9)

STATE_PLAYING = "PLAYING"
STATE_TRANSITIONING = "TRANSITIONING"
STATE_STOPPED = "STOPPED"
ACTIVE_STATES = (STATE_PLAYING, STATE_TRANSITIONING)

QUEUEABLE_SCHEMES = (
    "x-rincon-cpcontainer:",
    "x-sonosapi-stream:",
    "x-sonosapi-radio:",
    "x-rincon-playlist:",
)


class SpeakerUnreachableError(Exception):
    """The configured speaker can't currently be found on the network."""


@dataclass(frozen=True)
class TrackInfo:
    """Information about currently playing track"""

    title: str
    artist: str
    album: str
    album_art_uri: Optional[str] = None
    duration: Optional[str] = None
    position: Optional[str] = None


@dataclass(frozen=True)
class SonosState:
    """Snapshot of the speaker. An unreachable speaker never carries a track."""

    speaker_name: str
    is_reachable: bool
    playback_state: str = STATE_STOPPED
    current_track: Optional[TrackInfo] = None
    volume: int = 0

    @property
    def is_playing(self) -> bool:
        return self.playback_state == STATE_PLAYING


def discover_speaker_names() -> List[str]:
    devices = soco.discover(timeout=DISCOVERY_TIMEOUT_SECONDS) or ()
    return sorted({device.player_name for device in devices})


def resolve_redirects(url: str) -> str:
    """Follow HTTP redirects and return the final URL."""
    request = urllib.request.Request(url, method="HEAD")
    request.add_header("User-Agent", "RiverHub/1.0")
    try:
        with urllib.request.urlopen(
            request, timeout=REDIRECT_TIMEOUT_SECONDS
        ) as response:
            return response.url
    except Exception as error:
        logger.warning(f"Failed to resolve redirects for {url}: {error}")
        return url


def extract_title_from_url(url: str) -> str:
    """Extract a title from URL filename, removing extension and decoding."""
    path = urllib.parse.unquote(urllib.parse.urlparse(url).path)
    return PurePosixPath(path).stem or "Audio"


def needs_queueing(url: str) -> bool:
    """Containers (playlists, albums) must be queued rather than played directly"""
    return (
        url.startswith(QUEUEABLE_SCHEMES)
        or "album" in url.lower()
        or "playlist" in url.lower()
    )


def parse_track(track_info: Dict[str, Any]) -> Optional[TrackInfo]:
    """Convert SoCo track info, returning None when nothing is loaded"""
    uri = track_info.get("uri")
    title = track_info.get("title") or (extract_title_from_url(uri) if uri else None)
    if not title:
        return None

    return TrackInfo(
        title=title,
        artist=track_info.get("artist") or "Unknown Artist",
        album=track_info.get("album") or "Unknown Album",
        album_art_uri=track_info.get("album_art"),
        duration=track_info.get("duration"),
        position=track_info.get("position"),
    )


def build_magic_packet(mac_address: str) -> bytes:
    """Build a Wake-on-LAN packet: 6 x 0xFF followed by the MAC 16 times"""
    mac = bytes.fromhex(re.sub(r"[^0-9A-Fa-f]", "", mac_address))
    if len(mac) != 6:
        raise ValueError(f"Invalid MAC address: {mac_address}")
    return b"\xff" * 6 + mac * 16


def send_wake_on_lan(mac_address: str) -> None:
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        sock.sendto(build_magic_packet(mac_address), WAKE_ON_LAN_ADDRESS)


class SonosService:
    """
    Controls one Sonos speaker and tracks whether it is reachable.

    The poll loop is the single authority on reachability. While the speaker is
    unreachable, commands fail immediately instead of piling up behind network
    timeouts, and the loop keeps trying to find it again.

    SoCo is blocking and shares unlocked caches between instances, so every call
    to it runs on one dedicated worker thread.
    """

    def __init__(
        self,
        speaker_name: str,
        *,
        poll_interval: float = 1.5,
        reconnect_interval: float = 5.0,
        request_timeout: float = 5.0,
        failure_threshold: int = 2,
        wake_on_lan: bool = True,
        on_select: Callable[[str], None] = lambda name: None,
    ):
        self.speaker_name = speaker_name
        self._poll_interval = poll_interval
        self._reconnect_interval = reconnect_interval
        self._request_timeout = request_timeout
        self._failure_threshold = failure_threshold
        self._wake_on_lan = wake_on_lan
        self._on_select = on_select

        self._speaker: Optional[soco.SoCo] = None
        self._mac_address: Optional[str] = None
        self._reachable = False
        self._failures = 0
        self._unreachable_since = time.monotonic()
        self._last_connect_error: Optional[str] = None

        self._callback: Optional[Callable[[SonosState], Awaitable[None]]] = None
        self._polling_task: Optional[asyncio.Task] = None
        self._executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="sonos")

        # SoCo's default of 20s would freeze the hub for a minute per failed poll
        soco.config.REQUEST_TIMEOUT = request_timeout

    # Public API

    def is_reachable(self) -> bool:
        return self._reachable

    async def play_url(self, url: str) -> None:
        """Replace whatever is playing with a URL/URI"""
        logger.info(f"Playing URL: {url}")
        await self._command(self._play_url, url)

    async def play_favorite_by_title(self, title: str) -> None:
        """Replace whatever is playing with a Sonos Favorite (case-insensitive)"""
        logger.info(f"Playing favorite: {title}")
        await self._command(self._play_favorite, title)

    async def get_favorites(self) -> List[Dict[str, str]]:
        return await self._command(self._get_favorites)

    async def get_playback_state(self) -> str:
        """Ask the speaker for its transport state, bypassing the last poll"""
        return await self._command(self._get_transport_state)

    async def play(self) -> None:
        await self._command(lambda: self._speaker.play())

    async def pause(self) -> None:
        await self._command(lambda: self._speaker.pause())

    async def next(self) -> None:
        await self._command(lambda: self._speaker.next())

    async def previous(self) -> None:
        await self._command(lambda: self._speaker.previous())

    async def stop(self) -> None:
        """Stop playback and clear queue"""
        await self._command(self._stop)

    async def set_volume(self, volume: int) -> None:
        """Set volume (0-100)"""
        await self._command(lambda: setattr(self._speaker, "volume", volume))

    async def selectable_speakers(self) -> List[str]:
        return await self._run(discover_speaker_names)

    async def select(self, name: str) -> None:
        """
        Switch to another speaker, or stay on this one if that can't be found.
        This one gets no command, so whatever it is playing carries on.
        """
        await self._run(self._switch_to, name)
        self._record_success()
        logger.info(f"Switched to {name}")

        # The next poll can be seconds away
        state = await self.poll_once()
        if state and self._callback:
            await self._callback(state)
        self._on_select(name)

    async def start_polling(
        self, callback: Callable[[SonosState], Awaitable[None]]
    ) -> None:
        """Start tracking the speaker, calling back with each new state"""
        if self._polling_task:
            return

        self._callback = callback
        self._polling_task = asyncio.create_task(self._poll_loop(callback))
        logger.info("Started Sonos state polling")

    def stop_polling(self) -> None:
        if self._polling_task:
            self._polling_task.cancel()
            self._polling_task = None
        self._executor.shutdown(wait=False, cancel_futures=True)
        logger.info("Stopped Sonos state polling")

    # Reachability tracking

    async def _run(self, func: Callable[..., Any], *args: Any) -> Any:
        return await asyncio.get_running_loop().run_in_executor(
            self._executor, func, *args
        )

    async def _command(self, func: Callable[..., Any], *args: Any) -> Any:
        if not self._reachable:
            raise SpeakerUnreachableError(
                f'Speaker "{self.speaker_name}" is unreachable'
            )
        return await self._run(func, *args)

    async def _poll_loop(
        self, callback: Callable[[SonosState], Awaitable[None]]
    ) -> None:
        while True:
            try:
                state = await self.poll_once()
                if state:
                    await callback(state)
            except Exception:
                logger.exception("Unexpected error in Sonos poll loop")

            await asyncio.sleep(
                self._poll_interval if self._reachable else self._reconnect_interval
            )

    async def poll_once(self) -> Optional[SonosState]:
        """
        Read the speaker's state, reconnecting first if it was unreachable.
        Returns None for a blip that is too short to be called an outage.
        """
        try:
            if not self._reachable:
                await self._run(self._connect)
            state = await self._run(self._read_state)
        except Exception as error:
            self._record_failure(error)
            return None if self._reachable else self._unreachable_state()

        self._record_success()
        return state

    def _unreachable_state(self) -> SonosState:
        return SonosState(speaker_name=self.speaker_name, is_reachable=False)

    def _record_failure(self, error: Exception) -> None:
        self._failures += 1
        if self._reachable:
            if self._failures >= self._failure_threshold:
                self._reachable = False
                self._unreachable_since = time.monotonic()
                logger.warning(f"Lost contact with {self.speaker_name}: {error}")
            return

        # Only log what changed: an outage can last a day
        if str(error) != self._last_connect_error:
            self._last_connect_error = str(error)
            logger.warning(f"Still looking for speaker: {error}")

    def _record_success(self) -> None:
        self._failures = 0
        if not self._reachable:
            self._reachable = True
            self._last_connect_error = None
            minutes = (time.monotonic() - self._unreachable_since) / 60
            logger.info(
                f"Connected to {self.speaker_name} at {self._speaker.ip_address} "
                f"after {minutes:.1f} min"
            )

    # Blocking SoCo calls, only ever run on the worker thread

    def _connect(self) -> None:
        """Find the speaker, which may have a new IP address since last time"""
        if self._wake_on_lan and self._mac_address:
            try:
                send_wake_on_lan(self._mac_address)
            except OSError as error:
                logger.debug(f"Could not send Wake-on-LAN packet: {error}")

        self._switch_to(self.speaker_name)

    def _switch_to(self, name: str) -> None:
        seen = set()
        for device in self._candidates():
            info = self._identify(device)
            if not info:
                continue
            if info["zone_name"] == name:
                self.speaker_name = name
                self._speaker = device
                self._mac_address = info["mac_address"]
                return
            seen.add(info["zone_name"])

        raise SpeakerUnreachableError(
            f'"{name}" not found '
            f"(speakers seen: {', '.join(sorted(seen)) or 'none'})"
        )

    def _candidates(self) -> Iterator[soco.SoCo]:
        if self._speaker:
            yield self._speaker
        yield from soco.discover(timeout=DISCOVERY_TIMEOUT_SECONDS) or ()

    def _identify(self, device: soco.SoCo) -> Optional[Dict[str, str]]:
        """
        Ask whatever is at this address who it is. DHCP may have handed the
        address to a different speaker, and SoCo's caches would not notice.
        """
        address = (device.ip_address, SONOS_PORT)
        try:
            socket.create_connection(address, self._request_timeout).close()
            device.zone_group_state.clear_cache()
            return device.get_speaker_info(refresh=True, timeout=self._request_timeout)
        except Exception as error:
            logger.debug(f"No usable speaker at {device.ip_address}: {error}")
            return None

    def _get_transport_state(self) -> str:
        return self._speaker.get_current_transport_info()["current_transport_state"]

    def _read_state(self) -> SonosState:
        return SonosState(
            speaker_name=self.speaker_name,
            is_reachable=True,
            playback_state=self._get_transport_state(),
            current_track=parse_track(self._speaker.get_current_track_info()),
            volume=self._speaker.volume,
        )

    def _stop(self) -> None:
        self._leave_group()
        self._speaker.stop()
        self._speaker.clear_queue()

    def _get_favorites(self) -> List[Dict[str, str]]:
        return [
            {"title": favorite.title, "uri": favorite.resources[0].uri}
            for favorite in self._speaker.music_library.get_sonos_favorites()
            if favorite.resources
        ]

    def _play_favorite(self, title: str) -> None:
        uri = next(
            (
                favorite["uri"]
                for favorite in self._get_favorites()
                if favorite["title"].lower() == title.lower()
            ),
            None,
        )
        if not uri:
            raise ValueError(f'Favorite "{title}" not found')

        self._prepare_queue()
        self._speaker.add_uri_to_queue(uri)
        self._speaker.play_from_queue(0)

    def _play_url(self, url: str) -> None:
        self._prepare_queue()

        if "music.apple.com" in url.lower():
            ShareLinkPlugin(self._speaker).add_share_link_to_queue(url)
            self._speaker.play_from_queue(0)
        elif needs_queueing(url):
            self._speaker.add_uri_to_queue(url)
            self._speaker.play_from_queue(0)
        elif url.startswith(("http://", "https://")):
            # Sonos won't follow redirects (e.g. Dropbox to its CDN) and refuses
            # raw audio files that have no title metadata
            resolved_url = resolve_redirects(url)
            self._speaker.play_uri(
                resolved_url, title=extract_title_from_url(resolved_url)
            )
        else:
            self._speaker.play_uri(url)

    def _prepare_queue(self) -> None:
        self._leave_group()
        self._speaker.clear_queue()

    def _leave_group(self) -> None:
        # A grouped speaker rejects playback commands unless it leads the group
        if not self._speaker.is_coordinator:
            logger.info(f"Removing {self.speaker_name} from its group")
            self._speaker.unjoin()
