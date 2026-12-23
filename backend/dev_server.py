"""
Development backend: the real app with simulated card taps and a speaker that can
be changed while running. Started by dev.sh on dev machines, never on the hub.
"""

import os
from dataclasses import replace
from pathlib import Path
from typing import Any, FrozenSet

from fastapi import FastAPI

# In production main serves the built frontend, whose catch-all would hide /dev
os.environ["NODE_ENV"] = "development"

from dev.routes import create_dev_router  # noqa: E402
from dev.session import load_session, save_session  # noqa: E402
from dev.simulated_speaker import SimulatedSpeaker  # noqa: E402
from dev.switchable_speaker import (  # noqa: E402
    GuardedSonosService,
    SwitchableSpeaker,
)
from main import (  # noqa: E402
    CARD_MAPPINGS_FILE,
    RFID_POLL_INTERVAL,
    RFID_REMOVAL_SECONDS,
    SETTINGS_FILE,
    SONOS_OPTIONS,
    create_app,
)
from services.card_mapping_service import CardMappingService  # noqa: E402
from services.rfid_service import RFIDService  # noqa: E402
from services.settings_service import SettingsService  # noqa: E402


def parse_names(value: str) -> FrozenSet[str]:
    return frozenset(name.strip() for name in value.split(",") if name.strip())


HUB_URL = os.getenv("HUB_URL", "http://riverhub.local:8765").rstrip("/")
PROTECTED_SPEAKERS = parse_names(os.getenv("PROTECTED_SPEAKERS", "Nursery Speaker"))
SESSION_FILE = (
    Path(os.environ["DEV_SESSION_FILE"]) if os.getenv("DEV_SESSION_FILE") else None
)


def create_mock_rfid() -> RFIDService:
    return RFIDService(
        mode="mock",
        poll_interval=RFID_POLL_INTERVAL,
        removal_seconds=RFID_REMOVAL_SECONDS,
    )


def create_real_speaker(name: str) -> GuardedSonosService:
    return GuardedSonosService(name, PROTECTED_SPEAKERS, **SONOS_OPTIONS)


def create_speaker(
    card_mappings: CardMappingService, settings: SettingsService
) -> SwitchableSpeaker:
    """Starts simulated every run, so the choice goes in the session, not settings"""
    session = load_session(SESSION_FILE)

    def remember(**changes: Any) -> None:
        nonlocal session
        session = replace(session, **changes)
        save_session(SESSION_FILE, session)

    return SwitchableSpeaker(
        create_simulated=lambda: SimulatedSpeaker(
            card_mappings,
            poll_interval=SONOS_OPTIONS["poll_interval"],
            playback=session.playback,
            on_change=lambda playback: remember(playback=playback),
        ),
        create_real=create_real_speaker,
        protected=PROTECTED_SPEAKERS,
        selected=session.speaker,
        on_select=lambda name: remember(speaker=name),
    )


def create_dev_app() -> FastAPI:
    app = create_app(
        create_mock_rfid, create_speaker, CARD_MAPPINGS_FILE, SETTINGS_FILE
    )
    app.include_router(create_dev_router(HUB_URL))
    return app


app = create_dev_app()
