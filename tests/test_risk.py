import pytest

from app.risk.manager import RiskError, calculate_quantity, floor_to_step, validate_leverage


def test_floor_to_step():
    assert floor_to_step(1.239, 0.01) == pytest.approx(1.23)


def test_quantity_respects_risk_budget():
    qty = calculate_quantity(1000, 100, 95, 0.01, 0.001, 0.001, 5)
    assert qty == pytest.approx(2.0)
    assert qty * 5 <= 10


def test_rejects_too_small_quantity():
    with pytest.raises(RiskError):
        calculate_quantity(10, 100, 99, 0.001, 1, 1, 10)


def test_leverage_cap():
    with pytest.raises(RiskError):
        validate_leverage(5, 3)
