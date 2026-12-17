"""Load the four Nasdaq.com daily price files, check data quality, compute daily % returns."""
import pandas as pd, numpy as np, json, pathlib
ROOT = pathlib.Path(__file__).resolve().parents[1]
TICKERS = {"vt": "VT (global, proxy for VWCE)", "spy": "SPY (US)", "vgk": "VGK (Europe)", "mchi": "MCHI (China)"}
checks, frames = [], []
for t in TICKERS:
    df = pd.read_csv(ROOT / f"data/local/prices/{t}_nasdaq.csv")
    df["date"] = pd.to_datetime(df["Date"], format="%m/%d/%Y")
    for c in ["Close/Last", "Open", "High", "Low"]:
        df[c] = pd.to_numeric(df[c].astype(str).str.replace("$", "", regex=False))
    df = df.sort_values("date").rename(columns={"Close/Last": "close"})
    r = np.log(df["close"]).diff() * 100
    stale = (df["close"].diff() == 0).rolling(3).sum().eq(3).sum()
    c = {"ticker": t.upper(), "rows": len(df), "first": str(df.date.min().date()), "last": str(df.date.max().date()),
         "duplicate_dates": int(df.date.duplicated().sum()),
         "non_positive_prices": int((df[["close", "Open", "High", "Low"]] <= 0).sum().sum()),
         "high_below_low": int((df.High < df.Low).sum()),
         "gaps_over_4_days": int((df.date.diff().dt.days > 4).sum()),
         "moves_over_10pct": int((r.abs() > 10).sum()),
         "stale_3day_runs": int(stale)}
    c["pass"] = all(c[k] == 0 for k in ["duplicate_dates", "non_positive_prices", "high_below_low", "stale_3day_runs"])
    checks.append(c)
    # Range volatility (% per day): overnight gap + Garman-Klass intraday range, so news that lands while
    # US markets are closed (Europe, Asia) is captured too; floored at 0.05% to allow logs
    on2 = np.log(df.Open / df.close.shift(1)) ** 2
    gk = 0.5 * np.log(df.High / df.Low) ** 2 - (2 * np.log(2) - 1) * np.log(df.close / df.Open) ** 2
    c["zero_or_negative_range_days"] = int((gk <= 0).sum())
    frames.append(pd.DataFrame({"date": df.date, "ticker": t.upper(), "close": df.close, "ret_pct": r,
                                "rv_pct": np.sqrt(on2 + gk.clip(lower=0)) * 100}))
px = pd.concat(frames).dropna(subset=["ret_pct"])
px["rv_pct"] = px.rv_pct.clip(lower=0.05)
px.to_csv(ROOT / "data/local/returns.csv", index=False)
json.dump(checks, open(ROOT / "data/price_quality.json", "w"), indent=2)
print(pd.DataFrame(checks).to_string(index=False))
big = px[px.ret_pct.abs() > 7].sort_values("ret_pct")
print("\nLargest daily moves (sanity check against known market events):\n", big.head(12).to_string(index=False))
