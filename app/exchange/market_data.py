import pandas as pd


async def fetch_closed_candles(client, symbol: str, interval: str, limit: int) -> pd.DataFrame:
    raw = await client.futures_klines(symbol=symbol, interval=interval, limit=limit)
    columns = ["open_time", "open", "high", "low", "close", "volume",
               "close_time", "quote_volume", "trades", "taker_buy_base",
               "taker_buy_quote", "ignore"]
    df = pd.DataFrame(raw, columns=columns)
    for col in ("open", "high", "low", "close", "volume"):
        df[col] = df[col].astype(float)
    df["open_time"] = pd.to_datetime(df["open_time"], unit="ms", utc=True)
    df["close_time"] = pd.to_datetime(df["close_time"], unit="ms", utc=True)
    # Exclude the live, unfinished candle to avoid repainting signals.
    now = pd.Timestamp.now(tz="UTC")
    return df.loc[df["close_time"] < now].reset_index(drop=True)
