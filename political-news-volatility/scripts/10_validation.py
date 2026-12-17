"""Validation of the results (added after the user asked how reliable they are; not in the original plan).
1. Signal check: does the news signal flag well-known market-moving announcements?
2. Power: smallest effect the HAR-X model could reliably detect (80% power, 5% test) for each actor and ETF.
3. Placebo: news days shuffled in random 20-day blocks, 500 times -> how often does the model find a "clear" effect by chance?
4. Injection: add a known +20% volatility effect on US negative news days and check the model finds it.
5. Timing: news of the previous day (announcements after the US close) instead of the same day.
6. Targeted signal: "economic-policy activity" per actor (sanctions, embargoes, economic threats and economic
   cooperation, from sql/02_gdelt_daily_econ_policy.sql): does it flag the known trade announcements, and do its
   5% busiest days go with higher volatility (HAR-X, h = 1)?"""
import pandas as pd, numpy as np, pathlib, warnings
import statsmodels.api as sm
warnings.filterwarnings("ignore")
ROOT = pathlib.Path(__file__).resolve().parents[1]
rng = np.random.default_rng(11)
ret = pd.read_csv(ROOT / "data/local/returns.csv", parse_dates=["date"]); s = pd.read_csv(ROOT / "data/news_shocks.csv", parse_dates=["date"])
Y = np.log(ret.pivot(index="date", columns="ticker", values="rv_pct")); R = ret.pivot(index="date", columns="ticker", values="ret_pct")
Z = s.pivot(index="date", columns="actor", values="sentiment_z").reindex(Y.index)
A = s.pivot(index="date", columns="actor", values="attention_z").reindex(Y.index)
ACT = ["US", "EU", "CN", "RU"]
def dummies(Zm):
    N = pd.DataFrame(index=Zm.index)
    for a in ACT:
        N[f"{a}_neg"] = (Zm[a] <= Zm[a].quantile(.05)).astype(float); N[f"{a}_pos"] = (Zm[a] >= Zm[a].quantile(.95)).astype(float)
    return N
N0 = dummies(Z)
def har(y, r, N):
    C = pd.DataFrame({"d": y.shift(1), "w": y.shift(1).rolling(5).mean(), "m": y.shift(1).rolling(22).mean(), "lev": r.shift(1).clip(upper=0)})
    df = pd.concat([y.rename("y"), C, N], axis=1).dropna()
    return sm.OLS(df.y, sm.add_constant(df.drop(columns="y"))).fit(cov_type="HAC", cov_kwds={"maxlags": 5})
rows = []
# 1. signal check on well-known announcements (trading day on which markets could first react)
EVENTS = [("2018-03-01", "US", "US steel and aluminium tariffs announced"), ("2019-05-06", "US", "US tariff increase on China (announced Sunday)"),
          ("2019-08-01", "US", "US new tariffs on China announced"), ("2020-03-12", "US", "US travel ban from Europe (announced evening before)"),
          ("2025-04-03", "US", "US reciprocal tariffs (announced 2 Apr after the close)"), ("2025-04-09", "US", "US 90-day tariff pause"),
          ("2019-08-05", "CN", "China lets the yuan fall below 7 per dollar"), ("2024-09-24", "CN", "China stimulus package"),
          ("2020-07-21", "EU", "EU recovery fund agreed"), ("2022-02-24", "RU", "Russia invades Ukraine")]
zr, ar, vr = Z.rank(pct=True), A.rank(pct=True), Y.rank(pct=True)
for d, a, txt in EVENTS:
    d = pd.Timestamp(d)
    rows.append({"test": "signal check", "item": txt, "actor": a, "etf": "VT", "date": str(d.date()),
                 "value": round(zr.loc[d, a] * 100), "value2": round(ar.loc[d, a] * 100), "value3": round(vr.loc[d, "VT"] * 100),
                 "note": "tone percentile / attention percentile / VT volatility percentile"})
for tk in Y.columns:
    y, r = Y[tk], R[tk]
    m = har(y, r, N0)
    # 2. power: minimum detectable effect = 2.8 standard errors (80% power, 5% two-sided)
    for c in N0.columns:
        rows.append({"test": "minimum detectable effect", "item": c, "actor": c[:2], "etf": tk, "value": (np.exp(2.8 * m.bse[c]) - 1) * 100,
                     "note": "% extra volatility the model detects 8 times out of 10"})
    # 4. injection: +20% volatility on US negative news days
    yi = y + np.log(1.20) * N0["US_neg"]
    mi = har(yi, r, N0)
    rows.append({"test": "injected +20% on US negative days", "item": "US_neg", "actor": "US", "etf": tk,
                 "value": (np.exp(mi.params["US_neg"]) - 1) * 100, "value2": mi.pvalues["US_neg"], "note": "recovered effect % / p"})
    # 5. timing: previous day's news
    ml = har(y, r, N0.shift(1))
    for c in N0.columns:
        rows.append({"test": "previous-day news", "item": c, "actor": c[:2], "etf": tk, "value": (np.exp(ml.params[c]) - 1) * 100,
                     "value2": ml.pvalues[c], "note": "% / p"})
# 3. placebo: block-shuffle the news calendar (keeps news clustering), count clear results per run
n, blocks = len(N0), 20
hits = []
for it in range(500):
    starts = rng.permutation(np.arange(0, n, blocks)); idx = np.concatenate([np.arange(st, min(st + blocks, n)) for st in starts])[:n]
    Np = pd.DataFrame(N0.values[idx], index=N0.index, columns=N0.columns)
    h = 0
    for tk in Y.columns:
        mp = har(Y[tk], R[tk], Np); h += int((mp.pvalues[N0.columns] < .05).sum())
    hits.append(h)
hits = np.array(hits)
rows.append({"test": "placebo", "item": "clear results per run out of 32 (random news dates)", "value": hits.mean(),
             "value2": float(np.mean(hits >= 4)), "note": "mean false 'clear' results / share of runs with 4+ (as many as the real data)"})
# 6. targeted economic-policy activity signal
g = pd.read_csv(ROOT / "data/gdelt_daily_econ_policy.csv", parse_dates=["date"])
td = pd.bdate_range(g.date.min(), Y.index.min() - pd.Timedelta(days=1)).union(Y.index)
pos = np.searchsorted(td, g.date); g = g[pos < len(td)].copy(); g["tday"] = td[pos[pos < len(td)]]
agg = g.groupby(["tday", "actor"])[["econ_conflict_mentions", "econ_coop_mentions"]].sum()
x = np.log1p(agg.econ_conflict_mentions + agg.econ_coop_mentions).unstack()
ez = ((x - x.rolling(250, min_periods=120).mean().shift(1)) / x.rolling(250, min_periods=120).std().shift(1)).reindex(Y.index)
er = ez.rank(pct=True)
for d, a, txt in EVENTS:
    rows.append({"test": "econ signal check", "item": txt, "actor": a, "etf": "VT", "date": d,
                 "value": round(er.loc[pd.Timestamp(d), a] * 100), "note": "economic-policy activity percentile"})
NE = pd.DataFrame({f"{a}_econ": (ez[a] >= ez[a].quantile(.95)).astype(float) for a in ACT})
for tk in Y.columns:
    me = har(Y[tk], R[tk], NE)
    for c in NE.columns:
        rows.append({"test": "econ activity HAR-X h=1", "item": c, "actor": c[:2], "etf": tk,
                     "value": (np.exp(me.params[c]) - 1) * 100, "value2": me.pvalues[c], "note": "% / p"})
out = pd.DataFrame(rows); out.to_csv(ROOT / "data/validation.csv", index=False)
pd.set_option("display.width", 220)
print(out[out.test == "signal check"][["date", "item", "value", "value2", "value3"]].to_string(index=False))
mde = out[out.test == "minimum detectable effect"].pivot_table(index="item", columns="etf", values="value").round(1); print("\nMinimum detectable effect (%):\n", mde)
print("\nInjection:\n", out[out.test.str.startswith("injected")][["etf", "value", "value2"]].round(3).to_string(index=False))
pl = out[out.test == "previous-day news"]; print("\nPrevious-day news, clear:\n", pl[pl.value2 < .05][["etf", "item", "value", "value2"]].round(3).to_string(index=False))
print("\nPlacebo:", out[out.test == "placebo"][["value", "value2"]].round(3).to_string(index=False))
m = [har(Y[tk], R[tk], N0) for tk in Y.columns]; print("real-data clear results:", sum(int((mm.pvalues[N0.columns] < .05).sum()) for mm in m))
print(out[out.test == "econ signal check"][["date", "item", "value"]].to_string(index=False))
print(out[out.test.str.startswith("econ activity")].pivot_table(index="item", columns="etf", values=["value", "value2"]).round(3))
