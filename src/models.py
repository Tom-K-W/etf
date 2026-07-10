from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

import pandas as pd


@dataclass(frozen=True)
class SymbolConfig:
    symbol: str
    entry_price: float | None = None
    position_size: float | None = None
    market: str | None = None
    currency: str = "USD"


@dataclass(frozen=True)
class AppConfig:
    symbols: list[SymbolConfig]
    timezone: str
    chart_dir: Path
    state_path: Path
    notification_mode: str
    investment: float | None
    investment_currency: str
    fx_rate: float


@dataclass(frozen=True)
class IndicatorSnapshot:
    close: float
    high: float
    volume: float
    ma20: float
    ma100: float
    previous_5day_high: float
    volume_ma20: float
    rsi14: float
    macd: float
    macd_signal: float
    macd_histogram: float
    macd_cross: str | None
    weekly_return_pct: float | None


@dataclass(frozen=True)
class ScoreBreakdown:
    total: int
    stars: str
    earned: dict[str, int]
    missed: dict[str, int]


@dataclass(frozen=True)
class RiskRewardProfile:
    entry: float
    stop: float
    target: float
    risk_pct: float
    reward_pct: float
    rr: float


@dataclass(frozen=True)
class PositionPlan:
    investment: float
    investment_currency: str
    fx_rate: float
    quantity: int
    used_amount: float
    remaining_cash: float


@dataclass(frozen=True)
class EntryCandidate:
    rank: int
    label: str
    price: float
    rating: str
    reason: str
    risk_reward: RiskRewardProfile
    position_plan: PositionPlan | None = None


@dataclass(frozen=True)
class Evaluation:
    symbol: str
    evaluated_at: datetime
    entry_price: float | None
    indicators: IndicatorSnapshot
    score: ScoreBreakdown
    status: str
    reasons: list[str]
    warnings: list[str]
    profit_loss_pct: float | None
    is_buy_candidate: bool
    is_holding: bool
    entry_candidates: list[EntryCandidate] = field(default_factory=list)
    conclusion: str = ""
    conclusion_reasons: list[str] = field(default_factory=list)
    ai_comment: str = ""
    chart_path: Path | None = None
    raw_data: pd.DataFrame = field(repr=False, compare=False, default_factory=pd.DataFrame)


@dataclass(frozen=True)
class NotificationDecision:
    should_notify: bool
    events: list[str]


@dataclass(frozen=True)
class EvaluationRun:
    evaluations: list[Evaluation]
    errors: list[str]
    is_weekly_report: bool
    should_notify: bool
    notification_events: list[str]
