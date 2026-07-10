from __future__ import annotations

import json

import pytest

from config import load_config


def test_load_config_supports_notification_mode(tmp_path) -> None:
    config_path = tmp_path / "config.json"
    config_path.write_text(
        json.dumps(
            {
                "timezone": "Asia/Tokyo",
                "notification_mode": "always",
                "symbols": [{"symbol": "QQQ", "entry_price": None}],
            }
        ),
        encoding="utf-8",
    )

    config = load_config(config_path)

    assert config.notification_mode == "always"


def test_load_config_rejects_invalid_notification_mode(tmp_path) -> None:
    config_path = tmp_path / "config.json"
    config_path.write_text(
        json.dumps(
            {
                "timezone": "Asia/Tokyo",
                "notification_mode": "sometimes",
                "symbols": [{"symbol": "QQQ", "entry_price": None}],
            }
        ),
        encoding="utf-8",
    )

    with pytest.raises(ValueError, match="notification_mode"):
        load_config(config_path)
