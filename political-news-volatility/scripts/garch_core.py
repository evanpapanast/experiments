"""Shared model code. GJR-GARCH(1,1)-X with Student-t errors, fitted by maximum likelihood.
  return:    r_t = mu + sum(theta_k * x_kt) + e_t
  variance:  s2_t = (omega + (alpha + gamma*1[e_{t-1}<0]) * e_{t-1}^2 + beta * s2_{t-1}) * exp(sum(delta_k * x_kt))
x = size of each actor's negative and positive news shock that day (in standard deviations, 0 if none).
exp(delta/2)-1 = % change in that day's expected volatility for a 1-SD news shock, AFTER controlling for
volatility clustering (GARCH) and the extra effect of market falls (GJR).
Which actor matters: likelihood-ratio test of dropping that actor's two shock terms.
Out-of-sample: fit 2017-2022, forecast 2023-2026 with frozen parameters, compare QLIKE loss vs. no-news model."""
import pandas as pd, numpy as np, json, pathlib
from numba import njit
import warnings; warnings.filterwarnings("ignore")
from scipy.optimize import minimize
from scipy.special import gammaln
from scipy.stats import chi2, t as tdist
ROOT = pathlib.Path(__file__).resolve().parents[1]
ACT = ["US", "EU", "CN", "RU"]

@njit
def filt(r, X, mu, th, om, al, ga, be, de, s0):
    n = len(r); s2 = np.empty(n); e = np.empty(n)
    prev_e2, prev_neg, prev_s2 = s0, 0.0, s0
    for i in range(n):
        m = np.exp(np.dot(X[i], de))
        s2[i] = (om + (al + ga * prev_neg) * prev_e2 + be * prev_s2) * m
        e[i] = r[i] - mu - np.dot(X[i], th)
        prev_e2 = e[i] * e[i]; prev_neg = 1.0 if e[i] < 0 else 0.0; prev_s2 = s2[i]
    return s2, e

def unpack(p, k):
    mu = p[0]; th = p[1:1+k]; om, al, ga, be = np.exp(p[1+k]), p[2+k], p[3+k], p[4+k]
    de = p[5+k:5+2*k]; nu = 2.05 + np.exp(p[5+2*k]); return mu, th, om, al, ga, be, de, nu

def nll(p, r, X, s0):
    k = X.shape[1]; mu, th, om, al, ga, be, de, nu = unpack(p, k)
    if al < 0 or ga < -al or be < 0 or al + ga/2 + be >= 0.9999: return 1e10
    s2, e = filt(r, X, mu, th, om, al, ga, be, de, s0)
    if not np.all(np.isfinite(s2)) or np.any(s2 <= 0): return 1e10
    z2 = e**2 / (s2 * (nu - 2) / nu)
    ll = gammaln((nu+1)/2) - gammaln(nu/2) - 0.5*np.log(np.pi*(nu-2)) - 0.5*np.log(s2) - (nu+1)/2*np.log1p(e**2/(s2*(nu-2)))
    return -ll.sum()

def fit(r, X):
    k = X.shape[1]; s0 = r.var()
    p0 = np.r_[r.mean(), np.zeros(k), np.log(s0*0.03), 0.03, 0.12, 0.85, np.zeros(k), np.log(5.0)]
    best = None
    for meth in ["Nelder-Mead", "Powell"]:
        res = minimize(nll, p0 if best is None else best.x, args=(r, X, s0), method=meth,
                       options={"maxiter": 40000, "maxfev": 40000, "xatol": 1e-7, "fatol": 1e-7} if meth=="Nelder-Mead" else {"maxiter": 40000, "xtol": 1e-7, "ftol": 1e-10})
        if best is None or res.fun < best.fun: best = res
    res = minimize(nll, best.x, args=(r, X, s0), method="L-BFGS-B")
    if res.fun < best.fun: best = res
    return best, s0

def hessian_se(p, r, X, s0):
    n = len(p); h = 1e-4 * np.maximum(1, np.abs(p)); H = np.zeros((n, n)); f0 = nll(p, r, X, s0)
    for i in range(n):
        for j in range(i, n):
            pp = p.copy(); pp[i]+=h[i]; pp[j]+=h[j]; fpp = nll(pp, r, X, s0)
            pm = p.copy(); pm[i]+=h[i]; pm[j]-=h[j]; fpm = nll(pm, r, X, s0)
            mp = p.copy(); mp[i]-=h[i]; mp[j]+=h[j]; fmp = nll(mp, r, X, s0)
            mm = p.copy(); mm[i]-=h[i]; mm[j]-=h[j]; fmm = nll(mm, r, X, s0)
            H[i, j] = H[j, i] = (fpp - fpm - fmp + fmm) / (4*h[i]*h[j])
    try: return np.sqrt(np.clip(np.diag(np.linalg.inv(H)), 0, None))
    except np.linalg.LinAlgError: return np.full(n, np.nan)

