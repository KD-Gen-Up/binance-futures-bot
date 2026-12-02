# Binance Futures Semi-Automatic Bot

A Python 3.12 Telegram-controlled trading assistant for **Binance USDⓈ-M Futures Testnet**.

## Safety defaults

- Testnet is enabled by default; live trading is deliberately unsupported by this first version.
- Every trade requires an explicit Telegram confirmation.
- The bot refuses to trade if the account is in Hedge Mode, if a position is already open for the symbol, or if exchange filters/risk checks fail.
- API keys belong in `.env`; never commit them.
- This is experimental software, not a profitable-strategy guarantee. Test thoroughly before use.

## Strategy

The initial strategy combines EMA 20/50 trend, RSI 14 momentum and MACD (12, 26, 9) confirmation on closed candles:
- LONG: EMA20 > EMA50, RSI in the configured bullish band, MACD above signal and histogram positive.
- SHORT: inverse conditions.
- Stop loss is based on ATR; take profit is a configurable risk/reward multiple.

## Setup

1. Create a Binance Futures Testnet account and API key. Enable Futures permissions only.
2. Create a Telegram bot with BotFather and obtain your Telegram numeric user ID.
3. Copy `.env.example` to `.env` and fill in the values.
4. Install Python 3.12 and dependencies:

```bash
python -m venv .venv
# Windows: .venv\\Scripts\\activate
# Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
```

5. Run tests: `pytest`
6. Start: `python -m app.main`

The bot starts in dry-run mode unless `TRADING_ENABLED=true`. Even then, it uses Testnet and waits for Telegram approval.

## Telegram commands

- `/status` — configuration and runtime status
- `/pause` — stop scanning and execution
- `/resume` — resume scanning
- `/help` — command list

When a signal appears, use the inline **Confirm** button to submit the market entry and protective stop-loss/take-profit orders, or **Reject** to discard it. Only the configured Telegram user ID can control the bot.

## Configuration

See `.env.example`. Start with a single liquid symbol (for example BTCUSDT), 15m candles, low risk per trade and `TRADING_ENABLED=false`. Enable Testnet order placement only after reviewing the code and validating your API permissions.

## Architecture

- `app/exchange`: Binance Testnet client and market data
- `app/strategy`: indicators and signal rules
- `app/risk`: sizing, exchange filters and risk limits
- `app/execution`: order placement and protective exits
- `app/notifications`: Telegram approval workflow
- `app/storage`: SQLite persistence for pending/processed signals

## Binance conditional-order API note

USDⓈ-M Futures conditional orders (including Stop Loss and Take Profit) are sent through Binance's Algo Service endpoint `/fapi/v1/algoOrder` with `triggerPrice`. The legacy `/fapi/v1/order` route for these order types is no longer supported after the December 9, 2025 migration. See the [official Binance Futures API documentation](https://developers.binance.com/docs/derivatives/usds-margined-futures/trade/rest-api/New-Algo-Order).

## Limitations

This starter implementation does not guarantee fills, stop execution, profitability or uninterrupted connectivity. Market gaps, slippage, exchange outages and API changes can cause losses even on live markets. Keep the bot on Testnet and monitor it during testing.
