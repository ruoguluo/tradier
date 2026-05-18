#!/usr/bin/env python3
"""
Backtest NR4 strategy with $10,000 starting capital
"""

import pandas as pd
import numpy as np
from pathlib import Path
import sys
from datetime import datetime
from dataclasses import dataclass
from typing import Optional, List, Dict

# Add src to path
sys.path.insert(0, str(Path(__file__).parent / "src" / "tradier"))

from strategies import is_nr4_bar, nr4_strategy
from trading_engine import OrderSide


@dataclass
class Trade:
    """Record of a single trade"""
    entry_time: datetime
    exit_time: Optional[datetime]
    side: OrderSide
    entry_price: float
    exit_price: Optional[float]
    shares: int
    pnl: Optional[float]
    status: str  # 'open', 'closed'


class Backtester:
    """Simple backtester for NR4 strategy"""
    
    def __init__(self, initial_capital: float = 10000.0, position_size_pct: float = 0.95):
        self.initial_capital = initial_capital
        self.position_size_pct = position_size_pct
        self.cash = initial_capital
        self.position = 0  # Number of shares
        self.trades: List[Trade] = []
        self.equity_curve: List[Dict] = []
        
    def calculate_position_size(self, price: float) -> int:
        """Calculate number of shares to buy based on available cash"""
        max_position_value = self.cash * self.position_size_pct
        shares = int(max_position_value / price)
        return max(0, shares)
    
    def enter_position(self, timestamp: datetime, side: OrderSide, price: float):
        """Enter a new position"""
        if side == OrderSide.BUY:
            shares = self.calculate_position_size(price)
            if shares > 0:
                cost = shares * price
                self.cash -= cost
                self.position = shares
                
                trade = Trade(
                    entry_time=timestamp,
                    exit_time=None,
                    side=side,
                    entry_price=price,
                    exit_price=None,
                    shares=shares,
                    pnl=None,
                    status='open'
                )
                self.trades.append(trade)
                return True
        return False
    
    def exit_position(self, timestamp: datetime, price: float):
        """Exit current position"""
        if self.position != 0 and self.trades:
            current_trade = self.trades[-1]
            if current_trade.status == 'open':
                # Calculate P&L
                if current_trade.side == OrderSide.BUY:
                    pnl = (price - current_trade.entry_price) * current_trade.shares
                else:
                    pnl = (current_trade.entry_price - price) * current_trade.shares
                
                # Update cash
                self.cash += self.position * price
                
                # Close trade
                current_trade.exit_time = timestamp
                current_trade.exit_price = price
                current_trade.pnl = pnl
                current_trade.status = 'closed'
                
                self.position = 0
                return pnl
        return 0.0
    
    def get_equity(self, current_price: float) -> float:
        """Calculate total equity"""
        return self.cash + (self.position * current_price)
    
    def run_backtest(self, df: pd.DataFrame, config: dict):
        """Run backtest on historical data"""
        print(f"\nStarting backtest with ${self.initial_capital:,.2f}")
        print("=" * 60)
        
        window_size = 20
        
        for i in range(window_size, len(df)):
            window = df.iloc[i-window_size:i]
            current_bar = df.iloc[i]
            timestamp = df.index[i]
            current_price = current_bar['close']
            
            # Get signal
            signal = nr4_strategy(window, config, "MARA")
            
            # Record equity
            equity = self.get_equity(current_price)
            self.equity_curve.append({
                'timestamp': timestamp,
                'equity': equity,
                'cash': self.cash,
                'position': self.position,
                'price': current_price
            })
            
            if signal:
                side, strength = signal
                
                # If we have a position, check if we should exit
                if self.position > 0:
                    current_trade = self.trades[-1]
                    
                    # Exit on opposite signal
                    if (current_trade.side == OrderSide.BUY and side == OrderSide.SELL) or \
                       (current_trade.side == OrderSide.SELL and side == OrderSide.BUY):
                        pnl = self.exit_position(timestamp, current_price)
                        if pnl != 0:
                            print(f"  EXIT: {timestamp} @ ${current_price:.2f} | P&L: ${pnl:+.2f}")
                
                # Enter new position if flat
                if self.position == 0:
                    if self.enter_position(timestamp, side, current_price):
                        trade = self.trades[-1]
                        print(f"ENTER: {timestamp} {side.value.upper()} {trade.shares} shares @ ${current_price:.2f}")
        
        # Close any remaining position at the end
        if self.position > 0:
            final_price = df['close'].iloc[-1]
            final_time = df.index[-1]
            pnl = self.exit_position(final_time, final_price)
            print(f"  EXIT (EOD): {final_time} @ ${final_price:.2f} | P&L: ${pnl:+.2f}")
    
    def report(self):
        """Generate performance report"""
        print("\n" + "=" * 60)
        print("BACKTEST RESULTS")
        print("=" * 60)
        
        closed_trades = [t for t in self.trades if t.status == 'closed']
        
        if not closed_trades:
            print("No completed trades")
            return
        
        # Calculate metrics
        total_pnl = sum(t.pnl for t in closed_trades)
        winning_trades = [t for t in closed_trades if t.pnl > 0]
        losing_trades = [t for t in closed_trades if t.pnl <= 0]
        
        win_rate = len(winning_trades) / len(closed_trades) * 100
        avg_win = np.mean([t.pnl for t in winning_trades]) if winning_trades else 0
        avg_loss = np.mean([t.pnl for t in losing_trades]) if losing_trades else 0
        
        final_equity = self.equity_curve[-1]['equity'] if self.equity_curve else self.initial_capital
        total_return = (final_equity - self.initial_capital) / self.initial_capital * 100
        
        # Find max drawdown
        equity_values = [e['equity'] for e in self.equity_curve]
        peak = equity_values[0]
        max_dd = 0
        for equity in equity_values:
            if equity > peak:
                peak = equity
            dd = (peak - equity) / peak * 100
            max_dd = max(max_dd, dd)
        
        print(f"\nPerformance Metrics:")
        print(f"  Initial Capital:    ${self.initial_capital:,.2f}")
        print(f"  Final Equity:       ${final_equity:,.2f}")
        print(f"  Total Return:       {total_return:+.2f}%")
        print(f"  Total P&L:          ${total_pnl:+.2f}")
        print(f"  Max Drawdown:       {max_dd:.2f}%")
        
        print(f"\nTrade Statistics:")
        print(f"  Total Trades:       {len(closed_trades)}")
        print(f"  Winning Trades:     {len(winning_trades)} ({win_rate:.1f}%)")
        print(f"  Losing Trades:      {len(losing_trades)} ({100-win_rate:.1f}%)")
        print(f"  Avg Win:            ${avg_win:+.2f}")
        print(f"  Avg Loss:           ${avg_loss:+.2f}")
        
        # Show best and worst trades
        if closed_trades:
            best_trade = max(closed_trades, key=lambda t: t.pnl)
            worst_trade = min(closed_trades, key=lambda t: t.pnl)
            
            print(f"\nBest Trade:")
            print(f"  Entry: {best_trade.entry_time} @ ${best_trade.entry_price:.2f}")
            print(f"  Exit:  {best_trade.exit_time} @ ${best_trade.exit_price:.2f}")
            print(f"  P&L:   ${best_trade.pnl:+.2f}")
            
            print(f"\nWorst Trade:")
            print(f"  Entry: {worst_trade.entry_time} @ ${worst_trade.entry_price:.2f}")
            print(f"  Exit:  {worst_trade.exit_time} @ ${worst_trade.exit_price:.2f}")
            print(f"  P&L:   ${worst_trade.pnl:+.2f}")


def load_mara_data():
    """Load MARA 5min data from CSV"""
    data_path = Path(__file__).parent / "data" / "mara_5min_last2weeks.csv"
    df = pd.read_csv(data_path)
    
    # Combine Date and Time into datetime index
    df['datetime'] = pd.to_datetime(df['Date'] + ' ' + df['Time'])
    df.set_index('datetime', inplace=True)
    
    return df


if __name__ == "__main__":
    try:
        # Load data
        df = load_mara_data()
        print(f"Loaded {len(df)} rows of MARA data")
        print(f"Date range: {df.index[0]} to {df.index[-1]}")
        
        # Config
        config = {
            'nr4_lookback': 4,
            'nr4_breakout_buffer': 0.0,
            'nr4_signal_strength': 0.8
        }
        
        # Run backtest
        backtester = Backtester(initial_capital=10000.0, position_size_pct=0.95)
        backtester.run_backtest(df, config)
        backtester.report()
        
    except Exception as e:
        print(f"\n❌ Backtest failed: {e}")
        import traceback
        traceback.print_exc()
