import logging
import os
from contextlib import asynccontextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional
from urllib.parse import urlsplit

from fastapi import (
    APIRouter,
    Depends,
    FastAPI,
    HTTPException,
    WebSocket,
    WebSocketDisconnect,
    WebSocketException,
    status,
)
from fastapi.requests import HTTPConnection
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from pydantic import BaseModel
from dotenv import load_dotenv

from services.rfid_service import RFIDService
from services.sonos_service import SonosService, SpeakerUnreachableError
from services.card_mapping_service import CardMappingService
from services.feature_service import FeatureService
from services.routine_service import RoutineService
from services.settings_service import SettingsService
from services.websocket_service import WebSocketManager
from services.integration_service import IntegrationService

# Load environment variables
load_dotenv()

# Configure logging
logging.basicConfig(
    level=os.getenv("LOG_LEVEL", "info").upper(),
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)

# Configuration
PORT = int(os.getenv("PORT", "8765"))
NODE_ENV = os.getenv("NODE_ENV", "development")
RFID_MODE = os.getenv("RFID_MODE", "mock")
RFID_POLL_INTERVAL = float(os.getenv("RFID_POLL_INTERVAL", "0.5"))
RFID_REMOVAL_SECONDS = float(os.getenv("RFID_REMOVAL_SECONDS", "2.0"))
SONOS_SPEAKER_NAME = os.getenv("SONOS_SPEAKER_NAME", "Bedroom")
SONOS_OPTIONS: Dict[str, Any] = {
    "poll_interval": float(os.getenv("SONOS_POLL_INTERVAL", "1.5")),
    "reconnect_interval": float(os.getenv("SONOS_RECONNECT_INTERVAL", "5.0")),
    "request_timeout": float(os.getenv("SONOS_REQUEST_TIMEOUT", "5.0")),
    "failure_threshold": int(os.getenv("SONOS_FAILURE_THRESHOLD", "2")),
    "wake_on_lan": os.getenv("SONOS_WAKE_ON_LAN", "true").lower() == "true",
}
STATIC_FILES = os.getenv("STATIC_FILES", "../frontend/dist")
CARD_MAPPINGS_FILE = os.getenv("CARD_MAPPINGS_FILE", "card-mappings.json")
SETTINGS_FILE = os.getenv("SETTINGS_FILE", "settings.json")
SPEAKER_SETTING = "speaker"


@dataclass
class Services:
    rfid: RFIDService
    sonos: SonosService
    card_mappings: CardMappingService
    features: FeatureService
    routines: RoutineService
    ws_manager: WebSocketManager
    integration: IntegrationService


def get_services(connection: HTTPConnection) -> Services:
    """The running app's services, for HTTP and WebSocket routes alike"""
    return connection.app.state.services


def require_same_origin(connection: HTTPConnection) -> None:
    """
    Keep other websites, open in any browser at home, from controlling the hub.
    Browsers always say which site is asking. Tools like curl don't, and are fine.
    """
    origin = connection.headers.get("origin")
    if origin is None or urlsplit(origin).netloc == connection.headers.get("host"):
        return
    if connection.scope["type"] == "websocket":
        raise WebSocketException(status.WS_1008_POLICY_VIOLATION)
    raise HTTPException(status.HTTP_403_FORBIDDEN, "Not allowed from another website")


router = APIRouter(dependencies=[Depends(require_same_origin)])


# Pydantic models for API
class CardMappingCreate(BaseModel):
    type: str
    data: str
    name: Optional[str] = None


class FeatureUpdate(BaseModel):
    enabled: bool


class RoutineUpdate(BaseModel):
    items: List[str]


class SpeakerUpdate(BaseModel):
    name: str


# HTTP API Endpoints


@router.get("/health")
async def health_check(services: Services = Depends(get_services)):
    """Health check endpoint"""
    return {
        "status": "ok",
        "environment": NODE_ENV,
        "rfid": {
            "mode": services.rfid.mode,
            "running": services.rfid.is_running(),
        },
        "sonos": {
            "connected": services.sonos.is_reachable(),
            "speaker": services.sonos.speaker_name,
        },
        "websocket": {
            "clients": services.ws_manager.get_client_count(),
        },
    }


@router.get("/api/cards")
async def get_cards(services: Services = Depends(get_services)):
    """Get all card mappings"""
    try:
        mappings = services.card_mappings.get_all_mappings()
        return {
            "cards": {
                card_id: {
                    "type": mapping.type,
                    "data": mapping.data,
                    "name": mapping.name,
                }
                for card_id, mapping in mappings.items()
            }
        }
    except Exception as error:
        logger.error(f"Error fetching card mappings: {error}")
        raise HTTPException(status_code=500, detail=str(error))


@router.post("/api/cards/{card_id}")
async def create_or_update_card(
    card_id: str,
    mapping: CardMappingCreate,
    services: Services = Depends(get_services),
):
    """Create or update a card mapping"""
    try:
        await services.card_mappings.set_mapping(
            card_id, mapping.type, mapping.data, mapping.name
        )
        return {"success": True, "cardId": card_id, "type": mapping.type}
    except Exception as error:
        logger.error(f"Error setting card mapping: {error}")
        raise HTTPException(status_code=500, detail=str(error))


@router.delete("/api/cards/{card_id}")
async def delete_card(card_id: str, services: Services = Depends(get_services)):
    """Delete a card mapping"""
    try:
        deleted = await services.card_mappings.delete_mapping(card_id)
        if not deleted:
            raise HTTPException(status_code=404, detail=f"Card {card_id} not found")
        return {"success": True, "cardId": card_id}
    except HTTPException:
        raise
    except Exception as error:
        logger.error(f"Error deleting card mapping: {error}")
        raise HTTPException(status_code=500, detail=str(error))


@router.post("/api/cards/{card_id}/tap")
async def tap_card(card_id: str, services: Services = Depends(get_services)):
    """Do whatever tapping this card on the hub would do"""
    result = await services.integration.handle_card_read(card_id)
    return {"ok": result.ok, "message": result.message}


@router.get("/api/features")
async def get_features(services: Services = Depends(get_services)):
    """List the features that can be switched on and off"""
    return {"features": services.features.describe()}


@router.put("/api/features/{feature_id}")
async def update_feature(
    feature_id: str,
    update: FeatureUpdate,
    services: Services = Depends(get_services),
):
    """Switch a feature on or off"""
    try:
        warnings = await services.integration.set_feature(feature_id, update.enabled)
    except KeyError:
        raise HTTPException(404, f"Feature {feature_id} not found")
    return {"features": services.features.describe(), "warnings": warnings}


@router.put("/api/routines/{routine_id}")
async def update_routine(
    routine_id: str,
    update: RoutineUpdate,
    services: Services = Depends(get_services),
):
    """Replace a routine's items"""
    try:
        warnings = await services.integration.set_routine(routine_id, update.items)
    except KeyError:
        raise HTTPException(404, f"Routine {routine_id} not found")
    except ValueError as error:
        raise HTTPException(422, str(error))
    return {"routines": services.routines.describe(), "warnings": warnings}


@router.get("/api/speakers")
async def get_speakers(services: Services = Depends(get_services)):
    """Search the network for speakers to choose from"""
    try:
        return {"speakers": await services.sonos.selectable_speakers()}
    except Exception as error:
        logger.error(f"Error looking for speakers: {error}")
        raise HTTPException(502, f"Couldn't look for speakers: {error}")


@router.put("/api/speaker")
async def update_speaker(
    update: SpeakerUpdate, services: Services = Depends(get_services)
):
    """Switch to another speaker, also after a restart"""
    try:
        warnings = await services.integration.select_speaker(update.name)
    except SpeakerUnreachableError as error:
        raise HTTPException(404, str(error))
    except Exception as error:
        logger.error(f"Error switching speaker: {error}")
        raise HTTPException(502, f"Couldn't switch speaker: {error}")
    return {"name": services.sonos.speaker_name, "warnings": warnings}


@router.get("/api/favorites")
async def get_favorites(services: Services = Depends(get_services)):
    """Get Sonos favorites"""
    try:
        favorites = await services.sonos.get_favorites()
        return {"count": len(favorites), "favorites": favorites}
    except Exception as error:
        logger.error(f"Error fetching favorites: {error}")
        raise HTTPException(status_code=500, detail=str(error))


# WebSocket endpoint


@router.websocket("/ws")
async def websocket_endpoint(
    websocket: WebSocket, services: Services = Depends(get_services)
):
    """WebSocket endpoint for real-time communication"""
    await services.ws_manager.connect(websocket)
    try:
        await services.integration.send_current_state(websocket)
        while True:
            # Receive message from client
            data = await websocket.receive_json()
            # Handle message
            await services.integration.handle_websocket_message(data, websocket)
    except WebSocketDisconnect:
        services.ws_manager.disconnect(websocket)
    except Exception as error:
        logger.error(f"WebSocket error: {error}")
        services.ws_manager.disconnect(websocket)


def serve_page(page: Path) -> FileResponse:
    if not page.exists():
        raise HTTPException(status_code=404, detail="Not found")
    # A page kept from before an update would ask for files that no longer exist
    return FileResponse(page, headers={"Cache-Control": "no-cache"})


def serve_frontend(app: FastAPI, static_dir: Path) -> None:
    """Serve the built frontend. Its catch-all route must be registered last."""
    logger.info(f"Serving static files from: {static_dir}")

    app.mount(
        "/assets",
        StaticFiles(directory=str(static_dir / "assets")),
        name="assets",
    )

    @app.get("/remote")
    @app.get("/remote.html")
    async def serve_remote():
        return serve_page(static_dir / "remote.html")

    # SPA fallback - serve index.html for all other routes
    @app.get("/{full_path:path}")
    async def serve_spa(full_path: str):
        return serve_page(static_dir / "index.html")


def create_rfid_service() -> RFIDService:
    return RFIDService(
        mode=RFID_MODE,
        poll_interval=RFID_POLL_INTERVAL,
        removal_seconds=RFID_REMOVAL_SECONDS,
    )


def create_sonos_service(
    card_mappings: CardMappingService, settings: SettingsService
) -> SonosService:
    """
    The speaker chosen on the phone page, or else the configured one. It is found in
    the background once polling starts.
    """
    chosen = settings.get(SPEAKER_SETTING)
    return SonosService(
        chosen if chosen and isinstance(chosen, str) else SONOS_SPEAKER_NAME,
        on_select=lambda name: settings.save(SPEAKER_SETTING, name),
        **SONOS_OPTIONS,
    )


def create_app(
    create_rfid: Callable[[], RFIDService] = create_rfid_service,
    create_sonos: Callable[
        [CardMappingService, SettingsService], SonosService
    ] = create_sonos_service,
    card_mappings_file: str = CARD_MAPPINGS_FILE,
    settings_file: str = SETTINGS_FILE,
) -> FastAPI:
    @asynccontextmanager
    async def lifespan(app: FastAPI):
        logger.info("🚀 Starting RiverHub backend...")
        logger.info(f"Environment: {NODE_ENV}")
        logger.info(f"Port: {PORT}")

        card_mappings = CardMappingService(card_mappings_file)
        try:
            await card_mappings.load()
        except Exception:
            # Keep the clock and controls alive; the watcher reloads once it's fixed
            logger.error("Continuing without card mappings until the file is fixed")
        await card_mappings.start_watching()

        settings = SettingsService(settings_file)
        features = FeatureService(settings)
        routines = RoutineService(settings)

        rfid = create_rfid()
        sonos = create_sonos(card_mappings, settings)
        ws_manager = WebSocketManager()
        integration = IntegrationService(
            rfid, sonos, card_mappings, features, routines, ws_manager
        )
        app.state.services = Services(
            rfid, sonos, card_mappings, features, routines, ws_manager, integration
        )
        await integration.setup()

        logger.info(f"✅ RiverHub backend running on port {PORT}")
        logger.info(f"   RFID mode: {rfid.mode}")
        logger.info(f"   WebSocket: ws://localhost:{PORT}/ws")
        logger.info(f"   Health check: http://localhost:{PORT}/health")

        yield

        logger.info("🛑 Shutting down gracefully...")
        await integration.shutdown()
        await card_mappings.stop_watching()
        logger.info("✅ Shutdown complete")

    app = FastAPI(title="RiverHub Backend", lifespan=lifespan)

    app.include_router(router)

    static_dir = Path(STATIC_FILES)
    if NODE_ENV == "production" and static_dir.exists():
        serve_frontend(app, static_dir)

    return app


app = create_app()


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=PORT,
        reload=(NODE_ENV == "development"),
    )
