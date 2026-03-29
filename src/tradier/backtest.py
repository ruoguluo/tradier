"""
Backtesting Module for Trading Strategies
Test strategies on historical data before going live
"""

import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, List, Optional, Callable
from dataclasses import dataclass
import json

@dataclass
class BacktestTrade:
    timestamp: datetime
    symbol: str
    side: str
    quantity: int
    price: float
    pnl: Optional[float] = None
    
@dataclass
class BacktestResult:
    symbol: str
    strategy_name: str
    start_date: datetime
    end_date: datetime
    initial_capital: float
    final_capital: float
    total_return: float
    total_trades: int
    winning_trades: int
    losing_trades: int
    win_rate: float
    avg_win: float
    avg_loss: float
    profit_factor: float
    max_drawdown: float
    sharpe_ratio: float
    trades: List[BacktestTrade]
    equity_curve: List[Dict]

def run_backtest(df: pd.DataFrame, 
                 strategy: Callable,
                 config: dict,
                 symbol: str,
                 initial_capital: float = 100000,
                 commission: float = 0.001,  # 0.1% per trade
                 slippage: float = 0.0005) -> BacktestResult:
    """
    Run a backtest on historical data
    
    Args:
        df: DataFrame with OHLCV data
        strategy: Strategy function
        config: Strategy configuration
        symbol: Trading symbol
        initial_capital: Starting capital
        commission: Commission per trade (as decimal)
        slippage: Slippage per trade (as decimal)
    
    Returns:
        BacktestResult with performance metrics
    """
    
    if len(df) < 50:
        raise ValueError("Insufficient data for backtest")
    
    capital = initial_capital
    position = 0  # Number of shares held
    avg_entry_price = 0
    trades = []
    equity_curve = []
    
    peak_capital = initial_capital
    max_drawdown = 0
    
    # Iterate through data
    for i in range(50, len(df)):
        current_bar = df.iloc[:i+1]
        current_price = current_bar['close'].iloc[-1]
        current_time = current_bar.index[-1] if hasattr(current_bar.index[-1], 'strftime') else datetime.now()
        
        # Record equity
        position_value = position * current_price
        total_equity = capital + position_value
        
        equity_curve.append({
            'timestamp': current_time,
            'equity': total_equity,
            'cash': capital,
            'position_value': position_value,
            'position': position
        })
        
        # Update peak and drawdown
        if total_equity > peak_capital:
            peak_capital = total_equity
        drawdown = (peak_capital - total_equity) / peak_capital
        max_drawdown = max(max_drawdown, drawdown)
        
        # Get strategy signal
        signal = strategy(current_bar, config, symbol)
        
        if signal:
            side, strength = signal
            
            # Calculate position size (simplified - fixed percentage)
            risk_per_trade = 0.02 * total_equity
            position_size = int(risk_per_trade / current_price)
            
            if side.value == 'buy' and position == 0:
                # Execute buy
                shares = position_size
                cost = shares * current_price * (1 + commission + slippage)
                
                if cost <= capital:
                    position = shares
                    avg_entry_price = current_price * (1 + slippage)
                    capital -= cost
                    
                    trades.append(BacktestTrade(
                        timestamp=current_time,
                        symbol=symbol,
                        side='BUY',
                        quantity=shares,
                        price=avg_entry_price
                    ))
            
            elif side.value == 'sell' and position > 0:
                # Execute sell
                proceeds = position * current_price * (1 - commission - slippage)
                trade_pnl = (current_price * (1 - slippage) - avg_entry_price) * position
                
                capital += proceeds
                
                trades.append(BacktestTrade(
                    timestamp=current_time,
                    symbol=symbol,
                    side='SELL',
                    quantity=position,
                    price=current_price * (1 - slippage),
                    pnl=trade_pnl
                ))
                
                position = 0
                avg_entry_price = 0
    
    # Close any open position at the end
    if position > 0:
        final_price = df['close'].iloc[-1]
        proceeds = position * final_price * (1 - commission - slippage)
        trade_pnl = (final_price * (1 - slippage) - avg_entry_price) * position
        capital += proceeds
        
        trades.append(BacktestTrade(
            timestamp=df.index[-1] if hasattr(df.index[-1], 'strftime') else datetime.now(),
            symbol=symbol,
            side='SELL',
            quantity=position,
            price=final_price * (1 - slippage),
            pnl=trade_pnl
        ))
    
    # Calculate metrics
    final_capital = capital
    total_return = (final_capital - initial_capital) / initial_capital
    
    winning_trades = [t for t in trades if t.pnl and t.pnl > 0]
    losing_trades = [t for t in trades if t.pnl and t.pnl <= 0]
    
    total_trades = len([t for t in trades if t.side == 'SELL'])
    win_rate = len(winning_trades) / total_trades if total_trades > 0 else 0
    
    avg_win = np.mean([t.pnl for t in winning_trades]) if winning_trades else 0
    avg_loss = np.mean([t.pnl for t in losing_trades]) if losing_trades else 0
    
    gross_profit = sum(t.pnl for t in winning_trades)
    gross_loss = abs(sum(t.pnl for t in losing_trades))
    profit_factor = gross_profit / gross_loss if gross_loss > 0 else float('inf')
    
    # Calculate Sharpe ratio (simplified)
    returns = []
    for i in range(1, len(equity_curve)):
        ret = (equity_curve[i]['equity'] - equity_curve[i-1]['equity']) / equity_curve[i-1]['equity']
        returns.append(ret)
    
    if len(returns) > 1 and np.std(returns) > 0:
        sharpe_ratio = np.mean(returns) / np.std(returns) * np.sqrt(252)  # Annualized
    else:
        sharpe_ratio = 0
    
    return BacktestResult(
        symbol=symbol,
        strategy_name=strategy.__name__,
        start_date=equity_curve[0]['timestamp'] if equity_curve else datetime.now(),
        end_date=equity_curve[-1]['timestamp'] if equity_curve else datetime.now(),
        initial_capital=initial_capital,
        final_capital=final_capital,
        total_return=total_return,
        total_trades=total_trades,
        winning_trades=len(winning_trades),
        losing_trades=len(losing_trades),
        win_rate=win_rate,
        avg_win=avg_win,
        avg_loss=avg_loss,
        profit_factor=profit_factor,
        max_drawdown=max_drawdown,
        sharpe_ratio=sharpe_ratio,
        trades=trades,
        equity_curve=equity_curve
    )

def print_backtest_report(result: BacktestResult):
    """Print a formatted backtest report"""
    print("\n" + "="*60)
    print(f"BACKTEST REPORT: {result.symbol} - {result.strategy_name}")
    print("="*60)
    print(f"Period: {result.start_date} to {result.end_date}")
    print(f"Initial Capital: ${result.initial_capital:,.2f}")
    print(f"Final Capital: ${result.final_capital:,.2f}")
    print(f"Total Return: {result.total_return:.2%}")
    print()
    print("Trade Statistics:")
    print(f"  Total Trades: {result.total_trades}")
    print(f"  Winning Trades: {result.winning_trades}")
    print(f"  Losing Trades: {result.losing_trades}")
    print(f"  Win Rate: {result.win_rate:.2%}")
    print(f"  Average Win: ${result.avg_win:,.2f}")
    print(f"  Average Loss: ${result.avg_loss:,.2f}")
    print(f"  Profit Factor: {result.profit_factor:.2f}")
    print()
    print("Risk Metrics:")
    print(f"  Max Drawdown: {result.max_drawdown:.2%}")
    print(f"  Sharpe Ratio: {result.sharpe_ratio:.2f}")
    print("="*60)

def save_backtest_results(result: BacktestResult, filename: str = None):
    """Save backtest results to file"""
    if filename is None:
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"backtest_{result.symbol}_{result.strategy_name}_{timestamp}.json"
    
    output_path = Path("data/backtests") / filename
    output_path.parent.mkdir(parents=True, exist_ok=True)
    
    # Convert to dict
    result_dict = {
        'symbol': result.symbol,
        'strategy_name': result.strategy_name,
        'start_date': result.start_date.isoformat() if hasattr(result.start_date, 'isoformat') else str(result.start_date),
        'end_date': result.end_date.isoformat() if hasattr(result.end_date, 'isoformat') else str(result.end_date),
        'initial_capital': result.initial_capital,
        'final_capital': result.final_capital,
        'total_return': result.total_return,
        'total_trades': result.total_trades,
        'winning_trades': result.winning_trades,
        'losing_trades': result.losing_trades,
        'win_rate': result.win_rate,
        'avg_win': result.avg_win,
        'avg_loss': result.avg_loss,
        'profit_factor': result.profit_factor,
        'max_drawdown': result.max_drawdown,
        'sharpe_ratio': result.sharpe_ratio,
        'trades': [
            {
                'timestamp': t.timestamp.isoformat() if hasattr(t.timestamp, 'isoformat') else str(t.timestamp),
                'symbol': t.symbol,
                'side': t.side,
                'quantity': t.quantity,
                'price': t.price,
                'pnl': t.pnl
            }
            for t in result.trades
        ]
    }
    
    with open(output_path, 'w') as f:
        json.dump(result_dict, f, indent=2)
    
    print(f"\nBacktest results saved to: {output_path}")
