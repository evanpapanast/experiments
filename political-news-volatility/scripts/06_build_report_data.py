"""Build dashboard/data.js from the committed result files (plus the local returns file for typical-move figures)."""
import pandas as pd, numpy as np, json, pathlib, datetime
ROOT = pathlib.Path(__file__).resolve().parents[1]
D = ROOT / "data"
es = pd.read_csv(D / "event_study.csv"); rb = pd.read_csv(D / "robustness.csv")
co = pd.read_csv(D / "garch_x_coefficients.csv"); lr = pd.read_csv(D / "garch_x_actor_tests.csv")
oos = pd.read_csv(D / "garch_x_out_of_sample.csv"); pq = json.load(open(D / "price_quality.json"))
NAMES = {"US": "United States", "EU": "European Union", "CN": "China", "RU": "Russia"}
r = lambda x, n=1: None if pd.isna(x) else round(float(x), n)
typ_path = D / "typical_moves.csv"
local = D / "local/returns.csv"
if local.exists():   # derived summary only: average size of a daily move per ETF, no prices
    ret = pd.read_csv(local)
    ret.assign(abs_ret=ret.ret_pct.abs()).groupby("ticker").abs_ret.mean().round(3).rename("avg_abs_move_pct").reset_index().to_csv(typ_path, index=False)
typ = pd.read_csv(typ_path).set_index("ticker").avg_abs_move_pct
all_rb = rb[rb["sample"] == "all days"]
data = {
  "period": "19 Dec 2016 - 16 Dec 2026", "trading_days": 2511,
  "actors": NAMES, "etfs": {"VT": "Global (stand-in for VWCE)", "SPY": "US", "VGK": "Europe", "MCHI": "China"},
  "typical_move": {k: r(v, 2) for k, v in typ.items()},
  "raw_vs_adjusted": [ {"actor": a, "etf": t, "raw": r(x.raw_vol_change_pct), "p_raw": r(x.p_raw, 3),
                        "adjusted": r(x.adjusted_vol_change_pct), "p_adj": r(x.p_adjusted, 3)}
                      for _, x in all_rb[all_rb.news == "negative tone"].iterrows() for a, t in [(x.actor, x.ticker)] ],
  "heat": [ {"actor": x.actor, "etf": x.ticker, "news": x.news, "sample": x["sample"], "adjusted": r(x.adjusted_vol_change_pct),
             "p": r(x.p_adjusted, 3), "raw": r(x.raw_vol_change_pct)} for _, x in rb.iterrows() ],
  "day0_returns": [ {"actor": x.actor, "etf": x.ticker, "news": x.news, "move": r(x.move_day0_pct, 3), "p": r(x.p_move, 3),
                     "cum4": r(x.cum_move_day0_3_pct, 3)} for _, x in es.iterrows() ],
  "garch_tests": [ {"actor": x.actor, "etf": x.ticker, "LR": r(x.LR, 2), "p": r(x.p, 3)} for _, x in lr.iterrows() ],
  "garch_coef": [ {"actor": x.actor, "etf": x.ticker, "news": x.news, "vol_1sd": r(x.vol_change_per_1sd_pct, 2), "p": r(x.p, 3)} for _, x in co.iterrows() ],
  "oos": [ {"etf": x.ticker, "days": int(x.test_days), "change_pct": r(x.improvement_pct, 1), "p": r(x.p, 3)} for _, x in oos.iterrows() ],
  "price_checks": pq,
}
# ---- stage 2: HAR-X, local projections, verdicts (rules in ANALYSIS_PLAN.md) ----
har = pd.read_csv(D / "har_x_effects.csv"); hoos = pd.read_csv(D / "har_x_out_of_sample.csv")
lp = pd.read_csv(D / "local_projections.csv"); dg = pd.read_csv(D / "stage2_diagnostics.csv")
data["har"] = [{"etf": x.ticker, "h": int(x.h), "actor": x.actor, "news": x.news, "vol": r(x.vol_change_pct),
                "lo": r(x.ci_low), "hi": r(x.ci_high), "p": r(x.p, 3)} for _, x in har.iterrows()]
data["har_oos"] = [{"etf": x.ticker, "h": int(x.h), "change_pct": r(x.improvement_pct, 1), "p": r(x.p, 3)} for _, x in hoos.iterrows()]
data["lp_vol"] = [{"etf": x.ticker, "h": int(x.h), "actor": x.actor, "news": x.news, "v": r(x.effect), "lo": r(x.ci_low),
                   "hi": r(x.ci_high), "p": r(x.p, 3)} for _, x in lp[lp.outcome == "volatility"].iterrows()]
def longest_run(g):
    best = cur = 0
    for v in (g.sort_values("h").p < .05): cur = cur + 1 if v else 0; best = max(best, cur)
    return best
runs = lp.groupby(["outcome", "ticker", "actor", "news"]).apply(longest_run).rename("run").reset_index()
data["lp_sustained"] = [{"outcome": x.outcome, "etf": x.ticker, "actor": x.actor, "news": x.news, "run": int(x.run)}
                        for _, x in runs[runs.run >= 3].iterrows()]
data["eu_drift"] = [{"etf": x.ticker, "period": x["sample"], "gap": r(x.value, 2)} for _, x in dg[dg.check.str.startswith("EU positive")].iterrows()]
data["har_excl_covid"] = [{"etf": x.ticker, "actor": x.actor, "news": x.news, "vol": r(x.value), "p": r(x.p, 3)}
                          for _, x in dg[(dg.check == "HAR-X h=1") & (dg["sample"] == "excl. COVID crash")].iterrows()]
verdicts = []
for a in ["US", "EU", "CN", "RU"]:
    for n in ["negative", "positive"]:
        s1 = rb[(rb.actor == a) & (rb.news == f"{n} tone") & (rb["sample"] == "all days")].set_index("ticker").p_adjusted < .05
        s2 = har[(har.actor == a) & (har.news == n) & (har.h == 1)].set_index("ticker").p < .05
        both = [t for t in s1.index if s1[t] and s2[t]]; one = [t for t in s1.index if s1[t] != s2[t]]
        verdicts.append({"actor": a, "news": n, "verdict": "confirmed" if both else "mixed" if one else "none",
                         "confirmed_etfs": both, "mixed_etfs": one})
data["verdicts"] = verdicts
# ---- validation (scripts/10_validation.py) ----
va = pd.read_csv(D / "validation.csv")
sc = va[va.test == "signal check"].set_index("item"); ec = va[va.test == "econ signal check"].set_index("item")
data["validation"] = {
  "events": [{"date": x.date, "event": i, "actor": x.actor, "tone": int(x.value), "econ": int(ec.loc[i, "value"]), "vt_vol": int(x.value3)}
             for i, x in sc.iterrows()],
  "mde": [{"etf": x.etf, "item": x["item"], "v": r(x.value)} for _, x in va[va.test == "minimum detectable effect"].iterrows()],
  "injection": [{"etf": x.etf, "v": r(x.value), "p": r(x.value2, 3)} for _, x in va[va.test.str.startswith("injected")].iterrows()],
  "placebo": {"mean_hits": r(va[va.test == "placebo"].value.iloc[0], 1), "share_4plus": r(va[va.test == "placebo"].value2.iloc[0] * 100, 0)},
  "prev_day_clear": int((va[va.test == "previous-day news"].value2 < .05).sum()),
  "econ_har": [{"etf": x.etf, "actor": x.actor, "v": r(x.value), "p": r(x.value2, 3)} for _, x in va[va.test == "econ activity HAR-X h=1"].iterrows()],
}
data["not_measurable"] = ["US"]
(ROOT / "dashboard/data.js").write_text("window.REPORT_DATA = " + json.dumps(data, indent=1) + ";\n")
print(json.dumps({k: data[k] for k in ["typical_move", "oos"]}, indent=1))
print([d for d in data["raw_vs_adjusted"] if d["etf"] == "VT"])
