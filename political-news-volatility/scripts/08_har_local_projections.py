"""Stage 2 (see ANALYSIS_PLAN.md): HAR-X and local projections with range-based volatility.

y_t = log of daily range volatility (overnight gap + Garman-Klass), from data/local/returns.csv.
News days = each actor's 5% most negative / most positive sentiment days (8 dummies, entered together).
Effects are reported as % change in volatility: (exp(b) - 1) * 100.
"""
import pandas as pd, numpy as np, pathlib, warnings
import statsmodels.api as sm
from scipy.stats import t as tdist
warnings.filterwarnings("ignore")
ROOT = pathlib.Path(__file__).resolve().parents[1]
ACT = ["US", "EU", "CN", "RU"]
ret = pd.read_csv(ROOT / "data/local/returns.csv", parse_dates=["date"])
s = pd.read_csv(ROOT / "data/news_shocks.csv", parse_dates=["date"])
Y = np.log(ret.pivot(index="date", columns="ticker", values="rv_pct"))
R = ret.pivot(index="date", columns="ticker", values="ret_pct")
Z = s.pivot(index="date", columns="actor", values="sentiment_z").reindex(Y.index)
N = pd.DataFrame(index=Y.index)
for a in ACT:   # same definition as the event study: quantiles over the trading days
    N[f"{a}_neg"] = (Z[a] <= Z[a].quantile(.05)).astype(float)
    N[f"{a}_pos"] = (Z[a] >= Z[a].quantile(.95)).astype(float)
NEWS = list(N.columns)
pct = lambda b: (np.exp(b) - 1) * 100

def controls(y, r):
    c = pd.DataFrame({"d": y.shift(1), "w": y.shift(1).rolling(5).mean(), "m": y.shift(1).rolling(22).mean(),
                      "lev": r.shift(1).clip(upper=0)}, index=y.index)
    return c

har_rows, oos_rows, lp_rows = [], [], []
for tk in Y.columns:
    y, r = Y[tk], R[tk]; C = controls(y, r)
    # ---------- HAR-X at h = 1, 5, 22 ----------
    for h in [1, 5, 22]:
        target = sum(y.shift(-k) for k in range(h)) / h          # mean log vol over t..t+h-1
        df = pd.concat([target.rename("y"), C, N], axis=1).dropna()
        X1 = sm.add_constant(df[list(C.columns) + NEWS]); X0 = sm.add_constant(df[list(C.columns)])
        m1 = sm.OLS(df.y, X1).fit(cov_type="HAC", cov_kwds={"maxlags": max(5, h)})
        for c in NEWS:
            har_rows.append({"ticker": tk, "h": h, "actor": c[:2], "news": "negative" if c.endswith("neg") else "positive",
                             "vol_change_pct": pct(m1.params[c]), "ci_low": pct(m1.conf_int().loc[c, 0]),
                             "ci_high": pct(m1.conf_int().loc[c, 1]), "p": m1.pvalues[c]})
        # out-of-sample: fit <= 2022, test 2023+
        tr = df.index <= "2022-12-31"
        f1 = sm.OLS(df.y[tr], X1[tr]).fit(); f0 = sm.OLS(df.y[tr], X0[tr]).fit()
        e1 = df.y[~tr] - f1.predict(X1[~tr]); e0 = df.y[~tr] - f0.predict(X0[~tr])
        d = (e0**2 - e1**2).values
        nw = sm.OLS(d, np.ones(len(d))).fit(cov_type="HAC", cov_kwds={"maxlags": max(5, h)})
        oos_rows.append({"ticker": tk, "h": h, "test_days": int((~tr).sum()), "mse_no_news": float((e0**2).mean()),
                         "mse_with_news": float((e1**2).mean()),
                         "improvement_pct": float((1 - (e1**2).mean() / (e0**2).mean()) * 100),
                         "dm_stat": float(nw.tvalues[0]), "p": float(nw.pvalues[0])})
    # ---------- local projections h = 0..20 ----------
    prev = pd.concat({f"{c}_prev5": N[c].shift(1).rolling(5).sum() for c in NEWS}, axis=1)
    for h in range(0, 21):
        cumr = sum(r.shift(-k) for k in range(h + 1))
        for outcome, yy in [("volatility", y.shift(-h)), ("cumulative_return", cumr)]:
            ctrl = C.assign(r1=r.shift(1)) if outcome == "cumulative_return" else C
            df = pd.concat([yy.rename("y"), ctrl, N, prev], axis=1).dropna()
            X = sm.add_constant(df.drop(columns="y"))
            m = sm.OLS(df.y, X).fit(cov_type="HAC", cov_kwds={"maxlags": h + 1})
            for c in NEWS:
                b, lo, hi = m.params[c], *m.conf_int().loc[c]
                tr_ = (lambda v: pct(v)) if outcome == "volatility" else (lambda v: v)
                lp_rows.append({"ticker": tk, "outcome": outcome, "h": h, "actor": c[:2],
                                "news": "negative" if c.endswith("neg") else "positive",
                                "effect": tr_(b), "ci_low": tr_(lo), "ci_high": tr_(hi), "p": m.pvalues[c]})
har = pd.DataFrame(har_rows); oos = pd.DataFrame(oos_rows); lp = pd.DataFrame(lp_rows)
har.to_csv(ROOT / "data/har_x_effects.csv", index=False)
oos.to_csv(ROOT / "data/har_x_out_of_sample.csv", index=False)
lp.to_csv(ROOT / "data/local_projections.csv", index=False)
pd.set_option("display.width", 220)
print("HAR-X h=1, clear effects (p<0.05):\n", har[(har.h == 1) & (har.p < .05)].round(3).to_string(index=False))
print("\nHAR-X all horizons, clear:\n", har[har.p < .05].round(3).to_string(index=False))
print("\nOut-of-sample:\n", oos.round(4).to_string(index=False))
