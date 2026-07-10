from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

from constants import STOP_LOSS_PCT, TAKE_PROFIT_PCT
from models import Evaluation, NotificationDecision


LOGGER = logging.getLogger(__name__)


def load_state(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {"symbols": {}}
    with path.open("r", encoding="utf-8") as file:
        return json.load(file)


def save_state(path: Path, evaluations: list[Evaluation]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    state = {
        "symbols": {evaluation.symbol: serialize_evaluation_state(evaluation) for evaluation in evaluations}
    }
    with path.open("w", encoding="utf-8") as file:
        json.dump(state, file, ensure_ascii=False, indent=2)
    LOGGER.info("Saved state: %s", path)


def serialize_evaluation_state(evaluation: Evaluation) -> dict[str, Any]:
    indicators = evaluation.indicators
    profit_loss_pct = evaluation.profit_loss_pct
    return {
        "status": evaluation.status,
        "score": evaluation.score.total,
        "is_buy_candidate": evaluation.is_buy_candidate,
        "above_ma20": indicators.close > indicators.ma20,
        "above_ma100": indicators.close > indicators.ma100,
        "take_profit_reached": profit_loss_pct is not None and profit_loss_pct >= TAKE_PROFIT_PCT,
        "stop_loss_reached": profit_loss_pct is not None and profit_loss_pct <= STOP_LOSS_PCT,
    }


def decide_notification(previous_state: dict[str, Any], evaluations: list[Evaluation], errors: list[str]) -> NotificationDecision:
    events: list[str] = []
    previous_symbols = previous_state.get("symbols", {})
    for evaluation in evaluations:
        previous = previous_symbols.get(evaluation.symbol, {})
        current = serialize_evaluation_state(evaluation)
        events.extend(symbol_events(evaluation.symbol, previous, current))
    for error in errors:
        events.append(f"エラー: {error}")
    return NotificationDecision(should_notify=bool(events), events=events)


def symbol_events(symbol: str, previous: dict[str, Any], current: dict[str, Any]) -> list[str]:
    events: list[str] = []
    if became_true(previous, current, "is_buy_candidate"):
        events.append(f"{symbol}: 買い候補になった")
    if became_false(previous, current, "is_buy_candidate"):
        events.append(f"{symbol}: 買い候補ではなくなった")
    if became_true(previous, current, "take_profit_reached"):
        events.append(f"{symbol}: 利確条件到達")
    if became_true(previous, current, "stop_loss_reached"):
        events.append(f"{symbol}: 損切り条件到達")
    if became_false(previous, current, "above_ma20"):
        events.append(f"{symbol}: 20日線割れ")
    if became_false(previous, current, "above_ma100"):
        events.append(f"{symbol}: 100日線割れ")
    return events


def became_true(previous: dict[str, Any], current: dict[str, Any], key: str) -> bool:
    return not bool(previous.get(key)) and bool(current.get(key))


def became_false(previous: dict[str, Any], current: dict[str, Any], key: str) -> bool:
    return bool(previous.get(key)) and not bool(current.get(key))
