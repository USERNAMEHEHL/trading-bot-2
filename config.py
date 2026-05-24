"""
Configuration — edit this file before running the bot.

Get your Alpaca keys at: https://alpaca.markets (free account)
Paper trading is safe — uses fake money but real market data.
"""

# ── Alpaca API keys ──────────────────────────────────────────
ALPACA_API_KEY    = "YOUR_ALPACA_API_KEY"
ALPACA_SECRET_KEY = "YOUR_ALPACA_SECRET_KEY"
PAPER = True  # True = paper trading (safe). False = real money!

# ── Strategy ─────────────────────────────────────────────────
# Options: "RSI" | "MACD" | "MA_CROSS" | "COMBINED"
# COMBINED runs all three and only trades when 2+ agree (most conservative)
STRATEGY = "COMBINED"

# ── Watchlist ─────────────────────────────────────────────────
WATCHLIST = [
    "AAPL", "MSFT", "NVDA", "GOOGL", "AMZN",
    "META", "TSLA", "SPY", "QQQ", "AMD",
]

# ── Risk management ───────────────────────────────────────────
RISK_PER_TRADE   = 0.05   # Max 5% of portfolio per trade
MAX_POSITIONS    = 6      # Max open positions at once
STOP_LOSS_PCT    = 0.04   # Cut losses at -4%
TAKE_PROFIT_PCT  = 0.08   # Take profit at +8%
MAX_DAILY_LOSS   = 0.03   # Stop trading if down 3% on the day

# ── Strategy parameters ───────────────────────────────────────
RSI_PERIOD       = 14
RSI_OVERSOLD     = 32     # Buy signal below this
RSI_OVERBOUGHT   = 68     # Sell signal above this

MACD_FAST        = 12
MACD_SLOW        = 26
MACD_SIGNAL      = 9

MA_SHORT         = 20     # Fast moving average
MA_LONG          = 50     # Slow moving average

# ── Timing ────────────────────────────────────────────────────
POLL_INTERVAL    = 60     # Seconds between scans (60 = every minute)
LOOKBACK_DAYS    = 60     # Days of history to pull for indicators
