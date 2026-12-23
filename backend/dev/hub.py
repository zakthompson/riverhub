import json
import urllib.request
from http.client import HTTPException
from typing import Dict

from services.card_mapping_service import CardMapping

TIMEOUT_SECONDS = 5


class HubUnavailableError(Exception):
    """The real hub couldn't be reached, or didn't answer with a card list."""


def fetch_hub_cards(hub_url: str) -> Dict[str, CardMapping]:
    """Read the card list from the real hub, which is left unchanged"""
    try:
        with urllib.request.urlopen(
            f"{hub_url}/api/cards", timeout=TIMEOUT_SECONDS
        ) as response:
            cards = json.load(response)["cards"]
        return {card_id: CardMapping(**card) for card_id, card in cards.items()}
    except (OSError, HTTPException) as error:
        raise HubUnavailableError(f"Can't reach the hub at {hub_url}: {error}")
    except (ValueError, KeyError, TypeError, AttributeError) as error:
        raise HubUnavailableError(f"No usable card list at {hub_url}: {error}")
