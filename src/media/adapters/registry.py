"""Single source of truth for the six media channel keys and config filenames."""
from __future__ import annotations

CHANNEL_CONFIG_FILES: dict[str, str] = {
    "meta": "meta.yml",
    "pinterest": "pinterest.yml",
    "google_ads": "google_ads.yml",
    "flyers": "flyers.yml",
    "radio": "radio.yml",
    "tv": "tv.yml",
}

CHANNEL_KEYS: tuple[str, ...] = tuple(CHANNEL_CONFIG_FILES.keys())


def channel_config_filename(channel_key: str) -> str:
    try:
        return CHANNEL_CONFIG_FILES[channel_key]
    except KeyError as exc:
        raise KeyError(
            f"Unknown channel '{channel_key}'. Expected one of: {', '.join(CHANNEL_KEYS)}"
        ) from exc


def assert_known_channel(channel_key: str) -> None:
    channel_config_filename(channel_key)
