from types import SimpleNamespace

import pandas as pd

from app.strategy.signals import generate_signal


def test_no_signal_with_flat_market():
    close = [100.0] * 120
    candles = pd.DataFrame({
        "open_time": pd.date_range("2025-01-01", periods=120, freq="15min", tz="UTC"),
        "close": close, "high": [101.0] * 120, "low": [99.0] * 120,
    })
    cfg = SimpleNamespace(
        ema_fast=20, ema_slow=50, rsi_period=14, atr_period=14,
        rsi_long_min=50, rsi_long_max=70, rsi_short_min=30, rsi_short_max=50,
        atr_stop_multiplier=1.5, take_profit_r_multiple=2.0,
    )
    assert generate_signal("BTCUSDT", candles, cfg) is None
