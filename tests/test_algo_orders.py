from unittest.mock import AsyncMock

import pytest

from app.execution.orders import _place_conditional_close, _price_to_tick
from decimal import ROUND_DOWN, ROUND_UP


@pytest.mark.asyncio
async def test_conditional_close_uses_algo_endpoint_and_trigger_price():
    client = type("FakeClient", (), {})()
    client._request_futures_api = AsyncMock(return_value={"algoId": 123})

    result = await _place_conditional_close(
        client,
        symbol="BTCUSDT",
        side="SELL",
        order_type="STOP_MARKET",
        trigger_price="62000.0",
    )

    assert result == {"algoId": 123}
    client._request_futures_api.assert_awaited_once_with(
        "post",
        "algoOrder",
        signed=True,
        data={
            "algoType": "CONDITIONAL",
            "symbol": "BTCUSDT",
            "side": "SELL",
            "type": "STOP_MARKET",
            "triggerPrice": "62000.0",
            "closePosition": "true",
            "workingType": "MARK_PRICE",
        },
    )


def test_price_rounding_respects_tick_direction():
    assert _price_to_tick(100.019, 0.01, ROUND_DOWN) == "100.01"
    assert _price_to_tick(100.011, 0.01, ROUND_UP) == "100.02"
