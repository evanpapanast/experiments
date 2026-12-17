"""GJR-GARCH(1,1)-X with Student-t errors, fitted by maximum likelihood.
  return:    r_t = mu + sum(theta_k * x_kt) + e_t
  variance:  s2_t = (omega + (alpha + gamma*1[e_{t-1}<0]) * e_{t-1}^2 + beta * s2_{t-1}) * exp(sum(delta_k * x_kt))
x = size of each actor's negative and positive news shock that day (in standard deviations, 0 if none).
exp(delta/2)-1 = % change in that day's expected volatility for a 1-SD news shock, AFTER controlling for
volatility clustering (GARCH) and the extra effect of market falls (GJR).
Which actor matters: likelihood-ratio test of dropping that actor's two shock terms.
Out-of-sample: fit 2017-2022, forecast 2023-2026 with frozen parameters, compare QLIKE loss vs. no-news model."""
import pandas as pd, numpy as np, pathlib
from scipy.stats import chi2, t as tdist
from garch_core import fit, filt, unpack, hessian_se
ROOT = pathlib.Path(__file__).resolve().parents[1]
ACT = ["US", "EU", "CN", "RU"]

ret = pd.read_csv(ROOT / "data/local/returns.csv", parse_dates=["date"])
s = pd.read_csv(ROOT / "data/news_shocks.csv", parse_dates=["date"])
R = ret.pivot(index="date", columns="ticker", values="ret_pct")
cols = [f"{a}_{k}" for a in ACT for k in ["neg", "pos"]]
Xall = pd.concat([s.pivot(index="date", columns="actor", values=k).add_suffix("_"+k) for k in ["neg", "pos"]], axis=1)
Xall = Xall.reindex(R.index)[cols].fillna(0.0)
coef_rows, lr_rows, oos_rows = [], [], []
for tk in R.columns:
    r = R[tk].values.astype(float); X = Xall.values
    base, s0 = fit(r, np.zeros((len(r), 0)))
    full, _ = fit(r, X)
    se = hessian_se(full.x, r, X, s0)
    k = X.shape[1]; mu, th, om, al, ga, be, de, nu = unpack(full.x, k)
    lr_all = 2*(base.fun - full.fun)
    lr_rows.append({"ticker": tk, "actor": "ALL", "LR": lr_all, "df": 2*k, "p": chi2.sf(lr_all, 2*k)})
    for j, c in enumerate(cols):
        d, sd = de[j], se[5+k+j]
        coef_rows.append({"ticker": tk, "actor": c.split("_")[0], "news": "negative" if c.endswith("neg") else "positive",
            "vol_change_per_1sd_pct": (np.exp(d/2)-1)*100, "vol_change_per_2sd_pct": (np.exp(d)-1)*100,
            "delta": d, "se": sd, "p": 2*tdist.sf(abs(d/sd), len(r)-len(full.x)) if sd > 0 else np.nan,
            "return_effect_per_1sd_pct": th[j]})
    for a in ACT:
        keep = [j for j, c in enumerate(cols) if not c.startswith(a)]
        red, _ = fit(r, X[:, keep]); lr = 2*(red.fun - full.fun)
        lr_rows.append({"ticker": tk, "actor": a, "LR": lr, "df": 4, "p": chi2.sf(max(lr, 0), 4)})
    # out-of-sample: train <= 2022, test 2023+
    tr = R.index <= "2022-12-31"
    b_tr, s0t = fit(r[tr], np.zeros((tr.sum(), 0))); f_tr, _ = fit(r[tr], X[tr])
    def fc(p, XX):
        kk = XX.shape[1]; u = unpack(p, kk); s2, e = filt(r, XX, *u[:7], s0t); return s2
    s2b, s2f = fc(b_tr.x, np.zeros((len(r), 0))), fc(f_tr.x, X)
    e2 = (r - r[tr].mean())**2
    ql_b = e2[~tr]/s2b[~tr] + np.log(s2b[~tr]); ql_f = e2[~tr]/s2f[~tr] + np.log(s2f[~tr])
    dlt = ql_b - ql_f
    dm = dlt.mean()/(dlt.std(ddof=1)/np.sqrt(len(dlt)))
    oos_rows.append({"ticker": tk, "test_days": int((~tr).sum()), "qlike_no_news": ql_b.mean(), "qlike_with_news": ql_f.mean(),
        "improvement_pct": (1 - np.exp(ql_f.mean() - ql_b.mean()))*100, "dm_stat": dm, "p": 2*tdist.sf(abs(dm), len(dlt)-1)})
    print(tk, "done | LR all news:", round(lr_all, 1), "| GJR alpha,gamma,beta:", round(al, 3), round(ga, 3), round(be, 3), "nu", round(nu, 1), flush=True)
pd.DataFrame(coef_rows).to_csv(ROOT / "data/garch_x_coefficients.csv", index=False)
pd.DataFrame(lr_rows).to_csv(ROOT / "data/garch_x_actor_tests.csv", index=False)
pd.DataFrame(oos_rows).to_csv(ROOT / "data/garch_x_out_of_sample.csv", index=False)
pd.set_option("display.width", 200)
print(pd.DataFrame(coef_rows).round(3).to_string(index=False))
print(pd.DataFrame(lr_rows).round(4).to_string(index=False))
print(pd.DataFrame(oos_rows).round(4).to_string(index=False))
