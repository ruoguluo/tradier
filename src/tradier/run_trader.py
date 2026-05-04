#!/usr/bin/env python3
"""
Algo Trading Runner
Main entry point for running the trading bot
"""

import argparse
import sys
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

# Add src to path
sys.path.insert(0, str(Path(__file__).parent))

from trading_engine import TradingEngine, OrderSide
from strategies import get_strategy, STRATEGIES
from backtest import run_backtest, print_backtest_report, save_backtest_results
import pandas as pd
import time

def main():
    parser = argparse.ArgumentParser(description='Algo Trading Bot')
    parser.add_argument('command', choices=['backtest', 'backtest-all', 'live', 'paper', 'status', 'config', 'web'],
                       help='Command to run')
    parser.add_argument('--strategy', '-s', default='combined',
                       choices=list(STRATEGIES.keys()),
                       help='Trading strategy to use')
    parser.add_argument('--symbol', default='SPY',
                       help='Symbol to trade')
    parser.add_argument('--interval', default='5min',
                       help='Data interval (1min, 5min, daily)')
    parser.add_argument('--days', type=int, default=30,
                       help='Days of historical data for backtest')
    parser.add_argument('--capital', type=float, default=100000,
                       help='Initial capital for backtest')
    parser.add_argument('--continuous', action='store_true',
                       help='Run continuous trading loop')
    parser.add_argument('--interval-seconds', type=int, default=300,
                       help='Seconds between trading iterations')
    parser.add_argument('--port', type=int, default=8080,
                       help='Port for the web dashboard')
    
    args = parser.parse_args()
    
    if args.command == 'web':
        from web_server import run_server
        print(f"Starting Tradier Dashboard at http://localhost:{args.port}")
        print("Press Ctrl+C to stop")
        run_server(port=args.port)
        return
    
    if args.command == 'config':
        print("Creating default configuration...")
        # Just initialize to create config file
        engine = TradingEngine()
        print("Configuration created at: config/trading_config.json")
        print("\nEdit this file to customize:")
        print("  - symbols to trade")
        print("  - risk parameters")
        print("  - indicator settings")
        return
    
    if args.command == 'status':
        print("Checking trading status...")
        engine = TradingEngine()
        account = engine.get_account_info()
        positions = engine.get_positions()
        
        print("\nAccount Info:")
        for key, value in account.items():
            print(f"  {key}: {value}")
        
        print("\nPositions:")
        if positions:
            for symbol, pos in positions.items():
                print(f"  {symbol}: {pos.quantity} shares @ ${pos.avg_entry_price:.2f}")
        else:
            print("  No open positions")
        
        report = engine.get_performance_report()
        print("\nPerformance:")
        for key, value in report.items():
            print(f"  {key}: {value}")
        
        return
    
    if args.command == 'backtest':
        print(f"Running backtest: {args.strategy} on {args.symbol}")
        
        # Initialize engine for data fetching
        engine = TradingEngine()
        
        # Fetch historical data
        print(f"Fetching {args.days} days of {args.interval} data for {args.symbol}...")
        df = engine.fetch_data(args.symbol, args.interval, args.days)
        
        if df.empty:
            print("Failed to fetch data")
            return
        
        print(f"Loaded {len(df)} bars of data")
        
        # Get strategy
        strategy = get_strategy(args.strategy)
        
        # Run backtest
        print(f"\nRunning backtest with ${args.capital:,.2f} initial capital...")
        result = run_backtest(
            df=df,
            strategy=strategy,
            config=engine.config['indicators'],
            symbol=args.symbol,
            initial_capital=args.capital
        )
        
        # Print and save results
        print_backtest_report(result)
        save_backtest_results(result)
        
        return
    
    if args.command == 'backtest-all':
        print(f"Running ALL strategies in parallel on {args.symbol}")
        print(f"Strategies: {', '.join(STRATEGIES.keys())}")
        
        # Initialize engine for data fetching
        engine = TradingEngine()
        
        # Fetch historical data once (shared across all strategies)
        print(f"Fetching {args.days} days of {args.interval} data for {args.symbol}...")
        df = engine.fetch_data(args.symbol, args.interval, args.days)
        
        if df.empty:
            print("Failed to fetch data")
            return
        
        print(f"Loaded {len(df)} bars of data")
        print(f"\nRunning {len(STRATEGIES)} strategies in parallel with ${args.capital:,.2f} initial capital...")
        
        start_time = time.time()
        indicator_config = engine.config['indicators']
        results = []
        errors = {}
        
        # Run all strategies in parallel using ProcessPoolExecutor
        with ProcessPoolExecutor() as executor:
            future_to_strategy = {
                executor.submit(
                    _run_single_backtest,
                    df.copy(),
                    name,
                    indicator_config,
                    args.symbol,
                    args.capital,
                ): name
                for name, _ in STRATEGIES.items()
            }
            
            for future in as_completed(future_to_strategy):
                strategy_name = future_to_strategy[future]
                try:
                    result = future.result()
                    results.append(result)
                    print(f"  ✅ {strategy_name} completed")
                except Exception as e:
                    errors[strategy_name] = str(e)
                    print(f"  ❌ {strategy_name} failed: {e}")
        
        elapsed = time.time() - start_time
        print(f"\nAll backtests completed in {elapsed:.1f}s")
        
        # Print individual reports
        for result in results:
            print_backtest_report(result)
            save_backtest_results(result)
        
        # Print comparison table ranked by total return
        if results:
            _print_comparison_table(results)
        
        if errors:
            print("\n⚠️  Failed strategies:")
            for name, err in errors.items():
                print(f"  {name}: {err}")
        
        return
    
    if args.command in ['live', 'paper']:
        paper_mode = args.command == 'paper'
        
        if not paper_mode:
            print("⚠️  LIVE TRADING MODE")
            print("This will execute real trades with real money!")
            confirm = input("Type 'LIVE' to confirm: ")
            if confirm != 'LIVE':
                print("Cancelled")
                return
        
        print(f"Starting {'paper' if paper_mode else 'live'} trading...")
        print(f"Strategy: {args.strategy}")
        print(f"Symbols: {args.symbol}")
        
        # Initialize trading engine
        engine = TradingEngine(paper_trading=paper_mode)
        
        # Set strategy
        strategy = get_strategy(args.strategy)
        engine.set_strategy(strategy)
        
        # Update config for single symbol
        engine.config['symbols'] = [args.symbol]
        
        print(f"\nAccount balance: ${engine.get_account_info().get('balance', 0):,.2f}")
        print(f"Buying power: ${engine.get_account_info().get('buying_power', 0):,.2f}")
        
        if args.continuous:
            print(f"\nStarting continuous trading loop (interval: {args.interval_seconds}s)")
            print("Press Ctrl+C to stop")
            try:
                engine.run(interval_seconds=args.interval_seconds)
            except KeyboardInterrupt:
                print("\n\nStopping trading loop...")
                engine.stop()
        else:
            print("\nRunning single iteration...")
            engine.run_once()
            
            # Show results
            print("\n" + "="*50)
            print("TRADING ITERATION COMPLETE")
            print("="*50)
            positions = engine.get_positions()
            if positions:
                print("\nCurrent Positions:")
                for symbol, pos in positions.items():
                    print(f"  {symbol}: {pos.quantity} shares")
            else:
                print("\nNo open positions")
        
        return

def _run_single_backtest(
    df: pd.DataFrame,
    strategy_name: str,
    config: dict,
    symbol: str,
    capital: float,
) -> "BacktestResult":
    """
    Run a single backtest for a given strategy.

    Designed to be called inside a ProcessPoolExecutor worker so that
    each strategy runs in its own process.

    Args:
        df: Historical OHLCV DataFrame (should be a copy).
        strategy_name: Key from the STRATEGIES registry.
        config: Indicator configuration dict.
        symbol: Ticker symbol.
        capital: Initial capital.

    Returns:
        BacktestResult with performance metrics.
    """
    strategy = get_strategy(strategy_name)
    return run_backtest(
        df=df,
        strategy=strategy,
        config=config,
        symbol=symbol,
        initial_capital=capital,
    )


def _print_comparison_table(results: list) -> None:
    """
    Print a ranked comparison table of backtest results.

    Strategies are sorted by total return (descending) so the best
    performer appears first.

    Args:
        results: List of BacktestResult objects.
    """
    # Sort by total return descending
    ranked = sorted(results, key=lambda r: r.total_return, reverse=True)

    print("\n" + "=" * 100)
    print("STRATEGY COMPARISON (ranked by total return)")
    print("=" * 100)
    header = (
        f"{'Rank':<5}"
        f"{'Strategy':<18}"
        f"{'Return':>10}"
        f"{'Trades':>8}"
        f"{'Win Rate':>10}"
        f"{'Profit Factor':>15}"
        f"{'Max DD':>10}"
        f"{'Sharpe':>10}"
        f"{'Final Capital':>16}"
    )
    print(header)
    print("-" * 100)

    for i, r in enumerate(ranked, 1):
        pf_str = f"{r.profit_factor:.2f}" if r.profit_factor != float("inf") else "∞"
        row = (
            f"{i:<5}"
            f"{r.strategy_name:<18}"
            f"{r.total_return:>9.2%}"
            f"{r.total_trades:>8}"
            f"{r.win_rate:>9.2%}"
            f"{pf_str:>15}"
            f"{r.max_drawdown:>9.2%}"
            f"{r.sharpe_ratio:>10.2f}"
            f"${r.final_capital:>14,.2f}"
        )
        print(row)

    print("=" * 100)

    best = ranked[0]
    print(f"\n🏆 Best strategy: {best.strategy_name} "
          f"({best.total_return:+.2%} return, "
          f"{best.sharpe_ratio:.2f} Sharpe)")


if __name__ == '__main__':
    main()
