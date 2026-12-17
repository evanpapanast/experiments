"""Robustness: are moves on extreme news days bigger than what the market's own recent volatility already predicted?
Raw volatility change   = average |move| on those days vs all days.
Adjusted change         = average |move| / GARCH-expected volatility (no-news model) on those days vs all days.
Also tests 'attention' (unusually many news mentions) and excludes the COVID crash (Feb-Apr 2020)."""
import pandas as pd, numpy as np, pathlib
import garch_core as gx
ROOT = pathlib.Path(__file__).resolve().parents[1]
rng = np.random.default_rng(7)
ret = pd.read_csv(ROOT / "data/local/returns.csv", parse_dates=["date"])
s = pd.read_csv(ROOT / "data/news_shocks.csv", parse_dates=["date"])
R = ret.pivot(index="date", columns="ticker", values="ret_pct")
Z = s.pivot(index="date", columns="actor", values="sentiment_z").reindex(R.index)
A = s.pivot(index="date", columns="actor", values="attention_z").reindex(R.index)
covid = (R.index >= "2020-02-15") & (R.index <= "2020-04-30")
rows = []
for tk in R.columns:
    r = R[tk].values.astype(float)
    fitres, s0 = gx.fit(r, np.zeros((len(r), 0)))
    u = gx.unpack(fitres.x, 0); s2, e = gx.filt(r, np.zeros((len(r), 0)), *u[:7], s0)
    absr, stdz = np.abs(r), np.abs(e) / np.sqrt(s2)
    for a in Z.columns:
        for kind, m in [("negative tone", Z[a] <= Z[a].quantile(.05)), ("positive tone", Z[a] >= Z[a].quantile(.95)),
                        ("high attention", A[a] >= A[a].quantile(.95))]:
            for sample, keep in [("all days", np.ones(len(r), bool)), ("excl. COVID crash", ~covid)]:
                idx = np.where(m.values & keep)[0]; pool = np.where(keep)[0]
                def chg(x): return (x[idx].mean() / x[pool].mean() - 1) * 100
                def pval(x):
                    obs = x[idx].mean(); bs = np.array([x[rng.choice(pool, len(idx))].mean() for _ in range(4000)])
                    return float(min(1, 2 * min((bs >= obs).mean(), (bs <= obs).mean())))
                rows.append({"ticker": tk, "actor": a, "news": kind, "sample": sample, "n_days": len(idx),
                             "raw_vol_change_pct": chg(absr), "p_raw": pval(absr),
                             "adjusted_vol_change_pct": chg(stdz), "p_adjusted": pval(stdz)})
rb = pd.DataFrame(rows); rb.to_csv(ROOT / "data/robustness.csv", index=False)
pd.set_option("display.width", 220)
print(rb[rb.ticker == "VT"].round(3).to_string(index=False))
print("\nAdjusted effects with p<0.05 (any ETF):\n", rb[rb.p_adjusted < .05].round(3).to_string(index=False))
