import logging
import os
from contextlib import asynccontextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Dict, Optional

from fastapi import (
    APIRouter,
    Depends,
    FastAPI,
    HTTPException,
    WebSocket,
    WebSocketDisconnect,
)
from fastapi.middleware.cors import CORSMiddleware
from fastapi.requests import HTTPConnection
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from pydantic import BaseModel
from dotenv import load_dotenv

from services.rfid_service import RFIDService
from services.sonos_service import SonosService
from services.card_mapping_service import CardMappingService
from services.feature_service import FeatureService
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


@dataclass
class Services:
    rfid: RFIDService
    sonos: SonosService
    card_mappings: CardMappingService
    features: FeatureService
    ws_manager: WebSocketManager
    integration: IntegrationService


def get_services(connection: HTTPConnection) -> Services:
    """The running app's services, for HTTP and WebSocket routes alike"""
    return connection.app.state.services


router = APIRouter()


# Pydantic models for API
class CardMappingCreate(BaseModel):
    type: str
    data: str
    name: Optional[str] = None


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


def serve_frontend(app: FastAPI, static_dir: Path) -> None:
    """Serve the built frontend. Its catch-all route must be registered last."""
    logger.info(f"Serving static files from: {static_dir}")

    app.mount(
        "/assets",
        StaticFiles(directory=str(static_dir / "assets")),
        name="assets",
    )

    # SPA fallback - serve index.html for all other routes
    @app.get("/{full_path:path}")
    async def serve_spa(full_path: str):
        index_file = static_dir / "index.html"
        if index_file.exists():
            return FileResponse(index_file)
        raise HTTPException(status_code=404, detail="Not found")


def create_rfid_service() -> RFIDService:
    return RFIDService(
        mode=RFID_MODE,
        poll_interval=RFID_POLL_INTERVAL,
        removal_seconds=RFID_REMOVAL_SECONDS,
    )


def create_sonos_service(card_mappings: CardMappingService) -> SonosService:
    """The configured speaker, found in the background once polling starts"""
    return SonosService(SONOS_SPEAKER_NAME, **SONOS_OPTIONS)


def create_app(
    create_rfid: Callable[[], RFIDService] = create_rfid_service,
    create_sonos: Callable[[CardMappingService], SonosService] = create_sonos_service,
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

        features = FeatureService(settings_file)
        features.load()

        rfid = create_rfid()
        sonos = create_sonos(card_mappings)
        ws_manager = WebSocketManager()
        integration = IntegrationService(
            rfid, sonos, card_mappings, features, ws_manager
        )
        app.state.services = Services(
            rfid, sonos, card_mappings, features, ws_manager, integration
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

    if NODE_ENV == "development":
        app.add_middleware(
            CORSMiddleware,
            allow_origins=["http://localhost:5173", "http://localhost:5174"],
            allow_credentials=True,
            allow_methods=["*"],
            allow_headers=["*"],
        )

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
