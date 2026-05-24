# AI Trading Bot

Automated stock trading bot using Alpaca Markets. Runs three strategies simultaneously and only trades when multiple signals agree.

## Quick start

### 1. Get a free Alpaca account
Go to https://alpaca.markets → sign up → go to Paper Trading → copy your API Key and Secret Key.

### 2. Install dependencies
```bash
pip install -r requirements.txt
```

### 3. Add your keys to config.py
```python
ALPACA_API_KEY    = "PKxxxxxxxxxxxxxxxx"
ALPACA_SECRET_KEY = "xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx"
PAPER = True  # keep True until you're confident it works
```

### 4. Backtest first (recommended)
```bash
python backtest.py
```
This runs the strategy against the last year of real data and shows P&L, win rate, and alpha vs buy-and-hold. No money involved.

### 5. Run the bot (paper trading)
```bash
python bot.py
```

The bot will:
- Scan your watchlist every 60 seconds during market hours (9:30am–4pm ET)
- Only trade when 2 of 3 strategies agree (COMBINED mode)
- Auto-apply stop-loss (-4%) and take-profit (+8%) on every position
- Stop buying if daily drawdown exceeds 3%
- Log everything to `logs/bot_YYYYMMDD.log`

### 6. Go live (when you're ready)
Set `PAPER = False` in config.py. Real money will be used. Start small.

---

## Strategies

| Strategy | Signal | Description |
|----------|--------|-------------|
| RSI | BUY when RSI crosses up from <32, SELL when crosses down from >68 | Mean reversion |
| MACD | BUY on bullish histogram crossover, SELL on bearish | Momentum |
| MA Cross | BUY on golden cross (20/50 MA), SELL on death cross | Trend following |
| **COMBINED** | **BUY/SELL when 2+ strategies agree** | **Most conservative** |

## Risk controls

- Max 5% of portfolio per trade
- Max 6 open positions at once
- Stop-loss at -4% per position
- Take-profit at +8% per position
- Daily loss limit at -3% (stops buying for the day)

All of these are configurable in `config.py`.

## Files

```
bot.py          — entry point, run this
config.py       — all settings (edit this)
engine.py       — trading logic, indicators, order execution
backtest.py     — historical backtesting
logger.py       — logging setup
logs/           — daily log files created automatically
```

## Disclaimer

This bot is for educational purposes. Past performance does not guarantee future results. Never trade money you cannot afford to lose. Start with paper trading.
