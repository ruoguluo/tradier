import pandas as pd
import numpy as np
from pathlib import Path

def calculate_sma(df, period, column='close'):
    """Simple Moving Average"""
    return df[column].rolling(window=period).mean()

def calculate_ema(df, period, column='close'):
    """Exponential Moving Average"""
    return df[column].ewm(span=period, adjust=False).mean()

def calculate_rsi(df, period=14, column='close'):
    """Relative Strength Index"""
    delta = df[column].diff()
    gain = (delta.where(delta > 0, 0)).rolling(window=period).mean()
    loss = (-delta.where(delta < 0, 0)).rolling(window=period).mean()
    rs = gain / loss
    return 100 - (100 / (1 + rs))

def calculate_macd(df, fast=12, slow=26, signal=9, column='close'):
    """MACD (Moving Average Convergence Divergence)"""
    ema_fast = df[column].ewm(span=fast, adjust=False).mean()
    ema_slow = df[column].ewm(span=slow, adjust=False).mean()
    macd_line = ema_fast - ema_slow
    signal_line = macd_line.ewm(span=signal, adjust=False).mean()
    histogram = macd_line - signal_line
    return macd_line, signal_line, histogram

def calculate_bollinger_bands(df, period=20, std_dev=2, column='close'):
    """Bollinger Bands"""
    sma = df[column].rolling(window=period).mean()
    std = df[column].rolling(window=period).std()
    upper_band = sma + (std * std_dev)
    lower_band = sma - (std * std_dev)
    return upper_band, sma, lower_band

def calculate_atr(df, period=14):
    """Average True Range"""
    high_low = df['high'] - df['low']
    high_close = np.abs(df['high'] - df['close'].shift())
    low_close = np.abs(df['low'] - df['close'].shift())
    ranges = pd.concat([high_low, high_close, low_close], axis=1)
    true_range = np.max(ranges, axis=1)
    return true_range.rolling(window=period).mean()

def calculate_volume_sma(df, period=20):
    """Volume Moving Average"""
    return df['volume'].rolling(window=period).mean()

def main():
    data_path = Path("data/spy_5min_last5days.csv")
    if not data_path.exists():
        print(f"Error: {data_path} not found. Run fetch_spy_5min_last5days.py first.")
        return
    
    df = pd.read_csv(data_path)
    print(f"Loaded {len(df)} rows of data")
    
    # Ensure datetime column exists for sorting
    df['datetime'] = pd.to_datetime(df['Date'] + ' ' + df['Time'])
    df = df.sort_values('datetime').reset_index(drop=True)
    
    # Moving Averages
    print("Calculating moving averages...")
    df['sma_20'] = calculate_sma(df, 20)  # 20 periods ≈ 1.67 hours
    df['sma_50'] = calculate_sma(df, 50)  # 50 periods ≈ 4.17 hours
    df['sma_78'] = calculate_sma(df, 78)  # 78 periods ≈ 1 trading day
    df['ema_12'] = calculate_ema(df, 12)
    df['ema_26'] = calculate_ema(df, 26)
    
    # Momentum Indicators
    print("Calculating RSI...")
    df['rsi_14'] = calculate_rsi(df, 14)
    
    print("Calculating MACD...")
    df['macd'], df['macd_signal'], df['macd_hist'] = calculate_macd(df)
    
    # Volatility
    print("Calculating Bollinger Bands...")
    df['bb_upper'], df['bb_middle'], df['bb_lower'] = calculate_bollinger_bands(df)
    df['bb_width'] = (df['bb_upper'] - df['bb_lower']) / df['bb_middle']
    df['bb_percent'] = (df['close'] - df['bb_lower']) / (df['bb_upper'] - df['bb_lower'])
    
    print("Calculating ATR...")
    df['atr_14'] = calculate_atr(df)
    
    # Volume
    print("Calculating volume indicators...")
    df['volume_sma_20'] = calculate_volume_sma(df, 20)
    df['volume_ratio'] = df['volume'] / df['volume_sma_20']
    
    # Price action
    df['price_change'] = df['close'].pct_change()
    df['price_change_abs'] = df['close'] - df['close'].shift(1)
    
    # Drop temporary datetime column and save
    df = df.drop(columns=['datetime'])
    
    out_path = Path("data/spy_5min_last5days_with_indicators.csv")
    df.to_csv(out_path, index=False)
    print(f"\nSaved to: {out_path}")
    
    # Print summary stats
    print("\n" + "="*50)
    print("INDICATOR SUMMARY (Latest Values)")
    print("="*50)
    latest = df.iloc[-1]
    print(f"Latest Close: ${latest['close']:.2f}")
    print(f"Latest Volume: {latest['volume']:,.0f}")
    print()
    print("Moving Averages:")
    print(f"  SMA 20: ${latest['sma_20']:.2f}")
    print(f"  SMA 50: ${latest['sma_50']:.2f}")
    print(f"  EMA 12: ${latest['ema_12']:.2f}")
    print(f"  EMA 26: ${latest['ema_26']:.2f}")
    print()
    print("Momentum:")
    print(f"  RSI(14): {latest['rsi_14']:.2f} {'(Overbought)' if latest['rsi_14'] > 70 else '(Oversold)' if latest['rsi_14'] < 30 else '(Neutral)'}")
    print(f"  MACD: {latest['macd']:.4f}")
    print(f"  MACD Signal: {latest['macd_signal']:.4f}")
    print(f"  MACD Hist: {latest['macd_hist']:.4f}")
    print()
    print("Volatility:")
    print(f"  ATR(14): ${latest['atr_14']:.2f}")
    print(f"  BB Width: {latest['bb_width']:.4f}")
    print(f"  BB %B: {latest['bb_percent']:.4f}")
    print()
    print("Volume:")
    print(f"  Volume SMA(20): {latest['volume_sma_20']:,.0f}")
    print(f"  Volume Ratio: {latest['volume_ratio']:.2f}x")

if __name__ == "__main__":
    main()
