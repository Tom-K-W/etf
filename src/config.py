from __future__ import annotations

import json
import logging
import os
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

from constants import DEFAULT_CHART_DIR, DEFAULT_CONFIG_PATH, DEFAULT_STATE_PATH, DEFAULT_TIMEZONE
from models import AppConfig, SymbolConfig


LOGGER = logging.getLogger(__name__)


def parse_optional_float(value: Any, name: str) -> float | None:
    if value is None or value == "":
        return None
    try:
        parsed = float(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{name} must be a number or null") from exc
    if parsed <= 0:
        raise ValueError(f"{name} must be greater than 0")
    return parsed


def load_config(path: Path | None = None) -> AppConfig:
    config_path = path or Path(os.getenv("CONFIG_PATH", DEFAULT_CONFIG_PATH))
    raw: dict[str, Any]
    config_json = os.getenv("CONFIG_JSON")
    if config_json:
        LOGGER.info("Loading config from CONFIG_JSON environment variable")
        raw = json.loads(config_json)
    elif config_path.exists():
        LOGGER.info("Loading config from %s", config_path)
        with config_path.open("r", encoding="utf-8") as file:
            raw = json.load(file)
    else:
        LOGGER.info("Config file %s was not found. Using defaults.", config_path)
        raw = {}

    timezone = str(os.getenv("TIMEZONE", raw.get("timezone", DEFAULT_TIMEZONE))).strip()
    validate_timezone(timezone)

    symbol_items = raw.get("symbols")
    if symbol_items is None:
        symbol_items = [
            {
                "symbol": os.getenv("SYMBOL", raw.get("symbol", "QQQ")),
                "entry_price": os.getenv("ENTRY_PRICE", raw.get("entry_price")),
                "position_size": os.getenv("POSITION_SIZE", raw.get("position_size")),
            }
        ]
    if not isinstance(symbol_items, list) or not symbol_items:
        raise ValueError("config symbols must be a non-empty list")

    symbols = [parse_symbol_config(item, index) for index, item in enumerate(symbol_items)]
    chart_dir = Path(os.getenv("CHART_DIR", raw.get("chart_dir", str(DEFAULT_CHART_DIR))))
    state_path = Path(os.getenv("STATE_PATH", raw.get("state_path", str(DEFAULT_STATE_PATH))))
    notification_mode = str(os.getenv("NOTIFICATION_MODE", raw.get("notification_mode", "changes_only"))).strip()
    validate_notification_mode(notification_mode)
    investment = parse_optional_float(os.getenv("INVESTMENT", raw.get("investment")), "investment")
    investment_currency = str(os.getenv("INVESTMENT_CURRENCY", raw.get("investment_currency", "JPY"))).strip().upper()
    fx_rate = parse_optional_float(os.getenv("FX_RATE", raw.get("fx_rate", 150.0)), "fx_rate") or 150.0
    return AppConfig(
        symbols=symbols,
        timezone=timezone,
        chart_dir=chart_dir,
        state_path=state_path,
        notification_mode=notification_mode,
        investment=investment,
        investment_currency=investment_currency,
        fx_rate=fx_rate,
    )


def parse_symbol_config(item: Any, index: int) -> SymbolConfig:
    if not isinstance(item, dict):
        raise ValueError(f"symbols[{index}] must be an object")
    symbol = str(item.get("symbol", "")).strip().upper()
    if not symbol:
        raise ValueError(f"symbols[{index}].symbol must not be empty")
    return SymbolConfig(
        symbol=symbol,
        entry_price=parse_optional_float(item.get("entry_price"), f"symbols[{index}].entry_price"),
        position_size=parse_optional_float(item.get("position_size"), f"symbols[{index}].position_size"),
        market=item.get("market"),
        currency=str(item.get("currency", "USD")),
    )


def validate_timezone(timezone: str) -> None:
    try:
        ZoneInfo(timezone)
    except Exception as exc:
        raise ValueError(f"timezone is invalid: {timezone}") from exc


def validate_notification_mode(notification_mode: str) -> None:
    valid_modes = {"always", "changes_only"}
    if notification_mode not in valid_modes:
        raise ValueError(f"notification_mode must be one of {sorted(valid_modes)}")
