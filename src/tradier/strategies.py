"""
Trading Strategies for the Algo Trading Engine
Each strategy returns: (OrderSide, strength) or None
"""

import pandas as pd
import numpy as np
from typing import Optional, Tuple
from trading_engine import OrderSide

def calculate_rsi(prices: pd.Series, period: int = 14) -> pd.Series:
    """Calculate RSI (Relative Strength Index)"""
    delta = prices.diff()
    gain = (delta.where(delta > 0, 0)).rolling(window=period).mean()
    loss = (-delta.where(delta < 0, 0)).rolling(window=period).mean()
    rs = gain / loss
    return 100 - (100 / (1 + rs))

def calculate_sma(prices: pd.Series, period: int) -> pd.Series:
    """Calculate Simple Moving Average"""
    return prices.rolling(window=period).mean()

def calculate_ema(prices: pd.Series, period: int) -> pd.Series:
    """Calculate Exponential Moving Average"""
    return prices.ewm(span=period, adjust=False).mean()

def calculate_macd(prices: pd.Series, fast: int = 12, slow: int = 26, signal: int = 9) -> Tuple[pd.Series, pd.Series, pd.Series]:
    """Calculate MACD"""
    ema_fast = calculate_ema(prices, fast)
    ema_slow = calculate_ema(prices, slow)
    macd_line = ema_fast - ema_slow
    signal_line = calculate_ema(macd_line, signal)
    histogram = macd_line - signal_line
    return macd_line, signal_line, histogram

def calculate_bollinger_bands(prices: pd.Series, period: int = 20, std_dev: int = 2):
    """Calculate Bollinger Bands"""
    sma = calculate_sma(prices, period)
    std = prices.rolling(window=period).std()
    upper = sma + (std * std_dev)
    lower = sma - (std * std_dev)
    return upper, sma, lower

def is_nr4_bar(df: pd.DataFrame, lookback: int = 4) -> pd.Series:
    """Return boolean series where True indicates NR4 bar"""
    ranges = df['high'] - df['low']
    is_nr4 = pd.Series(False, index=df.index)
    
    for i in range(lookback-1, len(df)):
        current_range = ranges.iloc[i]
        prev_ranges = ranges.iloc[i-lookback+1:i]  # previous lookback-1 bars
        if len(prev_ranges) == lookback-1 and current_range < prev_ranges.min():
            is_nr4.iloc[i] = True
    
    return is_nr4

def rsi_strategy(df: pd.DataFrame, config: dict, symbol: str) -> Optional[Tuple[OrderSide, float]]:
    """
    RSI Mean Reversion Strategy
    Buy when RSI < oversold threshold
    Sell when RSI > overbought threshold
    """
    if len(df) < config['rsi_period'] + 5:
        return None
    
    period = config['rsi_period']
    overbought = config['rsi_overbought']
    oversold = config['rsi_oversold']
    
    # Calculate RSI
    df['rsi'] = calculate_rsi(df['close'], period)
    
    current_rsi = df['rsi'].iloc[-1]
    prev_rsi = df['rsi'].iloc[-2]
    
    # Buy signal: RSI crosses above oversold
    if prev_rsi < oversold and current_rsi >= oversold:
        strength = min(1.0, (oversold - current_rsi) / 20 + 0.5)
        return (OrderSide.BUY, strength)
    
    # Sell signal: RSI crosses below overbought
    if prev_rsi > overbought and current_rsi <= overbought:
        strength = min(1.0, (current_rsi - overbought) / 20 + 0.5)
        return (OrderSide.SELL, strength)
    
    return None

def sma_crossover_strategy(df: pd.DataFrame, config: dict, symbol: str) -> Optional[Tuple[OrderSide, float]]:
    """
    Moving Average Crossover Strategy
    Buy when fast SMA crosses above slow SMA
    Sell when fast SMA crosses below slow SMA
    """
    fast_period = config['sma_fast']
    slow_period = config['sma_slow']
    
    if len(df) < slow_period + 2:
        return None
    
    # Calculate SMAs
    df['sma_fast'] = calculate_sma(df['close'], fast_period)
    df['sma_slow'] = calculate_sma(df['close'], slow_period)
    
    # Get current and previous values
    curr_fast = df['sma_fast'].iloc[-1]
    curr_slow = df['sma_slow'].iloc[-1]
    prev_fast = df['sma_fast'].iloc[-2]
    prev_slow = df['sma_slow'].iloc[-2]
    
    # Buy signal: Fast crosses above slow
    if prev_fast <= prev_slow and curr_fast > curr_slow:
        strength = 0.8
        return (OrderSide.BUY, strength)
    
    # Sell signal: Fast crosses below slow
    if prev_fast >= prev_slow and curr_fast < curr_slow:
        strength = 0.8
        return (OrderSide.SELL, strength)
    
    return None

def macd_strategy(df: pd.DataFrame, config: dict, symbol: str) -> Optional[Tuple[OrderSide, float]]:
    """
    MACD Crossover Strategy
    Buy when MACD line crosses above signal line
    Sell when MACD line crosses below signal line
    """
    fast = config['macd_fast']
    slow = config['macd_slow']
    signal = config['macd_signal']
    
    if len(df) < slow + signal + 5:
        return None
    
    # Calculate MACD
    df['macd'], df['macd_signal'], df['macd_hist'] = calculate_macd(
        df['close'], fast, slow, signal
    )
    
    # Get current and previous values
    curr_macd = df['macd'].iloc[-1]
    curr_signal = df['macd_signal'].iloc[-1]
    prev_macd = df['macd'].iloc[-2]
    prev_signal = df['macd_signal'].iloc[-2]
    
    # Buy signal: MACD crosses above signal
    if prev_macd <= prev_signal and curr_macd > curr_signal:
        # Stronger signal if histogram is positive
        hist_strength = min(1.0, abs(df['macd_hist'].iloc[-1]) / 0.5)
        strength = 0.6 + hist_strength * 0.4
        return (OrderSide.BUY, strength)
    
    # Sell signal: MACD crosses below signal
    if prev_macd >= prev_signal and curr_macd < curr_signal:
        hist_strength = min(1.0, abs(df['macd_hist'].iloc[-1]) / 0.5)
        strength = 0.6 + hist_strength * 0.4
        return (OrderSide.SELL, strength)
    
    return None

def bollinger_bands_strategy(df: pd.DataFrame, config: dict, symbol: str) -> Optional[Tuple[OrderSide, float]]:
    """
    Bollinger Bands Mean Reversion Strategy
    Buy when price touches lower band
    Sell when price touches upper band
    """
    if len(df) < 22:
        return None
    
    # Calculate Bollinger Bands
    df['bb_upper'], df['bb_middle'], df['bb_lower'] = calculate_bollinger_bands(df['close'])
    
    current_price = df['close'].iloc[-1]
    prev_price = df['close'].iloc[-2]
    curr_lower = df['bb_lower'].iloc[-1]
    curr_upper = df['bb_upper'].iloc[-1]
    
    # Buy signal: Price crosses above lower band (bounce)
    if prev_price <= curr_lower and current_price > curr_lower:
        strength = 0.7
        return (OrderSide.BUY, strength)
    
    # Sell signal: Price crosses below upper band (rejection)
    if prev_price >= curr_upper and current_price < curr_upper:
        strength = 0.7
        return (OrderSide.SELL, strength)
    
    return None

def combined_strategy(df: pd.DataFrame, config: dict, symbol: str) -> Optional[Tuple[OrderSide, float]]:
    """
    Combined Multi-Factor Strategy
    Requires multiple indicators to align for a signal
    """
    signals = []
    
    # Get individual signals
    rsi_sig = rsi_strategy(df, config, symbol)
    if rsi_sig:
        signals.append(('rsi', rsi_sig))
    
    macd_sig = macd_strategy(df, config, symbol)
    if macd_sig:
        signals.append(('macd', macd_sig))
    
    sma_sig = sma_crossover_strategy(df, config, symbol)
    if sma_sig:
        signals.append(('sma', sma_sig))
    
    bb_sig = bollinger_bands_strategy(df, config, symbol)
    if bb_sig:
        signals.append(('bb', bb_sig))
    
    if not signals:
        return None
    
    # Count buy/sell signals
    buy_signals = [s for s in signals if s[1][0] == OrderSide.BUY]
    sell_signals = [s for s in signals if s[1][0] == OrderSide.SELL]
    
    # Require at least 2 indicators to align
    if len(buy_signals) >= 2:
        avg_strength = sum(s[1][1] for s in buy_signals) / len(buy_signals)
        return (OrderSide.BUY, min(1.0, avg_strength + 0.2))
    
    if len(sell_signals) >= 2:
        avg_strength = sum(s[1][1] for s in sell_signals) / len(sell_signals)
        return (OrderSide.SELL, min(1.0, avg_strength + 0.2))
    
    return None

def momentum_strategy(df: pd.DataFrame, config: dict, symbol: str) -> Optional[Tuple[OrderSide, float]]:
    """
    Price Momentum Strategy
    Buy on breakout above resistance, sell on breakdown below support
    """
    if len(df) < 20:
        return None
    
    # Calculate recent high/low
    lookback = 10
    recent_high = df['high'].iloc[-lookback:].max()
    recent_low = df['low'].iloc[-lookback:].min()
    
    current_price = df['close'].iloc[-1]
    prev_price = df['close'].iloc[-2]
    
    # Volume confirmation
    avg_volume = df['volume'].iloc[-20:].mean()
    current_volume = df['volume'].iloc[-1]
    volume_confirmation = current_volume > avg_volume * 1.5
    
    # Buy signal: Breakout above recent high with volume
    if prev_price <= recent_high and current_price > recent_high and volume_confirmation:
        return (OrderSide.BUY, 0.85)
    
    # Sell signal: Breakdown below recent low with volume
    if prev_price >= recent_low and current_price < recent_low and volume_confirmation:
        return (OrderSide.SELL, 0.85)
    
    return None

def nr4_strategy(df: pd.DataFrame, config: dict, symbol: str) -> Optional[Tuple[OrderSide, float]]:
    """
    NR4 Breakout Strategy
    Buy when previous bar is NR4 and current bar closes above NR4 high
    Sell when previous bar is NR4 and current bar closes below NR4 low
    """
    lookback = config.get('nr4_lookback', 4)

    # Need at least lookback+1 bars to check previous bar NR4 and current close
    if len(df) < lookback + 1:
        return None

    # Calculate NR4 bars
    nr4_bars = is_nr4_bar(df, lookback)

    # Check if previous bar (not current) was NR4
    if len(df) < 2 or not nr4_bars.iloc[-2]:
        return None

    # Get the NR4 bar (previous bar)
    nr4_high = df['high'].iloc[-2]
    nr4_low = df['low'].iloc[-2]

    # Check breakout condition (current close above NR4 high)
    current_close = df['close'].iloc[-1]
    breakout_buffer = config.get('nr4_breakout_buffer', 0.0)

    if current_close > nr4_high * (1 + breakout_buffer):
        strength = config.get('nr4_signal_strength', 0.8)
        return (OrderSide.BUY, strength)

    # Check breakdown condition (current close below NR4 low)
    if current_close < nr4_low * (1 - breakout_buffer):
        strength = config.get('nr4_signal_strength', 0.8)
        return (OrderSide.SELL, strength)

    return None

# Strategy registry
STRATEGIES = {
    'rsi': rsi_strategy,
    'sma_crossover': sma_crossover_strategy,
    'macd': macd_strategy,
    'bollinger': bollinger_bands_strategy,
    'combined': combined_strategy,
    'momentum': momentum_strategy,
    'nr4': nr4_strategy
}

def get_strategy(name: str):
    """Get a strategy by name"""
    return STRATEGIES.get(name, combined_strategy)
