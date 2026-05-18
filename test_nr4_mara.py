#!/usr/bin/env python3
"""
Test NR4 strategy against real MARA data
"""

import pandas as pd
import numpy as np
from pathlib import Path
import sys

# Add src to path
sys.path.insert(0, str(Path(__file__).parent / "src" / "tradier"))

from strategies import is_nr4_bar, nr4_strategy
from trading_engine import OrderSide


def load_mara_data():
    """Load MARA 5min data from CSV"""
    data_path = Path(__file__).parent / "data" / "mara_5min_last2weeks.csv"
    df = pd.read_csv(data_path)
    
    # Combine Date and Time into datetime index
    df['datetime'] = pd.to_datetime(df['Date'] + ' ' + df['Time'])
    df.set_index('datetime', inplace=True)
    
    # Ensure required columns exist
    required_cols = ['open', 'high', 'low', 'close', 'volume']
    for col in required_cols:
        if col not in df.columns:
            raise ValueError(f"Missing required column: {col}")
    
    print(f"Loaded {len(df)} rows of MARA data")
    print(f"Date range: {df.index[0]} to {df.index[-1]}")
    print(f"Price range: ${df['low'].min():.2f} - ${df['high'].max():.2f}")
    
    return df


def test_nr4_on_mara():
    """Test NR4 strategy on real MARA data"""
    print("=" * 60)
    print("Testing NR4 Strategy on MARA 5min Data")
    print("=" * 60)
    
    df = load_mara_data()
    
    # Config
    config = {
        'nr4_lookback': 4,
        'nr4_breakout_buffer': 0.0,
        'nr4_signal_strength': 0.8
    }
    
    # Find all NR4 bars
    print("\n--- Finding NR4 Bars ---")
    nr4_bars = is_nr4_bar(df, lookback=4)
    nr4_indices = df[nr4_bars].index.tolist()
    
    print(f"Found {len(nr4_indices)} NR4 bars out of {len(df)} total bars")
    
    if len(nr4_indices) > 0:
        print("\nFirst 10 NR4 bars:")
        for i, idx in enumerate(nr4_indices[:10]):
            row = df.loc[idx]
            range_val = row['high'] - row['low']
            print(f"  {idx}: O={row['open']:.2f} H={row['high']:.2f} L={row['low']:.2f} C={row['close']:.2f} Range={range_val:.3f}")
    
    # Test sliding window strategy
    print("\n--- Testing Sliding Window Strategy ---")
    signals = []
    window_size = 20  # Test with 20-bar windows
    
    for i in range(window_size, len(df)):
        window = df.iloc[i-window_size:i]
        signal = nr4_strategy(window, config, "MARA")
        
        if signal:
            side, strength = signal
            timestamp = window.index[-1]
            price = window['close'].iloc[-1]
            signals.append({
                'timestamp': timestamp,
                'side': side.value,
                'strength': strength,
                'price': price
            })
    
    print(f"Found {len(signals)} NR4 breakout signals")
    
    if signals:
        print("\nAll signals:")
        for sig in signals:
            print(f"  {sig['timestamp']}: {sig['side'].upper()} @ ${sig['price']:.2f} (strength: {sig['strength']})")
    else:
        print("\nNo breakout signals found. This could mean:")
        print("  - No NR4 patterns followed by breakouts in this dataset")
        print("  - The breakout buffer is too strict")
        print("  - The lookback window needs adjustment")
    
    # Analyze ranges
    print("\n--- Range Analysis ---")
    df['range'] = df['high'] - df['low']
    print(f"Average range: ${df['range'].mean():.4f}")
    print(f"Median range: ${df['range'].median():.4f}")
    print(f"Min range: ${df['range'].min():.4f}")
    print(f"Max range: ${df['range'].max():.4f}")
    
    # Show distribution of ranges for NR4 bars
    if len(nr4_indices) > 0:
        nr4_ranges = df.loc[nr4_indices, 'range']
        print(f"\nNR4 bar ranges:")
        print(f"  Average: ${nr4_ranges.mean():.4f}")
        print(f"  Min: ${nr4_ranges.min():.4f}")
        print(f"  Max: ${nr4_ranges.max():.4f}")
    
    print("\n" + "=" * 60)
    print("Test Complete")
    print("=" * 60)
    
    return signals


if __name__ == "__main__":
    try:
        signals = test_nr4_on_mara()
        
        if signals:
            print(f"\n✅ Found {len(signals)} valid NR4 breakout signals")
        else:
            print("\n⚠️  No NR4 breakout signals found in the dataset")
            
    except Exception as e:
        print(f"\n❌ Test failed: {e}")
        import traceback
        traceback.print_exc()
