# Tradier Algo Trading Bot

A comprehensive algorithmic trading system built on the Tradier API with backtesting, multiple strategies, and risk management.

## Overview

**Version**: 0.1.0  
**Language**: Python 3.10+  
**Package Manager**: Poetry  
**Trading API**: Tradier (lumiwealth-tradier)

## Features

- **Multiple Trading Strategies**
  - RSI Mean Reversion
  - MACD Crossover
  - SMA Crossover
  - Bollinger Bands
  - Momentum Breakout
  - Combined Multi-Factor

- **Risk Management**
  - Position sizing based on risk per trade
  - Stop loss and take profit automation
  - Maximum position limits
  - Drawdown protection

- **Backtesting**
  - Test strategies on historical data
  - Performance metrics (Sharpe, win rate, profit factor)
  - Save and compare results

- **Live Trading**
  - Paper trading mode for testing
  - Live trading with real money
  - Automatic order execution
  - Position tracking

## Installation

```bash
cd ~/Projects/tradier
poetry install
```

Set up your `.env` file with Tradier credentials:
```
tradier_acct=your_account_number
tradier_token=your_api_token
```

## Quick Start

### 1. Setup Configuration

```bash
poetry run python src/tradier/run_trader.py config
```

This creates `config/trading_config.json`. Edit it to customize symbols, risk parameters, and indicator settings.

### 2. Run Backtest

```bash
# Backtest RSI strategy on SPY for last 30 days
poetry run python src/tradier/run_trader.py backtest --strategy rsi --symbol SPY --days 30

# Backtest combined strategy on QQQ
poetry run python src/tradier/run_trader.py backtest --strategy combined --symbol QQQ --days 60 --capital 50000
```

### 3. Paper Trading

```bash
# Single iteration
poetry run python src/tradier/run_trader.py paper --strategy combined --symbol SPY

# Continuous trading (every 5 minutes)
poetry run python src/tradier/run_trader.py paper --strategy combined --symbol SPY --continuous --interval-seconds 300
```

### 4. Live Trading ⚠️

**WARNING**: This executes real trades with real money!

```bash
poetry run python src/tradier/run_trader.py live --strategy combined --symbol SPY --continuous
```

You'll need to type `LIVE` to confirm.

### 5. Check Status

```bash
poetry run python src/tradier/run_trader.py status
```

## Available Strategies

| Strategy | Description | Best For |
|----------|-------------|----------|
| `rsi` | RSI mean reversion | Range-bound markets |
| `macd` | MACD crossover | Trending markets |
| `sma_crossover` | Moving average crossover | Trend following |
| `bollinger` | Bollinger Bands mean reversion | Volatile markets |
| `momentum` | Price breakout with volume | Momentum trading |
| `combined` | Multi-factor (requires 2+ signals) | Reduced false signals |

## Project Structure

```
tradier/
├── src/tradier/
│   ├── run_trader.py           # CLI entry point
│   ├── trading_engine.py       # Core trading engine
│   ├── strategies.py           # Trading strategies
│   ├── backtest.py             # Backtesting module
│   ├── calculate_indicators.py # Indicator calculator
│   └── fetch_spy_*.py          # Data fetchers
├── config/
│   └── trading_config.json     # Trading configuration
├── data/
│   ├── backtests/              # Backtest results
│   └── *.csv                   # Historical data
└── logs/
    └── trading.log             # Trading activity log
```

## Configuration

Example `config/trading_config.json`:

```json
{
  "max_position_size": 100,
  "max_positions": 5,
  "risk_per_trade": 0.02,
  "stop_loss_pct": 0.02,
  "take_profit_pct": 0.04,
  "symbols": ["SPY", "QQQ", "IWM"],
  "indicators": {
    "rsi_period": 14,
    "rsi_overbought": 70,
    "rsi_oversold": 30,
    "sma_fast": 20,
    "sma_slow": 50,
    "macd_fast": 12,
    "macd_slow": 26,
    "macd_signal": 9
  }
}
```

## Risk Management

The bot includes several risk controls:

1. **Position Sizing**: Based on 2% risk per trade (configurable)
2. **Stop Loss**: Automatically exits at -2% (configurable)
3. **Take Profit**: Automatically exits at +4% (configurable)
4. **Max Positions**: Limits total open positions
5. **Max Position Size**: Caps single position size

## Dependencies

- lumiwealth-tradier (>=0.1.17,<0.2.0)
- dotenv (>=0.9.9,<0.10.0)
- requests (>=2.32.5,<3.0.0)
- pandas (for data handling)

## Disclaimer

⚠️ **TRADING RISKS**: Algorithmic trading involves substantial risk of loss. Past performance of backtests does not guarantee future results. Start with paper trading and only risk capital you can afford to lose.

## Author

Russell Luo - russell.lrg@gmail.com