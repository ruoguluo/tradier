"""
Web Server for Tradier Algo Trading Dashboard
FastAPI-based REST API + static file serving
"""

import json
import math
import logging
import os
import sys
import threading
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

import pandas as pd

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

# Add src to path for local imports
sys.path.insert(0, str(Path(__file__).parent))

from backtest import run_backtest, save_backtest_results
from strategies import STRATEGIES, get_strategy
from trading_engine import TradingEngine

logger = logging.getLogger(__name__)

# ──────────── Pydantic Models ────────────

class MarketDataRequest(BaseModel):
    symbol: str
    interval: str = "5min"
    days: int = 5


class BacktestRequest(BaseModel):
    strategy: str
    symbol: str
    days: int = 30
    capital: float = 100000


class CompareRequest(BaseModel):
    symbol: str
    days: int = 30
    capital: float = 100000


class ConfigUpdate(BaseModel):
    indicators: Optional[Dict[str, Any]] = None
    max_position_size: Optional[int] = None
    max_positions: Optional[int] = None
    risk_per_trade: Optional[float] = None
    stop_loss_pct: Optional[float] = None
    take_profit_pct: Optional[float] = None
    symbols: Optional[List[str]] = None


class TradingStartRequest(BaseModel):
    mode: str = "paper"
    strategy: str = "combined"
    symbol: str = "SPY"
    interval_seconds: int = 300


# ──────────── Application State ────────────

class AppState:
    """Manages the trading engine and background threads."""

    def __init__(self):
        self.engine: Optional[TradingEngine] = None
        self.trading_thread: Optional[threading.Thread] = None
        self.running: bool = False
        self.current_strategy: Optional[str] = None
        self.current_mode: Optional[str] = None
        self._init_engine()

    def _init_engine(self):
        """Initialize the trading engine (paper mode for safety)."""
        try:
            self.engine = TradingEngine(paper_trading=True)
            logger.info("Trading engine initialized for web server")
        except Exception as e:
            logger.error(f"Failed to initialize trading engine: {e}")
            self.engine = None

    def start_trading(self, mode: str, strategy_name: str,
                      symbol: str, interval_seconds: int):
        """Start trading in a background thread."""
        if self.running:
            raise HTTPException(400, "Trading already running")

        if not self.engine:
            self._init_engine()
            if not self.engine:
                raise HTTPException(500, "Failed to initialize trading engine")

        # Reconfigure engine
        paper = mode == "paper"
        self.engine.paper_trading = paper
        self.engine.config["symbols"] = [symbol]

        strategy_func = get_strategy(strategy_name)
        self.engine.set_strategy(strategy_func)

        self.current_strategy = strategy_name
        self.current_mode = mode
        self.running = True

        self.trading_thread = threading.Thread(
            target=self._trading_loop,
            args=(interval_seconds,),
            daemon=True
        )
        self.trading_thread.start()
        logger.info(
            f"Trading started: {strategy_name} on {symbol} "
            f"({'paper' if paper else 'live'}, {interval_seconds}s interval)"
        )

    def _trading_loop(self, interval_seconds: int):
        """Background trading loop."""
        import time
        while self.running:
            try:
                if self.engine:
                    self.engine.run_once()
            except Exception as e:
                logger.error(f"Error in trading loop: {e}")
            time.sleep(interval_seconds)

    def stop_trading(self):
        """Stop the trading loop."""
        self.running = False
        if self.engine:
            self.engine.running = False
        self.current_strategy = None
        self.current_mode = None
        logger.info("Trading stopped")


# ──────────── Create App ────────────

app = FastAPI(title="Tradier Dashboard", version="1.0.0")
state = AppState()

# Static files
static_dir = Path(__file__).parent / "static"
app.mount("/static", StaticFiles(directory=str(static_dir)), name="static")


# ──────────── Frontend Route ────────────

@app.get("/")
async def serve_frontend():
    """Serve the main dashboard page."""
    return FileResponse(str(static_dir / "index.html"))


# ──────────── API: Strategies ────────────

@app.get("/api/strategies")
async def list_strategies():
    """List all available strategies."""
    return [
        {"name": name, "function": func.__name__}
        for name, func in STRATEGIES.items()
    ]


# ──────────── API: Config ────────────

@app.get("/api/config")
async def get_config():
    """Get the current trading configuration."""
    if not state.engine:
        raise HTTPException(500, "Engine not initialized")
    return state.engine.config


@app.put("/api/config")
async def update_config(update: ConfigUpdate):
    """Update trading configuration."""
    if not state.engine:
        raise HTTPException(500, "Engine not initialized")

    config = state.engine.config

    if update.indicators:
        config.setdefault("indicators", {}).update(update.indicators)
    if update.max_position_size is not None:
        config["max_position_size"] = update.max_position_size
    if update.max_positions is not None:
        config["max_positions"] = update.max_positions
    if update.risk_per_trade is not None:
        config["risk_per_trade"] = update.risk_per_trade
    if update.stop_loss_pct is not None:
        config["stop_loss_pct"] = update.stop_loss_pct
    if update.take_profit_pct is not None:
        config["take_profit_pct"] = update.take_profit_pct
    if update.symbols is not None:
        config["symbols"] = update.symbols

    # Persist to file
    config_path = Path("config/trading_config.json")
    with open(config_path, "w") as f:
        json.dump(config, f, indent=2)

    return {"status": "ok", "config": config}


# ──────────── API: Account ────────────

@app.get("/api/account")
async def get_account():
    """Get account information."""
    if not state.engine:
        raise HTTPException(500, "Engine not initialized")
    try:
        return state.engine.get_account_info()
    except Exception as e:
        logger.error(f"Failed to get account info: {e}")
        return {"balance": 0, "buying_power": 0, "cash": 0}


# ──────────── API: Positions ────────────

@app.get("/api/positions")
async def get_positions():
    """Get current positions."""
    if not state.engine:
        return {}
    try:
        positions = state.engine.get_positions()
        return {
            sym: {
                "quantity": pos.quantity,
                "avg_entry_price": pos.avg_entry_price,
                "current_price": pos.current_price,
                "unrealized_pnl": pos.unrealized_pnl,
                "realized_pnl": pos.realized_pnl,
                "market_value": pos.market_value,
            }
            for sym, pos in positions.items()
        }
    except Exception as e:
        logger.error(f"Failed to get positions: {e}")
        return {}


# ──────────── API: Trades ────────────

@app.get("/api/trades")
async def get_trades():
    """Get trade history."""
    trades_file = Path("data/trades.json")
    if trades_file.exists():
        with open(trades_file) as f:
            return json.load(f)

    if state.engine:
        return [t.to_dict() for t in state.engine.trades]

    return []


# ──────────── API: Performance ────────────

@app.get("/api/performance")
async def get_performance():
    """Get performance report."""
    if not state.engine:
        return {"message": "No trades yet", "total_trades": 0}
    return state.engine.get_performance_report()


# ──────────── API: Status ────────────

@app.get("/api/status")
async def get_status():
    """Get engine status."""
    return {
        "running": state.running,
        "strategy": state.current_strategy,
        "mode": state.current_mode,
        "paper_trading": state.engine.paper_trading if state.engine else True,
    }


# ──────────── API: Trading Control ────────────

@app.post("/api/trading/start")
async def start_trading(req: TradingStartRequest):
    """Start the trading engine."""
    state.start_trading(
        mode=req.mode,
        strategy_name=req.strategy,
        symbol=req.symbol,
        interval_seconds=req.interval_seconds,
    )
    return {"status": "started", "strategy": req.strategy, "symbol": req.symbol}


@app.post("/api/trading/stop")
async def stop_trading():
    """Stop the trading engine."""
    state.stop_trading()
    return {"status": "stopped"}


# ──────────── API: Market Data ────────────

@app.post("/api/market-data")
async def fetch_market_data(req: MarketDataRequest):
    """Fetch OHLCV candle data for a symbol."""
    if not state.engine:
        raise HTTPException(500, "Engine not initialized")

    try:
        df = state.engine.fetch_data(req.symbol, req.interval, req.days)
        if df.empty:
            raise HTTPException(400, f"No data available for {req.symbol}")

        # Convert DataFrame to list of dicts
        records = []
        for idx, row in df.iterrows():
            record = {
                "time": str(idx) if hasattr(idx, 'isoformat') else str(idx),
            }
            for col in ['open', 'high', 'low', 'close', 'volume']:
                if col in row:
                    record[col] = float(row[col]) if not pd.isna(row[col]) else 0
            # Also try 'timestamp' or 'time' columns
            if 'timestamp' in row:
                record['time'] = str(row['timestamp'])
            elif 'time' in row:
                record['time'] = str(row['time'])
            elif 'date' in row:
                record['time'] = str(row['date'])
            records.append(record)

        return {
            "symbol": req.symbol,
            "interval": req.interval,
            "days": req.days,
            "bars": len(records),
            "data": records,
        }

    except Exception as e:
        logger.error(f"Failed to fetch market data: {e}")
        raise HTTPException(500, f"Failed to fetch market data: {str(e)}")


@app.post("/api/market-data/csv")
async def download_market_data_csv(req: MarketDataRequest):
    """Download OHLCV candle data as a CSV file."""
    if not state.engine:
        raise HTTPException(500, "Engine not initialized")

    try:
        df = state.engine.fetch_data(req.symbol, req.interval, req.days)
        if df.empty:
            raise HTTPException(400, f"No data available for {req.symbol}")

        import io
        buffer = io.StringIO()
        df.to_csv(buffer, index=True)
        buffer.seek(0)

        filename = f"{req.symbol}_{req.interval}_{req.days}d.csv"
        return StreamingResponse(
            iter([buffer.getvalue()]),
            media_type="text/csv",
            headers={"Content-Disposition": f"attachment; filename={filename}"},
        )

    except Exception as e:
        logger.error(f"Failed to download market data CSV: {e}")
        raise HTTPException(500, f"Failed to generate CSV: {str(e)}")


# ──────────── API: Backtests ────────────

@app.post("/api/backtest")
async def run_backtest_endpoint(req: BacktestRequest):
    """Run a backtest and return results."""
    if not state.engine:
        raise HTTPException(500, "Engine not initialized")

    if req.strategy not in STRATEGIES:
        raise HTTPException(400, f"Unknown strategy: {req.strategy}")

    try:
        # Fetch historical data
        df = state.engine.fetch_data(req.symbol, "5min", req.days)
        if df.empty:
            raise HTTPException(400, f"No data available for {req.symbol}")

        strategy_func = get_strategy(req.strategy)
        result = run_backtest(
            df=df,
            strategy=strategy_func,
            config=state.engine.config["indicators"],
            symbol=req.symbol,
            initial_capital=req.capital,
        )

        # Save results
        save_backtest_results(result)

        # Convert to JSON-safe dict
        result_dict = _backtest_result_to_dict(result)
        _sanitize_floats(result_dict)
        return result_dict

    except ValueError as e:
        raise HTTPException(400, str(e))
    except Exception as e:
        logger.error(f"Backtest failed: {e}")
        raise HTTPException(500, f"Backtest failed: {str(e)}")


@app.post("/api/backtest/compare")
async def compare_strategies(req: CompareRequest):
    """Run all strategies against the same data and compare results."""
    if not state.engine:
        raise HTTPException(500, "Engine not initialized")

    try:
        # Fetch data ONCE
        df = state.engine.fetch_data(req.symbol, "5min", req.days)
        if df.empty:
            raise HTTPException(400, f"No data available for {req.symbol}")

        results = []
        for name, func in STRATEGIES.items():
            try:
                result = run_backtest(
                    df=df,
                    strategy=func,
                    config=state.engine.config["indicators"],
                    symbol=req.symbol,
                    initial_capital=req.capital,
                )
                save_backtest_results(result)

                result_dict = _backtest_result_to_dict(result)
                _sanitize_floats(result_dict)
                results.append({
                    "strategy": name,
                    "total_return": result_dict["total_return"],
                    "final_capital": result_dict["final_capital"],
                    "total_trades": result_dict["total_trades"],
                    "winning_trades": result_dict["winning_trades"],
                    "losing_trades": result_dict["losing_trades"],
                    "win_rate": result_dict["win_rate"],
                    "profit_factor": result_dict["profit_factor"],
                    "max_drawdown": result_dict["max_drawdown"],
                    "sharpe_ratio": result_dict["sharpe_ratio"],
                    "avg_win": result_dict["avg_win"],
                    "avg_loss": result_dict["avg_loss"],
                    "equity_curve": result_dict.get("equity_curve", []),
                })
            except Exception as e:
                logger.warning(f"Strategy {name} failed during compare: {e}")
                results.append({
                    "strategy": name,
                    "error": str(e),
                })

        return {
            "symbol": req.symbol,
            "days": req.days,
            "capital": req.capital,
            "bars": len(df),
            "strategies": results,
        }

    except Exception as e:
        logger.error(f"Compare failed: {e}")
        raise HTTPException(500, f"Compare failed: {str(e)}")


@app.get("/api/backtests")
async def list_backtests():
    """List all saved backtest results."""
    backtests_dir = Path("data/backtests")
    if not backtests_dir.exists():
        return []

    results = []
    for f in sorted(backtests_dir.glob("*.json"), reverse=True):
        try:
            with open(f) as fp:
                data = json.load(fp)
                data["filename"] = f.name
                _sanitize_floats(data)
                results.append(data)
        except Exception:
            continue

    return results


@app.get("/api/backtests/{filename}")
async def get_backtest(filename: str):
    """Get a specific backtest result."""
    filepath = Path("data/backtests") / filename
    if not filepath.exists():
        raise HTTPException(404, "Backtest not found")

    with open(filepath) as f:
        data = json.load(f)
    _sanitize_floats(data)
    return data


# ──────────── Helpers ────────────

def _sanitize_float(val: Any) -> Any:
    """Replace inf/nan floats with JSON-safe values."""
    if isinstance(val, float) and (math.isinf(val) or math.isnan(val)):
        return 0.0 if math.isnan(val) else 9999.99
    return val


def _sanitize_floats(obj: Any) -> Any:
    """Recursively sanitize floats in a dict/list."""
    if isinstance(obj, dict):
        for k, v in obj.items():
            if isinstance(v, float):
                obj[k] = _sanitize_float(v)
            elif isinstance(v, (dict, list)):
                _sanitize_floats(v)
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            if isinstance(v, float):
                obj[i] = _sanitize_float(v)
            elif isinstance(v, (dict, list)):
                _sanitize_floats(v)
    return obj


def _backtest_result_to_dict(result) -> dict:
    """Convert a BacktestResult to a JSON-serializable dict."""
    return {
        "symbol": result.symbol,
        "strategy_name": result.strategy_name,
        "start_date": (
            result.start_date.isoformat()
            if hasattr(result.start_date, "isoformat")
            else str(result.start_date)
        ),
        "end_date": (
            result.end_date.isoformat()
            if hasattr(result.end_date, "isoformat")
            else str(result.end_date)
        ),
        "initial_capital": result.initial_capital,
        "final_capital": result.final_capital,
        "total_return": result.total_return,
        "total_trades": result.total_trades,
        "winning_trades": result.winning_trades,
        "losing_trades": result.losing_trades,
        "win_rate": result.win_rate,
        "avg_win": result.avg_win,
        "avg_loss": result.avg_loss,
        "profit_factor": result.profit_factor,
        "max_drawdown": result.max_drawdown,
        "sharpe_ratio": result.sharpe_ratio,
        "trades": [
            {
                "timestamp": (
                    t.timestamp.isoformat()
                    if hasattr(t.timestamp, "isoformat")
                    else str(t.timestamp)
                ),
                "symbol": t.symbol,
                "side": t.side,
                "quantity": t.quantity,
                "price": t.price,
                "pnl": t.pnl,
            }
            for t in result.trades
        ],
        "equity_curve": [
            {
                "timestamp": (
                    e["timestamp"].isoformat()
                    if hasattr(e["timestamp"], "isoformat")
                    else str(e["timestamp"])
                ),
                "equity": e["equity"],
                "cash": e["cash"],
                "position_value": e["position_value"],
                "position": e["position"],
            }
            for e in result.equity_curve
        ],
    }


# ──────────── Run Server ────────────

def run_server(host: str = "0.0.0.0", port: int = 8080):
    """Start the web server."""
    import uvicorn

    logger.info(f"Starting Tradier Dashboard at http://localhost:{port}")
    uvicorn.run(app, host=host, port=port, log_level="info")


if __name__ == "__main__":
    run_server()
