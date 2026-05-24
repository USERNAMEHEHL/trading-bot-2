"""
AI Trading Bot — Alpaca Markets
Strategies: RSI mean-reversion, MACD momentum, moving average crossover
Paper trading by default. Set PAPER=False in config.py for live trading.
"""

import time
import logging
import threading
from datetime import datetime, timedelta
import config
from engine import TradingEngine
from logger import setup_logger

def main():
    log = setup_logger()
    log.info("=" * 55)
    log.info("  AI Trading Bot starting up")
    log.info(f"  Mode     : {'PAPER' if config.PAPER else '*** LIVE ***'}")
    log.info(f"  Strategy : {config.STRATEGY}")
    log.info(f"  Watchlist: {', '.join(config.WATCHLIST)}")
    log.info(f"  Risk/trade: {config.RISK_PER_TRADE*100:.1f}% of portfolio")
    log.info("=" * 55)

    engine = TradingEngine(log)

    try:
        while True:
            now = datetime.now()
            if engine.is_market_open():
                log.info(f"--- Cycle at {now.strftime('%H:%M:%S')} ---")
                engine.run_cycle()
            else:
                log.info(f"Market closed. Sleeping 5 min… ({now.strftime('%H:%M')})")

            time.sleep(config.POLL_INTERVAL)

    except KeyboardInterrupt:
        log.info("Bot stopped by user.")
        engine.print_summary()

if __name__ == "__main__":
    main()
