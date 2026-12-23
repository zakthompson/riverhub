import json
import logging
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, FrozenSet, List, Optional, Sequence, Tuple

logger = logging.getLogger(__name__)

MUSIC = "music"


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
)


class FeatureService:
    """Knows which features are on, and remembers the choices in a JSON file."""

    def __init__(self, settings_file: str, features: Sequence[Feature] = FEATURES):
        self._settings_file = Path(settings_file)
        self._features = features
        self._enabled = {
            feature.id: feature.enabled_by_default for feature in features
        }

    def load(self) -> None:
        """Apply the saved choices, keeping the defaults for anything unusable"""
        if not self._settings_file.exists():
            return
        try:
            saved = json.loads(self._settings_file.read_text())["features"]
            self._enabled.update(
                {
                    feature_id: enabled
                    for feature_id, enabled in saved.items()
                    if feature_id in self._enabled and isinstance(enabled, bool)
                }
            )
        except (OSError, ValueError, KeyError, TypeError, AttributeError) as error:
            logger.error(f"Using default settings, can't read the file: {error!r}")

    def is_enabled(self, feature_id: str) -> bool:
        return self._enabled[feature_id]

    def set_enabled(self, feature_id: str, enabled: bool) -> None:
        """Switch a feature, which takes effect even if saving the choice fails"""
        if feature_id not in self._enabled:
            raise KeyError(feature_id)
        self._enabled[feature_id] = enabled
        logger.info(f"Feature {feature_id} turned {'on' if enabled else 'off'}")
        self._save()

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

    def _save(self) -> None:
        # Swap in a finished file so losing power mid-write can't corrupt it
        temp_file = self._settings_file.with_suffix(".tmp")
        temp_file.write_text(json.dumps({"features": self._enabled}, indent=2))
        os.replace(temp_file, self._settings_file)
