"""
Backtest any strategy on historical data before running it live.
Usage: python backtest.py
"""

import pandas as pd
import numpy as np
from datetime import datetime, timedelta, timezone
import alpaca_trade_api as tradeapi
import config
from engine import TradingEngine
import logging

logging.basicConfig(level=logging.WARNING)
log = logging.getLogger("backtest")


class Backtester:
    def __init__(self):
        base = "https://paper-api.alpaca.markets"
        self.api = tradeapi.REST(
            config.ALPACA_API_KEY,
            config.ALPACA_SECRET_KEY,
            base_url=base,
            api_version="v2",
        )
        self.engine = TradingEngine(log)

    def get_history(self, symbol, days=365):
        end = datetime.now(timezone.utc)
        start = end - timedelta(days=days)
        try:
            bars = self.api.get_bars(
                symbol,
                tradeapi.rest.TimeFrame.Day,
                start=start.strftime("%Y-%m-%d"),
                end=end.strftime("%Y-%m-%d"),
                adjustment="raw",
            ).df
            return bars if not bars.empty else None
        except Exception as e:
            print(f"  {symbol}: {e}")
            return None

    def run(self, symbols=None, days=365, starting_cash=10000):
        symbols = symbols or config.WATCHLIST
        print(f"\n{'='*55}")
        print(f"  Backtest — {config.STRATEGY} strategy")
        print(f"  Period  : last {days} days")
        print(f"  Capital : ${starting_cash:,.2f}")
        print(f"  Symbols : {', '.join(symbols)}")
        print(f"{'='*55}")

        all_results = []

        for symbol in symbols:
            bars = self.get_history(symbol, days)
            if bars is None or len(bars) < config.MA_LONG + 10:
                print(f"  {symbol}: not enough data, skipping")
                continue

            cash = starting_cash / len(symbols)
            shares = 0
            entry_price = 0
            trades = []

            closes = bars["close"]

            for i in range(config.MA_LONG + 5, len(bars)):
                window = closes.iloc[:i]
                sig, reasons = self.engine.get_signal(symbol, bars.iloc[:i])
                price = closes.iloc[i]

                if sig == "BUY" and shares == 0 and cash > price:
                    shares = int(cash * config.RISK_PER_TRADE / price)
                    if shares < 1:
                        shares = int(cash / price)
                    cost = shares * price
                    if cost <= cash:
                        cash -= cost
                        entry_price = price
                        trades.append({"type": "BUY", "price": price, "shares": shares, "date": bars.index[i]})

                elif sig == "SELL" and shares > 0:
                    proceeds = shares * price
                    pnl = (price - entry_price) * shares
                    cash += proceeds
                    trades.append({"type": "SELL", "price": price, "shares": shares, "pnl": pnl, "date": bars.index[i]})
                    shares = 0

                # Stop loss / take profit
                if shares > 0 and entry_price > 0:
                    pct = (price - entry_price) / entry_price
                    if pct <= -config.STOP_LOSS_PCT or pct >= config.TAKE_PROFIT_PCT:
                        proceeds = shares * price
                        pnl = (price - entry_price) * shares
                        cash += proceeds
                        tag = "STOP-LOSS" if pct < 0 else "TAKE-PROFIT"
                        trades.append({"type": tag, "price": price, "shares": shares, "pnl": pnl, "date": bars.index[i]})
                        shares = 0

            # Close any open position at end
            if shares > 0:
                final_price = closes.iloc[-1]
                cash += shares * final_price
                trades.append({"type": "CLOSE", "price": final_price, "shares": shares,
                                "pnl": (final_price - entry_price) * shares, "date": bars.index[-1]})

            start_val = starting_cash / len(symbols)
            pnl_total = cash - start_val
            pct = pnl_total / start_val * 100

            sell_trades = [t for t in trades if t["type"] in ("SELL", "STOP-LOSS", "TAKE-PROFIT", "CLOSE")]
            wins = sum(1 for t in sell_trades if t.get("pnl", 0) > 0)
            win_rate = (wins / len(sell_trades) * 100) if sell_trades else 0

            bh_return = (closes.iloc[-1] - closes.iloc[config.MA_LONG]) / closes.iloc[config.MA_LONG] * 100

            result = {
                "symbol": symbol,
                "trades": len(sell_trades),
                "wins": wins,
                "win_rate": win_rate,
                "pnl": pnl_total,
                "pnl_pct": pct,
                "buy_hold_pct": bh_return,
                "alpha": pct - bh_return,
            }
            all_results.append(result)

            sign = "+" if pnl_total >= 0 else ""
            print(f"\n  {symbol}")
            print(f"    Trades     : {len(sell_trades)} | Win rate: {win_rate:.0f}%")
            print(f"    P&L        : {sign}${pnl_total:.2f} ({sign}{pct:.1f}%)")
            print(f"    Buy & hold : {'+' if bh_return>=0 else ''}{bh_return:.1f}%")
            print(f"    Alpha      : {'+' if result['alpha']>=0 else ''}{result['alpha']:.1f}%")

        if all_results:
            total_pnl = sum(r["pnl"] for r in all_results)
            avg_wr = np.mean([r["win_rate"] for r in all_results])
            avg_alpha = np.mean([r["alpha"] for r in all_results])
            print(f"\n{'='*55}")
            print(f"  TOTAL P&L  : {'+'if total_pnl>=0 else ''}${total_pnl:.2f} across all symbols")
            print(f"  Avg win rate: {avg_wr:.0f}%")
            print(f"  Avg alpha   : {'+'if avg_alpha>=0 else ''}{avg_alpha:.1f}% vs buy-and-hold")
            print(f"{'='*55}\n")


if __name__ == "__main__":
    bt = Backtester()
    bt.run(days=365, starting_cash=10000)
