import os, dotenv, csv
import pandas as pd
from datetime import datetime, timedelta
from pathlib import Path
from lumiwealth_tradier import Tradier

def get_last_n_trading_days(n=5):
    """Get the last n trading days (excluding weekends)."""
    trading_days = []
    current = datetime.now()
    while len(trading_days) < n:
        # Skip weekends (5=Saturday, 6=Sunday)
        if current.weekday() < 5:
            trading_days.append(current.strftime("%Y-%m-%d"))
        current -= timedelta(days=1)
    return trading_days[::-1]  # Return in chronological order

def main():
    dotenv.load_dotenv()
    tradier_acct = os.getenv("tradier_acct")
    tradier_token = os.getenv("tradier_token")
    if not tradier_acct or not tradier_token:
        dotenv.load_dotenv(Path(__file__).parent / ".env")
        tradier_acct = tradier_acct or os.getenv("tradier_acct")
        tradier_token = tradier_token or os.getenv("tradier_token")
    
    if not tradier_acct or not tradier_token:
        print("Error: tradier_acct and tradier_token must be set in environment or .env file")
        return
    
    tradier = Tradier(tradier_acct, tradier_token, is_paper=True)
    
    # Get last 5 trading days
    trading_days = get_last_n_trading_days(5)
    start_date = trading_days[0]
    end_date = trading_days[-1]
    
    print(f"Fetching 5-min SPY data from {start_date} to {end_date}")
    
    data = tradier.market.get_timesales(
        "SPY",
        interval=5,
        start_date=start_date,
        end_date=end_date,
        session_filter="all",
    )
    
    out_dir = Path("data")
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / "spy_5min_last5days.csv"
    
    if hasattr(data, "to_csv"):
        df = data
        if "datetime" not in getattr(df, "columns", []):
            df = df.reset_index()
        df["datetime"] = pd.to_datetime(df["datetime"]).dt.tz_convert(None)
        df["Date"] = df["datetime"].dt.strftime("%Y-%m-%d")
        df["Time"] = df["datetime"].dt.strftime("%H:%M")
        df["symbol"] = "SPY"
        cols = ["symbol", "Date", "Time"] + [c for c in ["price", "open", "high", "low", "close", "volume", "vwap"] if c in df.columns]
        df[cols].to_csv(out_path, index=False)
    else:
        rows = []
        if isinstance(data, dict):
            rows = data.get("series") or data.get("bars") or []
        elif isinstance(data, list):
            rows = data
        with out_path.open("w", newline="") as f:
            w = csv.writer(f)
            w.writerow(["symbol", "Date", "Time", "price", "open", "high", "low", "close", "volume", "vwap"])
            for r in rows:
                ts_raw = r.get("datetime") or r.get("time")
                try:
                    ts = pd.to_datetime(ts_raw).tz_convert(None)
                except Exception:
                    ts = pd.to_datetime(ts_raw)
                date_str = ts.strftime("%Y-%m-%d")
                time_str = ts.strftime("%H:%M")
                w.writerow([
                    "SPY",
                    date_str,
                    time_str,
                    r.get("price"),
                    r.get("open"),
                    r.get("high"),
                    r.get("low"),
                    r.get("close"),
                    r.get("volume"),
                    r.get("vwap"),
                ])
    
    print(f"Saved to: {out_path}")
    
    # Print summary
    if hasattr(data, "shape"):
        print(f"Total rows: {data.shape[0]}")
    elif isinstance(data, (list, dict)):
        rows = data if isinstance(data, list) else (data.get("series") or data.get("bars") or [])
        print(f"Total rows: {len(rows)}")

if __name__ == "__main__":
    main()
