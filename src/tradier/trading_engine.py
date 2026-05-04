"""
Algo Trading Engine for Tradier API
Supports live trading and backtesting modes
"""

import os
import json
import logging
import pandas as pd
from datetime import datetime, timedelta
from pathlib import Path
from dataclasses import dataclass, asdict
from typing import Optional, List, Dict, Callable
from enum import Enum
import dotenv
from lumiwealth_tradier import Tradier

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('logs/trading.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

class OrderSide(Enum):
    BUY = "buy"
    SELL = "sell"

class OrderType(Enum):
    MARKET = "market"
    LIMIT = "limit"
    STOP = "stop"

@dataclass
class Trade:
    symbol: str
    side: OrderSide
    quantity: int
    price: float
    timestamp: datetime
    order_id: Optional[str] = None
    pnl: Optional[float] = None
    
    def to_dict(self):
        return {
            'symbol': self.symbol,
            'side': self.side.value,
            'quantity': self.quantity,
            'price': self.price,
            'timestamp': self.timestamp.isoformat(),
            'order_id': self.order_id,
            'pnl': self.pnl
        }

@dataclass
class Position:
    symbol: str
    quantity: int
    avg_entry_price: float
    current_price: float
    unrealized_pnl: float = 0.0
    realized_pnl: float = 0.0
    
    @property
    def market_value(self) -> float:
        return self.quantity * self.current_price
    
    def update_price(self, new_price: float):
        self.current_price = new_price
        self.unrealized_pnl = (new_price - self.avg_entry_price) * self.quantity

class TradingEngine:
    def __init__(self, 
                 tradier_acct: str = None,
                 tradier_token: str = None,
                 paper_trading: bool = True,
                 data_dir: str = "data",
                 config_file: str = "config/trading_config.json"):
        
        # Load credentials
        dotenv.load_dotenv()
        self.tradier_acct = tradier_acct or os.getenv("tradier_acct")
        self.tradier_token = tradier_token or os.getenv("tradier_token")
        
        if not self.tradier_acct or not self.tradier_token:
            raise ValueError("Tradier credentials not found")
        
        self.paper_trading = paper_trading
        self.tradier = Tradier(self.tradier_acct, self.tradier_token, is_paper=paper_trading)
        
        # Setup directories
        self.data_dir = Path(data_dir)
        self.data_dir.mkdir(parents=True, exist_ok=True)
        Path("logs").mkdir(parents=True, exist_ok=True)
        Path("config").mkdir(parents=True, exist_ok=True)
        
        # State
        self.positions: Dict[str, Position] = {}
        self.trades: List[Trade] = []
        self.running = False
        
        # Load config
        self.config = self._load_config(config_file)
        
        # Strategy
        self.strategy: Optional[Callable] = None
        
        logger.info(f"TradingEngine initialized (paper={paper_trading})")
    
    def _load_config(self, config_file: str) -> dict:
        """Load trading configuration"""
        config_path = Path(config_file)
        if config_path.exists():
            with open(config_path) as f:
                return json.load(f)
        
        # Default config
        default_config = {
            "max_position_size": 100,  # max shares per position
            "max_positions": 5,  # max number of open positions
            "risk_per_trade": 0.02,  # 2% of portfolio per trade
            "stop_loss_pct": 0.02,  # 2% stop loss
            "take_profit_pct": 0.04,  # 4% take profit
            "symbols": ["SPY", "QQQ", "IWM"],
            "indicators": {
                "rsi_period": 14,
                "rsi_overbought": 70,
                "rsi_oversold": 30,
                "sma_fast": 20,
                "sma_slow": 50,
                "macd_fast": 12,
                "macd_slow": 26,
                "macd_signal": 9,
                "nr4_lookback": 4,
                "nr4_breakout_buffer": 0.0,
                "nr4_signal_strength": 0.8
            }
        }
        
        with open(config_path, 'w') as f:
            json.dump(default_config, f, indent=2)
        
        return default_config
    
    def set_strategy(self, strategy_func: Callable):
        """Set the trading strategy function"""
        self.strategy = strategy_func
        logger.info("Strategy set")
    
    def get_account_info(self) -> dict:
        """Get account balance and buying power"""
        try:
            profile = self.tradier.account.get_profile()
            balances = self.tradier.account.get_balances()
            return {
                'account_number': profile.get('account', {}).get('account_number'),
                'balance': balances.get('balances', {}).get('total_equity', 0),
                'buying_power': balances.get('balances', {}).get('margin', {}).get('buying_power', 0),
                'cash': balances.get('balances', {}).get('cash', {}).get('cash_available', 0)
            }
        except Exception as e:
            logger.error(f"Failed to get account info: {e}")
            return {}
    
    def get_positions(self) -> Dict[str, Position]:
        """Fetch current positions from broker"""
        try:
            positions_data = self.tradier.account.get_positions()
            self.positions = {}
            
            if isinstance(positions_data, dict):
                positions_list = positions_data.get('positions', {}).get('position', [])
            else:
                positions_list = positions_data
            
            # Handle single position (not in list)
            if isinstance(positions_list, dict):
                positions_list = [positions_list]
            
            for pos in positions_list:
                symbol = pos.get('symbol')
                quantity = int(pos.get('quantity', 0))
                avg_price = float(pos.get('cost_basis', 0)) / quantity if quantity > 0 else 0
                current_price = float(pos.get('last_price', avg_price))
                
                self.positions[symbol] = Position(
                    symbol=symbol,
                    quantity=quantity,
                    avg_entry_price=avg_price,
                    current_price=current_price
                )
            
            return self.positions
            
        except Exception as e:
            logger.error(f"Failed to get positions: {e}")
            return self.positions
    
    def place_order(self, symbol: str, side: OrderSide, quantity: int, 
                    order_type: OrderType = OrderType.MARKET,
                    limit_price: Optional[float] = None,
                    stop_price: Optional[float] = None) -> Optional[str]:
        """Place an order"""
        try:
            if self.paper_trading:
                logger.info(f"[PAPER] {side.value.upper()} {quantity} shares of {symbol}")
            else:
                logger.info(f"[LIVE] {side.value.upper()} {quantity} shares of {symbol}")
            
            # Build order params
            order_params = {
                'symbol': symbol,
                'side': side.value,
                'quantity': quantity,
                'type': order_type.value,
                'duration': 'day'
            }
            
            if limit_price:
                order_params['price'] = limit_price
            if stop_price:
                order_params['stop'] = stop_price
            
            response = self.tradier.orders.order(**order_params)
            order_id = response.get('order', {}).get('id') if isinstance(response, dict) else None
            
            # Record trade
            trade = Trade(
                symbol=symbol,
                side=side,
                quantity=quantity,
                price=limit_price or stop_price or 0,  # Will be filled price for market orders
                timestamp=datetime.now(),
                order_id=order_id
            )
            self.trades.append(trade)
            self._save_trades()
            
            logger.info(f"Order placed: {order_id}")
            return order_id
            
        except Exception as e:
            logger.error(f"Failed to place order: {e}")
            return None
    
    def calculate_position_size(self, symbol: str, price: float, 
                                 signal_strength: float = 1.0) -> int:
        """Calculate position size based on risk management rules"""
        account_info = self.get_account_info()
        balance = account_info.get('balance', 100000)  # Default 100k if can't fetch
        
        # Risk-based sizing
        risk_amount = balance * self.config['risk_per_trade'] * signal_strength
        stop_distance = price * self.config['stop_loss_pct']
        
        if stop_distance == 0:
            return 0
        
        position_size = int(risk_amount / stop_distance)
        
        # Apply limits
        position_size = min(position_size, self.config['max_position_size'])
        
        # Check max positions
        if len(self.positions) >= self.config['max_positions'] and symbol not in self.positions:
            logger.warning(f"Max positions ({self.config['max_positions']}) reached")
            return 0
        
        return position_size
    
    def check_stop_loss_take_profit(self, symbol: str, current_price: float) -> Optional[OrderSide]:
        """Check if stop loss or take profit should trigger"""
        if symbol not in self.positions:
            return None
        
        position = self.positions[symbol]
        
        # Calculate P&L percentage
        pnl_pct = (current_price - position.avg_entry_price) / position.avg_entry_price
        
        # Stop loss
        if pnl_pct <= -self.config['stop_loss_pct']:
            logger.info(f"Stop loss triggered for {symbol}: {pnl_pct:.2%}")
            return OrderSide.SELL
        
        # Take profit
        if pnl_pct >= self.config['take_profit_pct']:
            logger.info(f"Take profit triggered for {symbol}: {pnl_pct:.2%}")
            return OrderSide.SELL
        
        return None
    
    def fetch_data(self, symbol: str, interval: str = "5min", 
                   lookback_days: int = 5) -> pd.DataFrame:
        """Fetch market data for a symbol"""
        try:
            end_date = datetime.now()
            start_date = end_date - timedelta(days=lookback_days)
            
            if interval in ["1min", "5min"]:
                data = self.tradier.market.get_timesales(
                    symbol,
                    interval=int(interval.replace("min", "")),
                    start_date=start_date.strftime("%Y-%m-%d"),
                    end_date=end_date.strftime("%Y-%m-%d"),
                    session_filter="all"
                )
            else:
                data = self.tradier.market.get_historical_quotes(
                    symbol,
                    interval=interval,
                    start_date=start_date.strftime("%Y-%m-%d"),
                    end_date=end_date.strftime("%Y-%m-%d"),
                    session_filter="all"
                )
            
            # Convert to DataFrame
            if hasattr(data, 'to_csv'):
                df = data
            else:
                # Parse response
                rows = []
                if isinstance(data, dict):
                    series = data.get('series', data.get('history', {}).get('day', []))
                    if isinstance(series, dict):
                        series = [series]
                    rows = series
                elif isinstance(data, list):
                    rows = data
                
                df = pd.DataFrame(rows)
            
            # Standardize columns
            df.columns = [c.lower() for c in df.columns]
            
            # Ensure required columns exist
            for col in ['open', 'high', 'low', 'close', 'volume']:
                if col not in df.columns:
                    logger.warning(f"Missing column: {col}")
            
            return df
            
        except Exception as e:
            logger.error(f"Failed to fetch data for {symbol}: {e}")
            return pd.DataFrame()
    
    def _save_trades(self):
        """Save trades to file"""
        trades_file = self.data_dir / "trades.json"
        with open(trades_file, 'w') as f:
            json.dump([t.to_dict() for t in self.trades], f, indent=2, default=str)
    
    def run_once(self):
        """Run one iteration of the trading loop"""
        if not self.strategy:
            logger.error("No strategy set")
            return
        
        logger.info("Running trading iteration...")
        
        # Update positions
        self.get_positions()
        
        # Process each symbol
        for symbol in self.config['symbols']:
            try:
                # Fetch data
                df = self.fetch_data(symbol)
                if df.empty:
                    continue
                
                # Get current price
                current_price = float(df['close'].iloc[-1])
                
                # Check existing position for stop loss/take profit
                exit_signal = self.check_stop_loss_take_profit(symbol, current_price)
                if exit_signal and symbol in self.positions:
                    position = self.positions[symbol]
                    self.place_order(symbol, exit_signal, position.quantity)
                    continue
                
                # Run strategy
                signal = self.strategy(df, self.config['indicators'], symbol)
                
                if signal:
                    side, strength = signal
                    
                    # Check if we should act
                    if side == OrderSide.BUY and symbol not in self.positions:
                        quantity = self.calculate_position_size(symbol, current_price, strength)
                        if quantity > 0:
                            self.place_order(symbol, OrderSide.BUY, quantity)
                    
                    elif side == OrderSide.SELL and symbol in self.positions:
                        position = self.positions[symbol]
                        self.place_order(symbol, OrderSide.SELL, position.quantity)
                
            except Exception as e:
                logger.error(f"Error processing {symbol}: {e}")
        
        logger.info("Trading iteration complete")
    
    def run(self, interval_seconds: int = 300):
        """Run the trading loop continuously"""
        self.running = True
        logger.info(f"Starting trading loop (interval={interval_seconds}s)")
        
        while self.running:
            try:
                self.run_once()
            except Exception as e:
                logger.error(f"Error in trading loop: {e}")
            
            # Wait for next iteration
            import time
            time.sleep(interval_seconds)
    
    def stop(self):
        """Stop the trading loop"""
        self.running = False
        logger.info("Trading loop stopped")
    
    def get_performance_report(self) -> dict:
        """Generate performance report"""
        if not self.trades:
            return {"message": "No trades yet"}
        
        # Calculate metrics
        total_trades = len(self.trades)
        winning_trades = sum(1 for t in self.trades if t.pnl and t.pnl > 0)
        losing_trades = total_trades - winning_trades
        win_rate = winning_trades / total_trades if total_trades > 0 else 0
        
        total_pnl = sum(t.pnl for t in self.trades if t.pnl)
        
        return {
            'total_trades': total_trades,
            'winning_trades': winning_trades,
            'losing_trades': losing_trades,
            'win_rate': f"{win_rate:.2%}",
            'total_pnl': f"${total_pnl:,.2f}",
            'current_positions': {s: asdict(p) for s, p in self.positions.items()}
        }
