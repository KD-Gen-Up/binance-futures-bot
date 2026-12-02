from decimal import Decimal, ROUND_DOWN


class RiskError(ValueError):
    pass


def floor_to_step(value: float, step: float) -> float:
    if step <= 0:
        raise RiskError("Invalid exchange quantity step")
    v, s = Decimal(str(value)), Decimal(str(step))
    return float((v / s).to_integral_value(rounding=ROUND_DOWN) * s)


def calculate_quantity(
    equity: float, entry: float, stop: float, risk_fraction: float,
    step_size: float, min_qty: float, min_notional: float,
) -> float:
    if equity <= 0 or entry <= 0 or stop <= 0 or entry == stop:
        raise RiskError("Invalid equity or price inputs")
    risk_budget = equity * risk_fraction
    raw_qty = risk_budget / abs(entry - stop)
    qty = floor_to_step(raw_qty, step_size)
    if qty < min_qty:
        raise RiskError(f"Calculated quantity {qty} is below exchange minimum {min_qty}")
    if qty * entry < min_notional:
        raise RiskError(f"Order notional {qty * entry:.4f} is below minimum {min_notional}")
    if qty * abs(entry - stop) > risk_budget * 1.000001:
        raise RiskError("Rounded quantity exceeds risk budget")
    return qty


def validate_leverage(leverage: int, maximum: int) -> None:
    if leverage < 1 or leverage > maximum:
        raise RiskError(f"Leverage must be between 1 and {maximum}")
