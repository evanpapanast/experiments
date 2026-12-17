"""Extra diagnostics NOT in the analysis plan (labelled as such in the report):
1. HAR-X at h = 1 without the COVID crash (Feb-Apr 2020), to explain the stage-1 vs stage-2 difference for EU news.
2. Stability of the EU positive-news return drift: 15-day forward return after EU positive news days vs. all days,
   in 2017-2021 and 2022-2026 separately."""
import pandas as pd, numpy as np, pathlib, warnings
import statsmodels.api as sm
warnings.filterwarnings("ignore")
ROOT = pathlib.Path(__file__).resolve().parents[1]
ret = pd.read_csv(ROOT / "data/local/returns.csv", parse_dates=["date"]); s = pd.read_csv(ROOT / "data/news_shocks.csv", parse_dates=["date"])
Y = np.log(ret.pivot(index="date", columns="ticker", values="rv_pct")); R = ret.pivot(index="date", columns="ticker", values="ret_pct")
Z = s.pivot(index="date", columns="actor", values="sentiment_z").reindex(Y.index)
N = pd.DataFrame(index=Y.index)
for a in ["US", "EU", "CN", "RU"]:
    N[f"{a}_neg"] = (Z[a] <= Z[a].quantile(.05)).astype(float); N[f"{a}_pos"] = (Z[a] >= Z[a].quantile(.95)).astype(float)
covid = (Y.index >= "2020-02-15") & (Y.index <= "2020-04-30")
rows = []
for tk in Y.columns:
    y, r = Y[tk], R[tk]
    C = pd.DataFrame({"d": y.shift(1), "w": y.shift(1).rolling(5).mean(), "m": y.shift(1).rolling(22).mean(), "lev": r.shift(1).clip(upper=0)})
    for sample, keep in [("all days", np.ones(len(y), bool)), ("excl. COVID crash", ~covid)]:
        df = pd.concat([y.rename("y"), C, N], axis=1)[keep].dropna()
        m = sm.OLS(df.y, sm.add_constant(df.drop(columns="y"))).fit(cov_type="HAC", cov_kwds={"maxlags": 5})
        for c in N.columns:
            rows.append({"check": "HAR-X h=1", "ticker": tk, "actor": c[:2], "news": "negative" if c.endswith("neg") else "positive",
                         "sample": sample, "value": (np.exp(m.params[c]) - 1) * 100, "p": m.pvalues[c]})
    f = sum(r.shift(-k) for k in range(16)); d = Z.EU >= Z.EU.quantile(.95)
    for sample, keep in [("2017-2021", Y.index.year <= 2021), ("2022-2026", Y.index.year >= 2022)]:
        k = pd.Series(keep, index=Y.index)
        rows.append({"check": "EU positive: 15-day return gap (pp)", "ticker": tk, "actor": "EU", "news": "positive", "sample": sample,
                     "value": f[d & k].mean() - f[k].mean(), "p": np.nan})
out = pd.DataFrame(rows); out.to_csv(ROOT / "data/stage2_diagnostics.csv", index=False)
pd.set_option("display.width", 200)
h = out[(out.check == "HAR-X h=1") & (out.actor.isin(["EU", "CN"])) & (out.news == "negative")]
print(h.pivot_table(index=["actor", "ticker"], columns="sample", values=["value", "p"]).round(3))
print(out[out.check.str.startswith("EU")].round(2).to_string(index=False))
