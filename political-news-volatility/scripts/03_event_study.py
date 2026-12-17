"""Event study: what happens to each ETF on the most negative / most positive political-news days?
Extreme days = bottom / top 5% of each actor's sentiment. Day 0 = first trading day the news can affect.
Volatility is measured as the absolute daily move, compared with all other days.
Significance: block-free bootstrap of random days (5,000 draws)."""
import pandas as pd, numpy as np, json, pathlib
ROOT = pathlib.Path(__file__).resolve().parents[1]
rng = np.random.default_rng(42)
ret = pd.read_csv(ROOT / "data/local/returns.csv", parse_dates=["date"])
s = pd.read_csv(ROOT / "data/news_shocks.csv", parse_dates=["date"])
R = ret.pivot(index="date", columns="ticker", values="ret_pct")
Z = s.pivot(index="date", columns="actor", values="sentiment_z").reindex(R.index)
rows = []
for a in Z.columns:
    z = Z[a]; lo, hi = z.quantile(.05), z.quantile(.95)
    for kind, mask in [("negative", z <= lo), ("positive", z >= hi)]:
        idx = np.where(mask.values)[0]
        for t in R.columns:
            r = R[t].values; n = len(r)
            absr = np.abs(r); base_abs = np.nanmean(absr); base_ret = np.nanmean(r)
            d0 = idx[idx < n]
            d03 = [i for i in idx if i + 3 < n]
            ev_abs = np.nanmean(absr[d0]); ev_ret = np.nanmean(r[d0])
            car = np.nanmean([r[i:i+4].sum() - 4 * base_ret for i in d03])
            # bootstrap: same number of random days
            bs_abs = np.array([np.nanmean(absr[rng.integers(0, n, len(d0))]) for _ in range(5000)])
            bs_ret = np.array([np.nanmean(r[rng.integers(0, n, len(d0))]) for _ in range(5000)])
            rows.append({"actor": a, "news": kind, "ticker": t, "n_days": len(d0),
                "move_day0_pct": ev_ret - base_ret,
                "p_move": float(min(1, 2 * min((bs_ret >= ev_ret).mean(), (bs_ret <= ev_ret).mean()))),
                "vol_change_day0_pct": (ev_abs / base_abs - 1) * 100,
                "p_vol": float(min(1, 2 * min((bs_abs >= ev_abs).mean(), (bs_abs <= ev_abs).mean()))),
                "cum_move_day0_3_pct": car})
es = pd.DataFrame(rows)
es.to_csv(ROOT / "data/event_study.csv", index=False)
pd.set_option("display.width", 200)
print(es.round(3).to_string(index=False))
