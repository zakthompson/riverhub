import asyncio
from typing import Any, Dict, Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from dev.hub import HubUnavailableError, fetch_hub_cards
from dev.switchable_speaker import ConfirmationRequiredError
from main import Services, get_services


class SpeakerSelection(BaseModel):
    name: Optional[str]
    confirmed: bool = False


def describe_speaker(services: Services) -> Dict[str, Any]:
    speaker = services.sonos
    return {"name": speaker.selected, "isReachable": speaker.is_reachable()}


def create_dev_router(hub_url: str) -> APIRouter:
    router = APIRouter(prefix="/dev")

    @router.get("/speakers")
    async def list_speakers(services: Services = Depends(get_services)):
        try:
            names = await services.sonos.list_speakers()
        except Exception as error:
            raise HTTPException(502, f"Couldn't look for speakers: {error}")
        return {
            "speakers": [
                {
                    "name": name,
                    "needsConfirmation": services.sonos.needs_confirmation(name),
                }
                for name in names
            ]
        }

    @router.get("/speaker")
    async def get_speaker(services: Services = Depends(get_services)):
        return describe_speaker(services)

    @router.put("/speaker")
    async def select_speaker(
        selection: SpeakerSelection, services: Services = Depends(get_services)
    ):
        try:
            await services.sonos.select(selection.name, selection.confirmed)
        except ConfirmationRequiredError as error:
            raise HTTPException(409, str(error))
        # Otherwise tapping the last card again could be ignored as already playing
        services.integration.current_card_id = None
        return describe_speaker(services)

    @router.post("/cards/{card_id}/tap")
    async def tap_card(card_id: str, services: Services = Depends(get_services)):
        services.rfid.tap(card_id)
        return {"success": True}

    @router.post("/cards/pull")
    async def pull_cards(services: Services = Depends(get_services)):
        try:
            cards = await asyncio.to_thread(fetch_hub_cards, hub_url)
        except HubUnavailableError as error:
            raise HTTPException(502, str(error))
        try:
            await services.card_mappings.merge_mappings(cards)
        except (OSError, ValueError, TypeError) as error:
            raise HTTPException(500, f"Couldn't save the cards: {error}")
        return {
            "pulled": len(cards),
            "total": len(services.card_mappings.get_all_mappings()),
        }

    return router
