import json
import logging
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Optional

from dev.simulated_speaker import SimulatedPlayback

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class Session:
    """What outlives a backend reload, but not a dev.sh run"""

    speaker: Optional[str] = None
    playback: SimulatedPlayback = SimulatedPlayback()


def load_session(path: Optional[Path]) -> Session:
    content = path.read_text() if path and path.exists() else ""
    if not content:
        return Session()
    try:
        data = json.loads(content)
        return Session(data["speaker"], SimulatedPlayback(**data["playback"]))
    except (ValueError, KeyError, TypeError) as error:
        logger.warning(f"Ignoring unreadable dev session {path}: {error!r}")
        return Session()


def save_session(path: Optional[Path], session: Session) -> None:
    if path:
        path.write_text(json.dumps(asdict(session)))
