"""
Trading engine: fetches data, computes signals, manages orders & risk.
"""

import time
from datetime import datetime, timedelta, timezone
import pandas as pd
import numpy as np
import alpaca_trade_api as tradeapi
import config


class TradingEngine:
    def __init__(self, log):
        self.log = log
        base = (
            "https://paper-api.alpaca.markets"
            if config.PAPER
            else "https://api.alpaca.markets"
        )
        self.api = tradeapi.REST(
            config.ALPACA_API_KEY,
            config.ALPACA_SECRET_KEY,
            base_url=base,
            api_version="v2",
        )
        self.daily_start_equity = None
        self.trades_today = 0
        self._verify_connection()

    def _verify_connection(self):
        try:
            acct = self.api.get_account()
            eq = float(acct.equity)
            self.daily_start_equity = eq
            self.log.info(f"Connected. Equity: ${eq:,.2f} | Buying power: ${float(acct.buying_power):,.2f}")
        except Exception as e:
            self.log.error(f"Connection failed: {e}")
            raise

    # ── Market hours ─────────────────────────────────────────

    def is_market_open(self):
        try:
            clock = self.api.get_clock()
            return clock.is_open
        except:
            return False

    # ── Data ──────────────────────────────────────────────────

    def get_bars(self, symbol):
        end = datetime.now(timezone.utc)
        start = end - timedelta(days=config.LOOKBACK_DAYS)
        try:
            bars = self.api.get_bars(
                symbol,
                tradeapi.rest.TimeFrame.Day,
                start=start.strftime("%Y-%m-%d"),
                end=end.strftime("%Y-%m-%d"),
                adjustment="raw",
            ).df
            if bars.empty or len(bars) < config.MA_LONG + 5:
                return None
            return bars
        except Exception as e:
            self.log.warning(f"  {symbol}: data error — {e}")
            return None

    def get_current_price(self, symbol):
        try:
            trade = self.api.get_latest_trade(symbol)
            return float(trade.price)
        except:
            return None

    # ── Indicators ────────────────────────────────────────────

    def calc_rsi(self, closes, period=None):
        period = period or config.RSI_PERIOD
        delta = closes.diff()
        gain = delta.clip(lower=0).rolling(period).mean()
        loss = (-delta.clip(upper=0)).rolling(period).mean()
        rs = gain / loss.replace(0, np.nan)
        return 100 - (100 / (1 + rs))

    def calc_macd(self, closes):
        ema_fast = closes.ewm(span=config.MACD_FAST, adjust=False).mean()
        ema_slow = closes.ewm(span=config.MACD_SLOW, adjust=False).mean()
        macd = ema_fast - ema_slow
        signal = macd.ewm(span=config.MACD_SIGNAL, adjust=False).mean()
        hist = macd - signal
        return macd, signal, hist

    def calc_ma(self, closes):
        return (
            closes.rolling(config.MA_SHORT).mean(),
            closes.rolling(config.MA_LONG).mean(),
        )

    # ── Signal logic ──────────────────────────────────────────

    def rsi_signal(self, closes):
        rsi = self.calc_rsi(closes)
        r = rsi.iloc[-1]
        r_prev = rsi.iloc[-2]
        if r_prev < config.RSI_OVERSOLD and r >= config.RSI_OVERSOLD:
            return "BUY", f"RSI crossed up from oversold ({r:.1f})"
        if r_prev > config.RSI_OVERBOUGHT and r <= config.RSI_OVERBOUGHT:
            return "SELL", f"RSI crossed down from overbought ({r:.1f})"
        return None, f"RSI neutral ({r:.1f})"

    def macd_signal(self, closes):
        macd, signal, hist = self.calc_macd(closes)
        prev, curr = hist.iloc[-2], hist.iloc[-1]
        if prev < 0 and curr > 0:
            return "BUY", f"MACD bullish crossover (hist={curr:.3f})"
        if prev > 0 and curr < 0:
            return "SELL", f"MACD bearish crossover (hist={curr:.3f})"
        return None, f"MACD neutral (hist={curr:.3f})"

    def ma_cross_signal(self, closes):
        short_ma, long_ma = self.calc_ma(closes)
        s_curr, s_prev = short_ma.iloc[-1], short_ma.iloc[-2]
        l_curr, l_prev = long_ma.iloc[-1], long_ma.iloc[-2]
        if s_prev < l_prev and s_curr > l_curr:
            return "BUY", f"Golden cross (MA{config.MA_SHORT} crossed MA{config.MA_LONG})"
        if s_prev > l_prev and s_curr < l_curr:
            return "SELL", f"Death cross (MA{config.MA_SHORT} crossed MA{config.MA_LONG})"
        return None, f"MA neutral (short={s_curr:.2f}, long={l_curr:.2f})"

    def get_signal(self, symbol, bars):
        closes = bars["close"]
        strategy = config.STRATEGY

        if strategy == "RSI":
            sig, reason = self.rsi_signal(closes)
            return sig, [reason]
        elif strategy == "MACD":
            sig, reason = self.macd_signal(closes)
            return sig, [reason]
        elif strategy == "MA_CROSS":
            sig, reason = self.ma_cross_signal(closes)
            return sig, [reason]
        else:  # COMBINED — need 2 of 3 to agree
            signals = []
            reasons = []
            for fn in [self.rsi_signal, self.macd_signal, self.ma_cross_signal]:
                s, r = fn(closes)
                signals.append(s)
                reasons.append(r)
            buys = signals.count("BUY")
            sells = signals.count("SELL")
            if buys >= 2:
                return "BUY", reasons
            if sells >= 2:
                return "SELL", reasons
            return None, reasons

    # ── Portfolio state ───────────────────────────────────────

    def get_positions(self):
        try:
            return {p.symbol: p for p in self.api.list_positions()}
        except:
            return {}

    def get_equity(self):
        try:
            return float(self.api.get_account().equity)
        except:
            return 0

    def get_buying_power(self):
        try:
            return float(self.api.get_account().buying_power)
        except:
            return 0

    # ── Risk checks ───────────────────────────────────────────

    def daily_loss_breached(self):
        if not self.daily_start_equity:
            return False
        eq = self.get_equity()
        loss_pct = (self.daily_start_equity - eq) / self.daily_start_equity
        if loss_pct >= config.MAX_DAILY_LOSS:
            self.log.warning(f"  Daily loss limit hit ({loss_pct*100:.2f}%). No more buys today.")
            return True
        return False

    def check_stop_loss_take_profit(self, positions):
        for sym, pos in positions.items():
            cost = float(pos.avg_entry_price)
            price = float(pos.current_price)
            pct = (price - cost) / cost

            if pct <= -config.STOP_LOSS_PCT:
                self.log.info(f"  STOP-LOSS {sym}: {pct*100:.2f}% → closing")
                self._close_position(sym, pos, "stop-loss")
            elif pct >= config.TAKE_PROFIT_PCT:
                self.log.info(f"  TAKE-PROFIT {sym}: {pct*100:.2f}% → closing")
                self._close_position(sym, pos, "take-profit")

    def _close_position(self, sym, pos, reason):
        try:
            qty = int(float(pos.qty))
            if qty < 1:
                return
            self.api.submit_order(
                symbol=sym,
                qty=qty,
                side="sell",
                type="market",
                time_in_force="day",
            )
            self.log.info(f"  → Closed {qty} shares of {sym} ({reason})")
        except Exception as e:
            self.log.error(f"  Close {sym} failed: {e}")

    # ── Order execution ───────────────────────────────────────

    def calc_qty(self, price):
        equity = self.get_equity()
        bp = self.get_buying_power()
        alloc = equity * config.RISK_PER_TRADE
        affordable = min(alloc, bp * 0.95)
        qty = int(affordable / price)
        return max(qty, 1)

    def buy(self, symbol, price, reasons):
        qty = self.calc_qty(price)
        cost = qty * price
        self.log.info(f"  BUY  {symbol}: {qty} shares @ ~${price:.2f} (${cost:.2f})")
        for r in reasons:
            self.log.info(f"       {r}")
        try:
            self.api.submit_order(
                symbol=symbol,
                qty=qty,
                side="buy",
                type="market",
                time_in_force="day",
            )
            self.trades_today += 1
        except Exception as e:
            self.log.error(f"  Buy {symbol} failed: {e}")

    def sell(self, symbol, pos, reasons):
        qty = int(float(pos.qty))
        if qty < 1:
            return
        price = float(pos.current_price)
        cost = float(pos.avg_entry_price)
        pnl = (price - cost) * qty
        self.log.info(f"  SELL {symbol}: {qty} shares @ ~${price:.2f} | P&L ${pnl:+.2f}")
        for r in reasons:
            self.log.info(f"       {r}")
        try:
            self.api.submit_order(
                symbol=symbol,
                qty=qty,
                side="sell",
                type="market",
                time_in_force="day",
            )
            self.trades_today += 1
        except Exception as e:
            self.log.error(f"  Sell {symbol} failed: {e}")

    # ── Main cycle ────────────────────────────────────────────

    def run_cycle(self):
        positions = self.get_positions()
        equity = self.get_equity()
        self.log.info(f"  Equity: ${equity:,.2f} | Positions: {len(positions)}/{config.MAX_POSITIONS} | Trades today: {self.trades_today}")

        # Check stop-loss / take-profit on existing positions
        if positions:
            self.check_stop_loss_take_profit(positions)
            positions = self.get_positions()

        daily_loss_hit = self.daily_loss_breached()

        for symbol in config.WATCHLIST:
            bars = self.get_bars(symbol)
            if bars is None:
                continue

            signal, reasons = self.get_signal(symbol, bars)

            if signal == "BUY":
                if symbol in positions:
                    self.log.info(f"  {symbol}: BUY signal — already held, skipping")
                elif len(positions) >= config.MAX_POSITIONS:
                    self.log.info(f"  {symbol}: BUY signal — max positions reached")
                elif daily_loss_hit:
                    self.log.info(f"  {symbol}: BUY signal — daily loss limit active")
                else:
                    price = self.get_current_price(symbol)
                    if price:
                        self.buy(symbol, price, reasons)
                        positions = self.get_positions()

            elif signal == "SELL" and symbol in positions:
                self.sell(symbol, positions[symbol], reasons)
                positions = self.get_positions()

            else:
                if signal is None:
                    self.log.info(f"  {symbol}: no signal | {reasons[0] if isinstance(reasons, list) else reasons}")

            time.sleep(0.3)  # gentle rate limiting

    # ── Summary ───────────────────────────────────────────────

    def print_summary(self):
        equity = self.get_equity()
        start = self.daily_start_equity or equity
        pnl = equity - start
        pct = (pnl / start * 100) if start else 0
        self.log.info("=" * 55)
        self.log.info("  Session summary")
        self.log.info(f"  Starting equity : ${start:,.2f}")
        self.log.info(f"  Ending equity   : ${equity:,.2f}")
        self.log.info(f"  Session P&L     : ${pnl:+,.2f} ({pct:+.2f}%)")
        self.log.info(f"  Trades executed : {self.trades_today}")
        self.log.info("=" * 55)
