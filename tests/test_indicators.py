import pandas as pd

from app.strategy.indicators import add_indicators


def test_indicators_are_added():
    close = [100 + i * 0.2 for i in range(100)]
    df = pd.DataFrame({
        "close": close,
        "high": [x + 1 for x in close],
        "low": [x - 1 for x in close],
    })
    result = add_indicators(df)
    for column in ("ema_fast", "ema_slow", "rsi", "macd", "macd_signal", "macd_hist", "atr"):
        assert column in result
        assert pd.notna(result[column].iloc[-1])
