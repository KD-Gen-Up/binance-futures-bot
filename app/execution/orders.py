from decimal import Decimal, ROUND_DOWN, ROUND_UP

from app.risk.manager import calculate_quantity, validate_leverage, RiskError


async def _symbol_filters(client, symbol: str):
    info = await client.futures_exchange_info()
    item = next((s for s in info["symbols"] if s["symbol"] == symbol), None)
    if not item or item.get("status") != "TRADING":
        raise RiskError(f"{symbol} is not available for trading")
    filters = {f["filterType"]: f for f in item["filters"]}
    # Market orders must obey MARKET_LOT_SIZE when the exchange publishes it.
    lot = filters.get("MARKET_LOT_SIZE") or filters.get("LOT_SIZE")
    price = filters.get("PRICE_FILTER")
    if not lot or not price:
        raise RiskError("Missing exchange filters")
    notional_filter = filters.get("NOTIONAL") or filters.get("MIN_NOTIONAL")
    exchange_min_notional = 0.0
    if notional_filter:
        exchange_min_notional = float(
            notional_filter.get("minNotional", notional_filter.get("notional", 0))
        )
    return (
        float(lot["stepSize"]),
        float(lot["minQty"]),
        float(price["tickSize"]),
        exchange_min_notional,
    )


def _price_to_tick(value: float, tick: float, rounding) -> str:
    price, step = Decimal(str(value)), Decimal(str(tick))
    rounded = (price / step).to_integral_value(rounding=rounding) * step
    return format(rounded, "f")


async def _place_conditional_close(client, *, symbol: str, side: str,
                                   order_type: str, trigger_price: str):
    # Binance moved USD-M Futures conditional orders to the Algo Service.
    # python-binance's standard futures_create_order still targets /fapi/v1/order.
    return await client._request_futures_api(
        "post",
        "algoOrder",
        signed=True,
        data={
            "algoType": "CONDITIONAL",
            "symbol": symbol,
            "side": side,
            "type": order_type,
            "triggerPrice": trigger_price,
            "closePosition": "true",
            "workingType": "MARK_PRICE",
        },
    )


async def _cancel_protective_orders(client, symbol: str):
    # Conditional orders and regular orders are maintained by separate services.
    await client._request_futures_api(
        "delete", "algoOpenOrders", signed=True, data={"symbol": symbol}
    )
    await client.futures_cancel_all_open_orders(symbol=symbol)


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

    symbol = signal["symbol"]
    mark_data = await client.futures_mark_price(symbol=symbol)
    current_price = float(mark_data["markPrice"])
    signal_entry = float(signal["entry"])
    deviation = abs(current_price - signal_entry) / signal_entry
    if deviation > settings.max_entry_deviation_pct:
        raise RiskError(
            f"Signal is stale: mark price moved {deviation:.2%} from signal entry; "
            "wait for a new signal"
        )

    stop = float(signal["stop_loss"])
    target = float(signal["take_profit"])
    is_long = signal["side"] == "LONG"
    if is_long and not stop < current_price < target:
        raise RiskError("Current price has crossed the signal stop or target; refusing entry")
    if not is_long and not target < current_price < stop:
        raise RiskError("Current price has crossed the signal stop or target; refusing entry")

    balances = await client.futures_account_balance()
    usdt = next((float(x["balance"]) for x in balances if x["asset"] == "USDT"), 0.0)
    step, min_qty, tick, exchange_min_notional = await _symbol_filters(client, symbol)
    side = "BUY" if is_long else "SELL"
    exit_side = "SELL" if is_long else "BUY"
    stop_rounding = ROUND_DOWN if is_long else ROUND_UP
    target_rounding = ROUND_UP if is_long else ROUND_DOWN
    stop_price = _price_to_tick(stop, tick, stop_rounding)
    target_price = _price_to_tick(target, tick, target_rounding)
    # Size against the actual rounded stop, not the unrounded indicator value.
    effective_stop = float(stop_price)
    qty = calculate_quantity(
        equity=usdt, entry=current_price, stop=effective_stop,
        risk_fraction=settings.risk_per_trade, step_size=step,
        min_qty=min_qty,
        min_notional=max(settings.min_notional_usdt, exchange_min_notional),
    )
    if dry_run:
        return f"DRY RUN: {signal['side']} {symbol} qty={qty:g}; no orders sent."

    await client.futures_change_leverage(symbol=symbol, leverage=settings.leverage)
    entry_order = await client.futures_create_order(
        symbol=symbol, side=side, type="MARKET", quantity=qty,
        newOrderRespType="RESULT",
    )
    try:
        await _place_conditional_close(
            client, symbol=symbol, side=exit_side,
            order_type="STOP_MARKET", trigger_price=stop_price,
        )
        await _place_conditional_close(
            client, symbol=symbol, side=exit_side,
            order_type="TAKE_PROFIT_MARKET", trigger_price=target_price,
        )
    except Exception:
        # Cancel any partially installed protection before flattening, then surface
        # the failure so the operator can verify the account state manually.
        try:
            await _cancel_protective_orders(client, symbol)
        finally:
            try:
                current_positions = await client.futures_position_information(symbol=symbol)
                position_qty = sum(
                    abs(float(p.get("positionAmt", 0))) for p in current_positions
                )
                if position_qty > 0:
                    await client.futures_create_order(
                        symbol=symbol, side=exit_side, type="MARKET",
                        quantity=position_qty, reduceOnly="true",
                    )
            finally:
                raise
    return f"Orders submitted. Entry order ID: {entry_order.get('orderId')}; qty={qty:g}"
