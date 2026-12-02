from dataclasses import dataclass
from typing import Literal

import pandas as pd

from app.strategy.indicators import add_indicators


@dataclass(frozen=True)
class TradeSignal:
    symbol: str
    side: Literal["LONG", "SHORT"]
    entry: float
    stop_loss: float
    take_profit: float
    atr: float
    candle_time: str
    reason: str


def generate_signal(symbol: str, candles: pd.DataFrame, settings) -> TradeSignal | None:
    if len(candles) < max(settings.ema_slow, settings.rsi_period, 30) + 5:
        return None

    df = add_indicators(candles, settings.ema_fast, settings.ema_slow,
                        settings.rsi_period, settings.atr_period)
    # The exchange adapter removes the currently forming candle.
    row = df.iloc[-1]
    values = [row.get(k) for k in ("close", "ema_fast", "ema_slow", "rsi",
                                    "macd", "macd_signal", "macd_hist", "atr")]
    if any(pd.isna(v) for v in values):
        return None

    entry = float(row["close"])
    atr = float(row["atr"])
    if entry <= 0 or atr <= 0:
        return None

    long_ok = (
        row["ema_fast"] > row["ema_slow"]
        and settings.rsi_long_min <= row["rsi"] <= settings.rsi_long_max
        and row["macd"] > row["macd_signal"]
        and row["macd_hist"] > 0
    )
    short_ok = (
        row["ema_fast"] < row["ema_slow"]
        and settings.rsi_short_min <= row["rsi"] <= settings.rsi_short_max
        and row["macd"] < row["macd_signal"]
        and row["macd_hist"] < 0
    )
    distance = atr * settings.atr_stop_multiplier
    if long_ok:
        stop, target = entry - distance, entry + distance * settings.take_profit_r_multiple
        side = "LONG"
    elif short_ok:
        stop, target = entry + distance, entry - distance * settings.take_profit_r_multiple
        side = "SHORT"
    else:
        return None

    return TradeSignal(
        symbol=symbol, side=side, entry=entry, stop_loss=stop, take_profit=target,
        atr=atr, candle_time=str(row.get("open_time", "")),
        reason=f"EMA trend + RSI {float(row['rsi']):.1f} + MACD confirmation",
    )
