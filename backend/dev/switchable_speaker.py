import asyncio
import threading
from typing import Any, Awaitable, Callable, FrozenSet, List, Optional, Union

from dev.simulated_speaker import SimulatedSpeaker
from services import sonos_service
from services.sonos_service import SonosService, SonosState

COMMANDS = frozenset(
    {
        "play_url",
        "play_favorite_by_title",
        "get_favorites",
        "get_playback_state",
        "play",
        "pause",
        "next",
        "previous",
        "stop",
        "set_volume",
    }
)


# Every SonosService has its own worker thread, but SoCo's caches are shared and
# unlocked. Here speakers come and go and searches run alongside them, so SoCo
# calls take turns. The group check below relies on those caches.
_soco_lock = threading.Lock()


class ConfirmationRequiredError(Exception):
    """A protected speaker was selected without confirmation."""


class ProtectedSpeakerError(Exception):
    """A command would also have affected a protected speaker."""


def discover_speaker_names() -> List[str]:
    with _soco_lock:
        return sonos_service.discover_speaker_names()


class GuardedSonosService(SonosService):
    """Refuses to touch a group that contains a protected speaker."""

    def __init__(self, speaker_name: str, protected: FrozenSet[str], **options: Any):
        super().__init__(speaker_name, **options)
        self._off_limits = protected - {speaker_name}

    async def _run(self, func: Callable[..., Any], *args: Any) -> Any:
        def take_turn() -> Any:
            with _soco_lock:
                return func(*args)

        return await super()._run(take_turn)

    async def _command(self, func: Callable[..., Any], *args: Any) -> Any:
        return await super()._command(self._run_guarded, func, *args)

    def _run_guarded(self, func: Callable[..., Any], *args: Any) -> Any:
        # Grouped speakers play together, and a group can change at any time from
        # the Sonos app, so ask the speaker right before every command
        self._speaker.zone_group_state.clear_cache()
        members = {member.player_name for member in self._speaker.group.members}
        affected = sorted(members & self._off_limits)
        if affected:
            raise ProtectedSpeakerError(
                f"{self.speaker_name} is grouped with {', '.join(affected)}. "
                "Ungroup them in the Sonos app first."
            )
        return func(*args)


class SwitchableSpeaker:
    """
    Takes SonosService's place in the app while the speaker behind it changes.
    Switching sends no command to the old speaker, so its music keeps playing.
    """

    def __init__(
        self,
        create_simulated: Callable[[], SimulatedSpeaker],
        create_real: Callable[[str], SonosService],
        protected: FrozenSet[str],
        selected: Optional[str] = None,
        on_select: Callable[[Optional[str]], None] = lambda name: None,
    ):
        self._create_simulated = create_simulated
        self._create_real = create_real
        self._protected = protected
        self._on_select = on_select
        self._callback: Optional[Callable[[SonosState], Awaitable[None]]] = None
        # Stopping a speaker cancels its queued commands. A tap cancelled that way
        # would end the card reader's poll loop, so switching waits for commands.
        self._lock = asyncio.Lock()
        self.selected = selected
        self._current = self._create(selected)

    @property
    def speaker_name(self) -> str:
        return self._current.speaker_name

    def is_reachable(self) -> bool:
        return self._current.is_reachable()

    def needs_confirmation(self, name: str) -> bool:
        return name in self._protected

    async def list_speakers(self) -> List[str]:
        return await asyncio.to_thread(discover_speaker_names)

    async def selectable_speakers(self) -> List[str]:
        """What the phone page can choose from. It can't ask for confirmation."""
        names = await self.list_speakers()
        return [
            SimulatedSpeaker.speaker_name,
            *(name for name in names if not self.needs_confirmation(name)),
        ]

    async def select(self, name: Optional[str], confirmed: bool = False) -> None:
        """Switch to a real speaker by name, or to the simulated one with None"""
        if name == SimulatedSpeaker.speaker_name:
            name = None
        if name and self.needs_confirmation(name) and not confirmed:
            raise ConfirmationRequiredError(f"{name} is protected")

        async with self._lock:
            self._current.stop_polling()
            self.selected = name
            self._current = self._create(name)
            self._on_select(name)
            if not self._callback:
                return
            if not self.is_reachable():
                await self._callback(
                    SonosState(speaker_name=self.speaker_name, is_reachable=False)
                )
            await self._current.start_polling(self._callback)

    async def start_polling(
        self, callback: Callable[[SonosState], Awaitable[None]]
    ) -> None:
        self._callback = callback
        await self._current.start_polling(callback)

    def stop_polling(self) -> None:
        self._current.stop_polling()

    def __getattr__(self, name: str) -> Callable[..., Awaitable[Any]]:
        if name not in COMMANDS:
            raise AttributeError(name)

        async def command(*args: Any) -> Any:
            async with self._lock:
                return await getattr(self._current, name)(*args)

        return command

    def _create(self, name: Optional[str]) -> Union[SimulatedSpeaker, SonosService]:
        return self._create_real(name) if name else self._create_simulated()
