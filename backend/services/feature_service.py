import logging
from dataclasses import dataclass
from typing import Any, Dict, FrozenSet, List, Optional, Sequence, Tuple

from .settings_service import SettingsService

logger = logging.getLogger(__name__)

MUSIC = "music"
ROUTINES = "routines"
FEATURES_SETTING = "features"


@dataclass(frozen=True)
class Feature:
    """Something that can be switched off. A card does nothing while its feature is."""

    id: str
    name: str
    description: str
    card_types: FrozenSet[str] = frozenset()
    # Off, so that deploying an unfinished feature doesn't put it in front of River
    enabled_by_default: bool = False


FEATURES: Tuple[Feature, ...] = (
    Feature(
        id=MUSIC,
        name="Music",
        description="Cards that play music, and the playback controls",
        card_types=frozenset({"sonos"}),
        enabled_by_default=True,
    ),
    Feature(
        id=ROUTINES,
        name="Routines",
        description="Morning and night checklists, opened from the clock",
    ),
)


class FeatureService:
    """Knows which features are on, and remembers the choices."""

    def __init__(
        self, settings: SettingsService, features: Sequence[Feature] = FEATURES
    ):
        self._settings = settings
        self._features = features
        saved = settings.get(FEATURES_SETTING)
        choices = saved if isinstance(saved, dict) else {}
        self._enabled = {
            feature.id: choices[feature.id]
            if isinstance(choices.get(feature.id), bool)
            else feature.enabled_by_default
            for feature in features
        }

    def is_enabled(self, feature_id: str) -> bool:
        return self._enabled[feature_id]

    def set_enabled(self, feature_id: str, enabled: bool) -> None:
        """Switch a feature, which takes effect even if saving the choice fails"""
        if feature_id not in self._enabled:
            raise KeyError(feature_id)
        self._enabled[feature_id] = enabled
        logger.info(f"Feature {feature_id} turned {'on' if enabled else 'off'}")
        self._settings.save(FEATURES_SETTING, self._enabled)

    def disabled_feature_for(self, card_type: str) -> Optional[Feature]:
        """The feature that is stopping this type of card from working, if any"""
        return next(
            (
                feature
                for feature in self._features
                if card_type in feature.card_types and not self._enabled[feature.id]
            ),
            None,
        )

    def describe(self) -> List[Dict[str, Any]]:
        """Every feature and its state, as sent to the pages"""
        return [
            {
                "id": feature.id,
                "name": feature.name,
                "description": feature.description,
                "enabled": self._enabled[feature.id],
                "cardTypes": sorted(feature.card_types),
            }
            for feature in self._features
        ]
