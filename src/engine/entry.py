from __future__ import annotations

import math

import pandas as pd

from constants import STOP_LOSS_PCT, TAKE_PROFIT_PCT
from engine.indicators import with_indicators
from models import EntryCandidate, IndicatorSnapshot, PositionPlan, RiskRewardProfile


class RiskRewardCalculator:
    def __init__(self, stop_loss_pct: float = STOP_LOSS_PCT, take_profit_pct: float = TAKE_PROFIT_PCT) -> None:
        self.stop_loss_pct = stop_loss_pct
        self.take_profit_pct = take_profit_pct

    def calculate(self, entry_price: float) -> RiskRewardProfile:
        stop = round(entry_price * (1 + self.stop_loss_pct / 100), 2)
        target = round(entry_price * (1 + self.take_profit_pct / 100), 2)
        risk = entry_price - stop
        reward = target - entry_price
        rr = round(reward / risk, 2) if risk > 0 else 0
        return RiskRewardProfile(
            entry=entry_price,
            stop=stop,
            target=target,
            risk_pct=abs(self.stop_loss_pct),
            reward_pct=self.take_profit_pct,
            rr=rr,
        )


class PositionSizer:
    def calculate(
        self,
        investment: float | None,
        entry_price: float,
        investment_currency: str,
        fx_rate: float,
    ) -> PositionPlan | None:
        if investment is None or investment <= 0 or entry_price <= 0:
            return None
        price_in_investment_currency = entry_price * fx_rate
        quantity = math.floor(investment / price_in_investment_currency)
        used_amount = quantity * price_in_investment_currency
        return PositionPlan(
            investment=investment,
            investment_currency=investment_currency,
            fx_rate=fx_rate,
            quantity=quantity,
            used_amount=used_amount,
            remaining_cash=investment - used_amount,
        )


class EntryPriceCalculator:
    def __init__(
        self,
        risk_reward_calculator: RiskRewardCalculator | None = None,
        position_sizer: PositionSizer | None = None,
    ) -> None:
        self.risk_reward_calculator = risk_reward_calculator or RiskRewardCalculator()
        self.position_sizer = position_sizer or PositionSizer()

    def calculate(
        self,
        data: pd.DataFrame,
        indicators: IndicatorSnapshot,
        investment: float | None,
        investment_currency: str,
        fx_rate: float,
    ) -> list[EntryCandidate]:
        enriched = with_indicators(data).dropna(subset=["MA20", "MA100", "VolumeMA20"]).copy()
        support_price = self.find_nearest_support(enriched, indicators.close)
        breakout_price = self.round_breakout_price(indicators.previous_5day_high)
        candidates = [
            self.create_candidate(
                rank=1,
                label="20MA押し目",
                price=indicators.ma20,
                rating=self.rate_pullback(indicators),
                reason="もっとも期待値が高い押し目候補。",
                investment=investment,
                investment_currency=investment_currency,
                fx_rate=fx_rate,
            ),
            self.create_candidate(
                rank=2,
                label="サポート",
                price=support_price,
                rating="○",
                reason="直近安値、ピボット、出来高の多い価格帯、スイング安値から最も近い支持線。",
                investment=investment,
                investment_currency=investment_currency,
                fx_rate=fx_rate,
            ),
            self.create_candidate(
                rank=3,
                label="ブレイクアウト",
                price=breakout_price,
                rating="△",
                reason="高値更新でエントリーする投資家向け。",
                investment=investment,
                investment_currency=investment_currency,
                fx_rate=fx_rate,
            ),
        ]
        return candidates

    def create_candidate(
        self,
        rank: int,
        label: str,
        price: float,
        rating: str,
        reason: str,
        investment: float | None,
        investment_currency: str,
        fx_rate: float,
    ) -> EntryCandidate:
        risk_reward = self.risk_reward_calculator.calculate(price)
        return EntryCandidate(
            rank=rank,
            label=label,
            price=price,
            rating=rating,
            reason=reason,
            risk_reward=risk_reward,
            position_plan=self.position_sizer.calculate(investment, price, investment_currency, fx_rate),
        )

    def find_nearest_support(self, data: pd.DataFrame, current_price: float) -> float:
        recent = data.tail(60)
        candidates = [
            self.recent_low(recent),
            self.pivot_support(recent),
            self.high_volume_price(recent),
            self.swing_low(recent),
        ]
        below_price = [price for price in candidates if price > 0 and price <= current_price]
        if below_price:
            return max(below_price)
        return min(candidates, key=lambda price: abs(current_price - price))

    def recent_low(self, data: pd.DataFrame) -> float:
        return float(data["Low"].tail(20).min())

    def pivot_support(self, data: pd.DataFrame) -> float:
        latest = data.iloc[-1]
        pivot = (float(latest["High"]) + float(latest["Low"]) + float(latest["Close"])) / 3
        return 2 * pivot - float(latest["High"])

    def high_volume_price(self, data: pd.DataFrame) -> float:
        high_volume_row = data.tail(30).sort_values("Volume", ascending=False).iloc[0]
        return float(high_volume_row["Close"])

    def swing_low(self, data: pd.DataFrame) -> float:
        lows = data["Low"].tail(30)
        swing_candidates: list[float] = []
        for index in range(2, len(lows) - 2):
            window = lows.iloc[index - 2 : index + 3]
            current = float(lows.iloc[index])
            if current == float(window.min()):
                swing_candidates.append(current)
        if swing_candidates:
            return swing_candidates[-1]
        return float(lows.min())

    def round_breakout_price(self, previous_high: float) -> float:
        return round(math.ceil((previous_high + 0.01) * 10) / 10, 2)

    def rate_pullback(self, indicators: IndicatorSnapshot) -> str:
        if indicators.ma20 > indicators.ma100 and indicators.close > indicators.ma20:
            return "◎"
        if indicators.close > indicators.ma100:
            return "○"
        return "△"


class AICommentGenerator:
    def generate(
        self,
        indicators: IndicatorSnapshot,
        candidates: list[EntryCandidate],
        conclusion: str,
    ) -> str:
        ma20_distance = percentage_distance(indicators.close, indicators.ma20)
        ma100_distance = percentage_distance(indicators.close, indicators.ma100)
        primary = candidates[0]
        rr = primary.risk_reward.rr
        sentences = [
            self.trend_sentence(indicators),
            f"現在価格は20MAから{ma20_distance:.1f}%、100MAから{ma100_distance:.1f}%離れています。",
            self.rsi_sentence(indicators.rsi14),
            self.macd_sentence(indicators),
            self.volume_sentence(indicators),
            f"推奨①のRRは{rr:.1f}です。",
        ]
        if conclusion == "今日は待ち":
            sentences.append("新規購入する場合は推奨①または推奨②まで待つ方が期待値は高いと判断します。")
            if ma20_distance > 5:
                sentences.append("現在価格で飛び乗る場合は20MAからの乖離によりリスクリワードが悪化しやすいです。")
        else:
            sentences.append("現在買う場合も、損切りと利確ラインを事前に決めてから判断する局面です。")
        return "\n".join(sentences)

    def trend_sentence(self, indicators: IndicatorSnapshot) -> str:
        if indicators.close > indicators.ma20 > indicators.ma100:
            return "現在は100MA・20MAともに上向きの強い上昇トレンドです。"
        if indicators.close > indicators.ma100:
            return "100MAは上回っていますが、20MAとの位置関係を慎重に見たい局面です。"
        return "現在は中期トレンドが弱く、無理に入る場面ではありません。"

    def rsi_sentence(self, rsi: float) -> str:
        if rsi >= 70:
            return f"RSIは{rsi:.0f}で過熱感があります。"
        if rsi <= 30:
            return f"RSIは{rsi:.0f}で売られすぎの参考シグナルがあります。"
        return f"RSIは{rsi:.0f}で極端な過熱感はありません。"

    def macd_sentence(self, indicators: IndicatorSnapshot) -> str:
        if indicators.macd_cross == "golden":
            return "MACDはゴールデンクロスで勢いが出始めています。"
        if indicators.macd_cross == "dead":
            return "MACDはデッドクロスで短期の失速に注意です。"
        if indicators.macd > indicators.macd_signal:
            return "MACDは強気圏を維持しています。"
        return "MACDは弱気で、すぐに強く買う根拠は不足しています。"

    def volume_sentence(self, indicators: IndicatorSnapshot) -> str:
        if indicators.volume > indicators.volume_ma20:
            return "出来高は20日平均を上回り、参加者の増加が見られます。"
        return "出来高は20日平均以下で、強い資金流入はまだ確認しづらいです。"


def percentage_distance(current: float, reference: float) -> float:
    return (current / reference - 1) * 100
