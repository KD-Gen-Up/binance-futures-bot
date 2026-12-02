from app.risk.manager import calculate_quantity, validate_leverage, RiskError


async def _symbol_filters(client, symbol: str):
    info = await client.futures_exchange_info()
    item = next((s for s in info["symbols"] if s["symbol"] == symbol), None)
    if not item or item.get("status") != "TRADING":
        raise RiskError(f"{symbol} is not available for trading")
    filters = {f["filterType"]: f for f in item["filters"]}
    lot = filters.get("LOT_SIZE")
    price = filters.get("PRICE_FILTER")
    if not lot or not price:
        raise RiskError("Missing exchange filters")
    return float(lot["stepSize"]), float(lot["minQty"]), float(price["tickSize"])


async def execute_approved_signal(client, settings, signal: dict, dry_run: bool = True) -> str:
    if not settings.binance_testnet:
        raise RuntimeError("Live trading is disabled")
    validate_leverage(settings.leverage, settings.max_leverage)

    mode = await client.futures_get_position_mode()
    if mode.get("dualSidePosition"):
        raise RiskError("Switch the Testnet account to One-way Mode before trading")

    positions = await client.futures_position_information()
    active = [p for p in positions if float(p.get("positionAmt", 0)) != 0]
    if active:
        raise RiskError("An open futures position already exists; refusing a new entry")

    balances = await client.futures_account_balance()
    usdt = next((float(x["balance"]) for x in balances if x["asset"] == "USDT"), 0.0)
    step, min_qty, tick = await _symbol_filters(client, signal["symbol"])
    qty = calculate_quantity(
        equity=usdt, entry=float(signal["entry"]), stop=float(signal["stop_loss"]),
        risk_fraction=settings.risk_per_trade, step_size=step,
        min_qty=min_qty, min_notional=settings.min_notional_usdt,
    )
    if dry_run:
        return f"DRY RUN: {signal['side']} {signal['symbol']} qty={qty:g}; no orders sent."

    symbol = signal["symbol"]
    side = "BUY" if signal["side"] == "LONG" else "SELL"
    exit_side = "SELL" if side == "BUY" else "BUY"

    await client.futures_change_leverage(symbol=symbol, leverage=settings.leverage)
    # Entry is a market order. If either protective order fails, immediately attempt
    # to flatten the position; never leave an unprotected position intentionally.
    entry_order = await client.futures_create_order(
        symbol=symbol, side=side, type="MARKET", quantity=qty,
        newOrderRespType="RESULT",
    )
    try:
        await client.futures_create_order(
            symbol=symbol, side=exit_side, type="STOP_MARKET",
            stopPrice=round(float(signal["stop_loss"]) / tick) * tick,
            closePosition="true", workingType="MARK_PRICE",
        )
        await client.futures_create_order(
            symbol=symbol, side=exit_side, type="TAKE_PROFIT_MARKET",
            stopPrice=round(float(signal["take_profit"]) / tick) * tick,
            closePosition="true", workingType="MARK_PRICE",
        )
    except Exception:
        try:
            await client.futures_create_order(
                symbol=symbol, side=exit_side, type="MARKET",
                quantity=qty, reduceOnly="true",
            )
        finally:
            raise
    return f"Orders submitted. Entry order ID: {entry_order.get('orderId')}; qty={qty:g}"
