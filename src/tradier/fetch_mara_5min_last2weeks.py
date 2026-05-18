import os, dotenv, csv
import pandas as pd
from datetime import datetime, timedelta
from pathlib import Path
from lumiwealth_tradier import Tradier

def main():
    dotenv.load_dotenv()
    tradier_acct = os.getenv("tradier_acct")
    tradier_token = os.getenv("tradier_token")
    if not tradier_acct or not tradier_token:
        dotenv.load_dotenv(Path(__file__).parent / ".env")
        tradier_acct = tradier_acct or os.getenv("tradier_acct")
        tradier_token = tradier_token or os.getenv("tradier_token")
    tradier = Tradier(tradier_acct, tradier_token, is_paper=True)
    end_date = datetime.now()
    start_date = end_date - timedelta(days=14)
    data = tradier.market.get_timesales(
        "MARA",
        interval=5,
        start_date=start_date.strftime("%Y-%m-%d"),
        end_date=end_date.strftime("%Y-%m-%d"),
        session_filter="all",
    )
    out_dir = Path("data")
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / "mara_5min_last2weeks.csv"
    if hasattr(data, "to_csv"):
        df = data
        if "datetime" not in getattr(df, "columns", []):
            df = df.reset_index()
        df["datetime"] = pd.to_datetime(df["datetime"]).dt.tz_convert(None)
        df["Date"] = df["datetime"].dt.strftime("%Y-%m-%d")
        df["Time"] = df["datetime"].dt.strftime("%H:%M")
        df["symbol"] = "MARA"
        cols = ["symbol", "Date", "Time"] + [c for c in ["price", "open", "high", "low", "close", "volume", "vwap"] if c in df.columns]
        df[cols].to_csv(out_path, index=False)
    else:
        rows = []
        if isinstance(data, dict):
            rows = data.get("series") or data.get("bars") or []
            if isinstance(rows, dict):
                rows = [rows]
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
                    "MARA",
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
    print(str(out_path))

if __name__ == "__main__":
    main()

