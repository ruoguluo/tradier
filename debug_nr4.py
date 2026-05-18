#!/usr/bin/env python3
"""
Debug NR4 strategy
"""

import pandas as pd
import numpy as np
from pathlib import Path
import sys

# Add src to path
sys.path.insert(0, str(Path(__file__).parent / "src" / "tradier"))

from strategies import is_nr4_bar, nr4_strategy
from trading_engine import OrderSide

# Create simpler test data
def create_test_data():
    """Create clear NR4 pattern"""
    # 10 bars, make bar 7 NR4
    data = {
        'open': [100, 101, 102, 103, 104, 105, 106, 107, 108, 109],
        'high': [101, 102, 103, 104, 105, 106, 107, 108, 109, 110],
        'low':  [99, 100, 101, 102, 103, 104, 105, 106, 107, 108],
        'close': [100.5, 101.5, 102.5, 103.5, 104.5, 105.5, 106.5, 107.5, 108.5, 109.5],
        'volume': [1000]*10
    }
    
    # Make bar 7 NR4 (index 7)
    data['high'][7] = 108  # Bar 7 high
    data['low'][7] = 107   # Bar 7 low, range=1
    
    # Bars 4,5,6 have larger ranges
    data['high'][4] = 105
    data['low'][4] = 103   # range=2
    
    data['high'][5] = 106
    data['low'][5] = 104   # range=2
    
    data['high'][6] = 107
    data['low'][6] = 105   # range=2
    
    df = pd.DataFrame(data)
    return df

print("Creating test data...")
df = create_test_data()
print("DataFrame shape:", df.shape)

# Check ranges
ranges = df['high'] - df['low']
print("\nRanges:")
for i, r in enumerate(ranges):
    print(f"  Bar {i}: high={df.loc[i, 'high']:.1f}, low={df.loc[i, 'low']:.1f}, range={r:.1f}")

# Check NR4
nr4 = is_nr4_bar(df, lookback=4)
print("\nNR4 bars:")
for i, is_nr in enumerate(nr4):
    if is_nr:
        print(f"  Bar {i} is NR4")

# Test strategy on different slices
config = {
    'nr4_lookback': 4,
    'nr4_breakout_buffer': 0.0,
    'nr4_signal_strength': 0.8
}

print("\nTesting strategy on different window sizes:")
for end_idx in range(5, 10):
    df_slice = df.iloc[:end_idx+1]
    print(f"\nUsing bars 0-{end_idx} (len={len(df_slice)})")
    
    if len(df_slice) >= 2:
        print(f"  Bar {end_idx-1} (prev): high={df_slice.iloc[-2]['high']:.1f}, low={df_slice.iloc[-2]['low']:.1f}, range={df_slice.iloc[-2]['high'] - df_slice.iloc[-2]['low']:.1f}")
        print(f"  Bar {end_idx} (curr): close={df_slice.iloc[-1]['close']:.1f}")
    
    signal = nr4_strategy(df_slice, config, "TEST")
    if signal:
        side, strength = signal
        print(f"  Signal: {side.value} strength={strength}")
    else:
        print(f"  No signal")

# Now test with modified data where bar 8 is NR4
print("\n\n--- Testing with bar 8 as NR4 ---")
df2 = df.copy()
# Make bar 8 NR4 (range=1), bars 5,6,7 have range=2
df2.loc[8, 'high'] = 109
df2.loc[8, 'low'] = 108   # range=1

# Ensure bars 5,6,7 have larger ranges
df2.loc[5, 'high'] = 106
df2.loc[5, 'low'] = 104   # range=2

df2.loc[6, 'high'] = 107
df2.loc[6, 'low'] = 105   # range=2

df2.loc[7, 'high'] = 108
df2.loc[7, 'low'] = 106   # range=2

# Make bar 9 close above bar 8 high
df2.loc[9, 'close'] = 109.1  # Above bar 8 high of 109

print("Modified DataFrame ranges:")
ranges2 = df2['high'] - df2['low']
for i in range(5, 10):
    print(f"  Bar {i}: high={df2.loc[i, 'high']:.1f}, low={df2.loc[i, 'low']:.1f}, range={ranges2[i]:.1f}")

nr4_2 = is_nr4_bar(df2, lookback=4)
print("\nNR4 bars in modified data:")
for i, is_nr in enumerate(nr4_2):
    if is_nr:
        print(f"  Bar {i} is NR4")

# Test strategy on full modified data
signal = nr4_strategy(df2, config, "TEST")
if signal:
    side, strength = signal
    print(f"\nSignal generated: {side.value} strength={strength}")
    print("✓ Test passed!")
else:
    print("\nNo signal generated")
    print("✗ Test failed")