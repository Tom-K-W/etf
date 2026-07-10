from __future__ import annotations

from datetime import datetime

import pandas as pd

from constants import RSI_OVERSOLD, STOP_LOSS_PCT, TAKE_PROFIT_PCT
from engine.entry import AICommentGenerator, EntryPriceCalculator, percentage_distance
from engine.indicators import latest_snapshot
from engine.score import score_indicators
from models import Evaluation, SymbolConfig


def evaluate_symbol(
    symbol_config: SymbolConfig,
    data: pd.DataFrame,
    evaluated_at: datetime,
    investment: float | None = None,
    investment_currency: str = "JPY",
    fx_rate: float = 150.0,
) -> Evaluation:
    indicators = latest_snapshot(data)
    entry_candidates = EntryPriceCalculator().calculate(data, indicators, investment, investment_currency, fx_rate)
    score = score_indicators(indicators, entry_candidates)
    is_holding = symbol_config.entry_price is not None
    profit_loss_pct = calculate_profit_loss_pct(indicators.close, symbol_config.entry_price)
    is_buy_candidate = (
        indicators.close > indicators.ma20
        and indicators.close > indicators.ma100
        and indicators.close > indicators.previous_5day_high
        and best_rr(entry_candidates) >= 2.0
    )

    status = determine_status(is_holding, is_buy_candidate, indicators.close, indicators.ma20, profit_loss_pct)
    reasons = build_reasons(indicators)
    warnings = build_warnings(indicators, profit_loss_pct)
    conclusion, conclusion_reasons = build_conclusion(indicators, entry_candidates, is_buy_candidate)
    ai_comment = AICommentGenerator().generate(indicators, entry_candidates, conclusion)
    return Evaluation(
        symbol=symbol_config.symbol,
        evaluated_at=evaluated_at,
        entry_price=symbol_config.entry_price,
        indicators=indicators,
        score=score,
        status=status,
        reasons=reasons,
        warnings=warnings,
        profit_loss_pct=profit_loss_pct,
        is_buy_candidate=is_buy_candidate,
        is_holding=is_holding,
        entry_candidates=entry_candidates,
        conclusion=conclusion,
        conclusion_reasons=conclusion_reasons,
        ai_comment=ai_comment,
        raw_data=data,
    )


def calculate_profit_loss_pct(close: float, entry_price: float | None) -> float | None:
    if entry_price is None:
        return None
    return (close / entry_price - 1) * 100


def determine_status(
    is_holding: bool,
    is_buy_candidate: bool,
    close: float,
    ma20: float,
    profit_loss_pct: float | None,
) -> str:
    if profit_loss_pct is not None and profit_loss_pct >= TAKE_PROFIT_PCT:
        return "利確候補"
    if profit_loss_pct is not None and profit_loss_pct <= STOP_LOSS_PCT:
        return "損切り警戒"
    if is_holding and close > ma20:
        return "保有継続"
    if is_buy_candidate:
        return "買い候補"
    return "様子見"


def build_reasons(indicators) -> list[str]:
    reasons: list[str] = []
    reasons.append("✓20MAより上" if indicators.close > indicators.ma20 else "×20MA以下")
    reasons.append("✓100MAより上" if indicators.close > indicators.ma100 else "×100MA以下")
    reasons.append("✓5日高値更新" if indicators.close > indicators.previous_5day_high else "×5日高値未更新")
    reasons.append("✓出来高増加" if indicators.volume > indicators.volume_ma20 else "×出来高は20日平均以下")
    if indicators.rsi14 < 70:
        reasons.append(f"✓RSI {indicators.rsi14:.0f}")
    else:
        reasons.append(f"×RSI {indicators.rsi14:.0f}で過熱気味")
    if indicators.macd_cross == "golden":
        reasons.append("✓MACD GC")
    elif indicators.macd_cross == "dead":
        reasons.append("×MACD DC")
    elif indicators.macd > indicators.macd_signal:
        reasons.append("✓MACD強気")
    else:
        reasons.append("×MACD弱気")
    return reasons


def build_warnings(indicators, profit_loss_pct: float | None) -> list[str]:
    warnings: list[str] = []
    if indicators.close <= indicators.ma20:
        warnings.append("20日線割れ")
    if indicators.close <= indicators.ma100:
        warnings.append("100日線割れ")
    if indicators.rsi14 >= 70:
        warnings.append("RSI 70以上で過熱気味")
    if indicators.rsi14 <= RSI_OVERSOLD:
        warnings.append("RSI 30以下で売られすぎ")
    if indicators.macd_cross == "dead":
        warnings.append("MACDデッドクロス")
    if profit_loss_pct is not None and profit_loss_pct >= TAKE_PROFIT_PCT:
        warnings.append("利確条件到達")
    if profit_loss_pct is not None and profit_loss_pct <= STOP_LOSS_PCT:
        warnings.append("損切り条件到達")
    return warnings


def best_rr(entry_candidates) -> float:
    if not entry_candidates:
        return 0
    return max(candidate.risk_reward.rr for candidate in entry_candidates)


def build_conclusion(indicators, entry_candidates, is_buy_candidate: bool) -> tuple[str, list[str]]:
    reasons: list[str] = []
    ma20_distance = percentage_distance(indicators.close, indicators.ma20)
    primary_rr = entry_candidates[0].risk_reward.rr if entry_candidates else 0
    if is_buy_candidate:
        conclusion = "買い候補"
        if abs(ma20_distance) <= 3:
            reasons.append("20MA付近")
        if primary_rr >= 2:
            reasons.append(f"RR {primary_rr:.1f}")
        if indicators.close >= indicators.previous_5day_high * 0.995:
            reasons.append("高値更新目前")
        if indicators.macd_cross == "golden":
            reasons.append("MACD GC")
        elif indicators.macd > indicators.macd_signal:
            reasons.append("MACD強気")
        return conclusion, reasons or ["主要条件を満たしています"]

    conclusion = "今日は待ち"
    if ma20_distance > 5:
        reasons.append("20MAから離れすぎ")
    if primary_rr < 2:
        reasons.append("RRが低い")
    if indicators.close > indicators.ma20:
        reasons.append("押し目待ち")
    if indicators.close <= indicators.previous_5day_high:
        reasons.append("高値更新待ち")
    if indicators.macd <= indicators.macd_signal:
        reasons.append("MACDが弱い")
    return conclusion, reasons or ["条件が揃うまで待ち"]
