import os, dotenv, csv, re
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
    start_date = end_date - timedelta(days=90)
    session = "open"
    chunk_days = 35
    out_dir = Path("data")
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / "mara_5min_last3months.csv"
    frames = []
    cur_start = start_date
    while cur_start < end_date:
        cur_end = min(cur_start + timedelta(days=chunk_days), end_date)
        try:
            data = tradier.market.get_timesales(
                "MARA",
                interval=5,
                start_date=cur_start.strftime("%Y-%m-%d"),
                end_date=cur_end.strftime("%Y-%m-%d"),
                session_filter=session,
            )
        except Exception as e:
            m = re.search(r"on or after (\d{4}-\d{2}-\d{2})", str(e))
            if m:
                cur_start = datetime.strptime(m.group(1), "%Y-%m-%d")
                continue
            break
        if hasattr(data, "to_csv"):
            df = data
            if "datetime" not in getattr(df, "columns", []):
                df = df.reset_index()
            frames.append(df.copy())
        else:
            rows = []
            if isinstance(data, dict):
                rows = data.get("series") or data.get("bars") or []
                if isinstance(rows, dict):
                    rows = [rows]
            elif isinstance(data, list):
                rows = data
            if rows:
                frames.append(pd.DataFrame(rows))
        cur_start = cur_end
    if frames:
        df = pd.concat(frames, ignore_index=True)
        if "datetime" in df.columns:
            df["datetime"] = pd.to_datetime(df["datetime"]).dt.tz_convert(None)
        elif {"Date", "Time"}.issubset(df.columns):
            df["datetime"] = pd.to_datetime(df["Date"] + " " + df["Time"])
        else:
            if "time" in df.columns:
                df["datetime"] = pd.to_datetime(df["time"])
            else:
                df["datetime"] = pd.to_datetime(df["date"] if "date" in df.columns else datetime.now())
        df["Date"] = df["datetime"].dt.strftime("%Y-%m-%d")
        df["Time"] = df["datetime"].dt.strftime("%H:%M")
        df["symbol"] = "MARA"
        cols = ["symbol", "Date", "Time"]
        for c in ["price", "open", "high", "low", "close", "volume", "vwap"]:
            if c in df.columns:
                cols.append(c)
        df = df.sort_values("datetime").drop_duplicates(subset=["datetime"])
        df[cols].to_csv(out_path, index=False)
    else:
        with out_path.open("w", newline="") as f:
            w = csv.writer(f)
            w.writerow(["symbol", "Date", "Time", "price", "open", "high", "low", "close", "volume", "vwap"])
    print(str(out_path))

if __name__ == "__main__":
    main()

