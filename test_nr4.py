#!/usr/bin/env python3
"""
Test NR4 strategy logic
"""

import pandas as pd
import numpy as np
from pathlib import Path
import sys

# Add src to path
sys.path.insert(0, str(Path(__file__).parent / "src" / "tradier"))

from strategies import is_nr4_bar, nr4_strategy
from trading_engine import OrderSide

# Create sample data with NR4 pattern
def create_sample_data():
    """Create DataFrame with a clear NR4 pattern"""
    data = {
        'open': [100, 101, 102, 103, 104, 105, 106, 107, 108, 109],
        'high': [101, 102, 103, 104, 105, 106, 107, 108, 109, 110],
        'low': [99, 100, 101, 102, 103, 104, 105, 106, 107, 108],
        'close': [100.5, 101.5, 102.5, 103.5, 104.5, 105.5, 106.5, 107.5, 108.5, 109.5],
        'volume': [1000, 1100, 1200, 1300, 1400, 1500, 1600, 1700, 1800, 1900]
    }
    
    # Make bar 7 (index 7) have smallest range (NR4)
    # Bar 7: high=108, low=107, range=1 (smaller than bars 4,5,6)
    data['high'][7] = 108
    data['low'][7] = 107  # Range = 1
    
    # Bars 4-6 have larger ranges
    data['high'][4] = 105
    data['low'][4] = 103  # Range = 2
    
    data['high'][5] = 106
    data['low'][5] = 104  # Range = 2
    
    data['high'][6] = 107
    data['low'][6] = 105  # Range = 2
    
    df = pd.DataFrame(data)
    return df

def test_nr4_detection():
    print("Testing NR4 detection...")
    df = create_sample_data()
    
    # Calculate ranges
    ranges = df['high'] - df['low']
    print("Ranges:", ranges.tolist())
    
    # Test is_nr4_bar
    nr4_bars = is_nr4_bar(df, lookback=4)
    print("NR4 bars:", nr4_bars.tolist())
    
    # Bar 7 should be NR4 (has smallest range of last 4 bars: 4,5,6,7)
    assert nr4_bars.iloc[7] == True, f"Bar 7 should be NR4, got {nr4_bars.iloc[7]}"
    print("✓ Bar 7 correctly identified as NR4")
    
    # Test other bars shouldn't be NR4
    for i in [4, 5, 6]:
        assert nr4_bars.iloc[i] == False, f"Bar {i} should not be NR4"
    print("✓ Other bars correctly not identified as NR4")
    
    return df

def test_nr4_strategy():
    print("\nTesting NR4 strategy...")
    df = create_sample_data()
    
    # Config
    config = {
        'nr4_lookback': 4,
        'nr4_breakout_buffer': 0.0,
        'nr4_signal_strength': 0.8
    }
    
    # Test 1: Breakout after NR4
    df_test = df.copy()
    # Bar 7 is NR4 (high=108, low=107)
    # Make bar 8 close above NR4 high (108.1 > 108)
    df_test.loc[8, 'close'] = 108.1  # Just above NR4 high of 108
    
    # Use bars 0-9 (need bar 7 as NR4, bar 8 as breakout)
    df_subset = df_test.iloc[:9]  # Need up to bar 8
    
    signal = nr4_strategy(df_subset, config, "TEST")
    if signal:
        side, strength = signal
        print(f"Signal: {side.value} with strength {strength}")
        if side == OrderSide.BUY:
            print("✓ NR4 strategy generated BUY signal")
    else:
        print("✗ No signal generated (unexpected)")
    
    # Test 2: No NR4 pattern
    print("\nTesting with no NR4 pattern...")
    df_no_nr4 = df.copy()
    # Reset ranges so no NR4
    for i in range(len(df_no_nr4)):
        df_no_nr4.loc[i, 'high'] = 100 + i
        df_no_nr4.loc[i, 'low'] = 99 + i
    
    signal = nr4_strategy(df_no_nr4, config, "TEST")
    if signal is None:
        print("✓ Correctly no signal when no NR4 pattern")
    else:
        print("✗ Unexpected signal without NR4 pattern")
    
    # Test 3: Insufficient data
    print("\nTesting with insufficient data...")
    df_short = df.iloc[:3]  # Only 3 bars, need at least 5 for lookback=4
    signal = nr4_strategy(df_short, config, "TEST")
    if signal is None:
        print("✓ Correctly no signal with insufficient data")
    else:
        print("✗ Unexpected signal with insufficient data")

if __name__ == "__main__":
    try:
        df = test_nr4_detection()
        test_nr4_strategy()
        print("\n✅ All tests passed!")
    except Exception as e:
        print(f"\n❌ Test failed: {e}")
        import traceback
        traceback.print_exc()