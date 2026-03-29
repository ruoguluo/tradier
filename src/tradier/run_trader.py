#!/usr/bin/env python3
"""
Algo Trading Runner
Main entry point for running the trading bot
"""

import argparse
import sys
from pathlib import Path

# Add src to path
sys.path.insert(0, str(Path(__file__).parent))

from trading_engine import TradingEngine, OrderSide
from strategies import get_strategy, STRATEGIES
from backtest import run_backtest, print_backtest_report, save_backtest_results
import pandas as pd

def main():
    parser = argparse.ArgumentParser(description='Algo Trading Bot')
    parser.add_argument('command', choices=['backtest', 'live', 'paper', 'status', 'config'],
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
    
    args = parser.parse_args()
    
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

if __name__ == '__main__':
    main()
