from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    binance_api_key: str = ""
    binance_api_secret: str = ""
    binance_testnet: bool = True
    telegram_bot_token: str = ""
    telegram_allowed_user_id: int = 0

    trading_enabled: bool = False
    dry_run: bool = True
    database_path: str = "data/bot.sqlite3"
    log_level: str = "INFO"

    symbols: str = "BTCUSDT"
    interval: str = "15m"
    candle_limit: int = Field(default=250, ge=100, le=1000)
    scan_interval_seconds: int = Field(default=30, ge=10, le=3600)

    ema_fast: int = Field(default=20, ge=2)
    ema_slow: int = Field(default=50, ge=3)
    rsi_period: int = Field(default=14, ge=2)
    rsi_long_min: float = 50
    rsi_long_max: float = 70
    rsi_short_min: float = 30
    rsi_short_max: float = 50
    atr_period: int = Field(default=14, ge=2)
    atr_stop_multiplier: float = Field(default=1.5, gt=0)
    take_profit_r_multiple: float = Field(default=2.0, gt=0)

    risk_per_trade: float = Field(default=0.005, gt=0, le=0.02)
    max_leverage: int = Field(default=3, ge=1, le=20)
    leverage: int = Field(default=2, ge=1, le=20)
    max_open_positions: int = Field(default=1, ge=1, le=5)
    min_notional_usdt: float = Field(default=10, gt=0)
    max_entry_deviation_pct: float = Field(default=0.005, gt=0, le=0.05)

    @field_validator("symbols")
    @classmethod
    def normalize_symbols(cls, value: str) -> str:
        items = [item.strip().upper() for item in value.split(",") if item.strip()]
        if not items:
            raise ValueError("At least one symbol is required")
        return ",".join(items)

    def symbol_list(self) -> list[str]:
        return self.symbols.split(",")

    def validate_safety(self) -> None:
        if not self.binance_testnet:
            raise ValueError("Live Binance endpoints are disabled in this release. Set BINANCE_TESTNET=true.")
        if self.leverage > self.max_leverage:
            raise ValueError("LEVERAGE cannot exceed MAX_LEVERAGE")
        if self.trading_enabled and self.dry_run:
            # This combination is safe: signals can be approved but no orders are sent.
            return
        if self.trading_enabled and not self.binance_testnet:
            raise ValueError("Order placement is allowed only on Testnet")


@lru_cache
def get_settings() -> Settings:
    settings = Settings()
    settings.validate_safety()
    return settings
