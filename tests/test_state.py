from __future__ import annotations

from state import symbol_events


def test_symbol_events_detect_buy_candidate_transition() -> None:
    events = symbol_events("QQQ", {"is_buy_candidate": False}, {"is_buy_candidate": True})

    assert "QQQ: 買い候補になった" in events


def test_symbol_events_detect_ma_break() -> None:
    events = symbol_events("QQQ", {"above_ma20": True}, {"above_ma20": False})

    assert "QQQ: 20日線割れ" in events
