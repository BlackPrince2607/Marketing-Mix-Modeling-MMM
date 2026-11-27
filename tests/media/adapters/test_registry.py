from __future__ import annotations

import pytest

from media.adapters.registry import CHANNEL_KEYS, assert_known_channel, channel_config_filename


def test_six_channels():
    assert CHANNEL_KEYS == (
        "meta",
        "pinterest",
        "google_ads",
        "flyers",
        "radio",
        "tv",
    )


def test_unknown_channel_raises():
    with pytest.raises(KeyError):
        channel_config_filename("tiktok")
    with pytest.raises(KeyError):
        assert_known_channel("tiktok")
