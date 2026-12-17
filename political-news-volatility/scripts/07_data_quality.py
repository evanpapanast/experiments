"""Data quality, privacy and consistency gate for the political-news-volatility experiment.

Runs on the committed files only (price files are never committed), so it also runs in GitHub Actions.
FAIL checks stop the pipeline (exit code 1); WARN checks are reported but do not stop it.
Writes data_quality/dq_report.md.

Usage: python 07_data_quality.py
"""
import json, re, sys
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
D = ROOT / "data"
ACTORS = {"US", "EU", "CN", "RU"}; ETFS = {"VT", "SPY", "VGK", "MCHI"}
APPROVED = {
    "gdelt_daily_signals.csv": {"date", "actor", "n_events", "mentions", "goldstein_w", "tone_w", "conflict_share"},
    "news_shocks.csv": {"date", "actor", "goldstein", "tone", "mentions", "sentiment_z", "attention_z", "neg", "pos"},
    "event_study.csv": {"actor", "news", "ticker", "n_days", "move_day0_pct", "p_move", "vol_change_day0_pct", "p_vol", "cum_move_day0_3_pct"},
    "robustness.csv": {"ticker", "actor", "news", "sample", "n_days", "raw_vol_change_pct", "p_raw", "adjusted_vol_change_pct", "p_adjusted"},
    "garch_x_coefficients.csv": {"ticker", "actor", "news", "vol_change_per_1sd_pct", "vol_change_per_2sd_pct", "delta", "se", "p", "return_effect_per_1sd_pct"},
    "garch_x_actor_tests.csv": {"ticker", "actor", "LR", "df", "p"},
    "garch_x_out_of_sample.csv": {"ticker", "test_days", "qlike_no_news", "qlike_with_news", "improvement_pct", "dm_stat", "p"},
    "typical_moves.csv": {"ticker", "avg_abs_move_pct"},
    "har_x_effects.csv": {"ticker", "h", "actor", "news", "vol_change_pct", "ci_low", "ci_high", "p"},
    "har_x_out_of_sample.csv": {"ticker", "h", "test_days", "mse_no_news", "mse_with_news", "improvement_pct", "dm_stat", "p"},
    "local_projections.csv": {"ticker", "outcome", "h", "actor", "news", "effect", "ci_low", "ci_high", "p"},
    "stage2_diagnostics.csv": {"check", "ticker", "actor", "news", "sample", "value", "p"},
    "gdelt_daily_econ_policy.csv": {"date", "actor", "econ_conflict_mentions", "econ_coop_mentions", "all_mentions"},
    "validation.csv": {"test", "item", "actor", "etf", "date", "value", "value2", "value3", "note"},
}
PRICE_COLS = re.compile(r"^(close|open|high|low|adj_?close|close/last|price|volume)$", re.I)
NAME_COLS = re.compile(r"(name|person|speaker|author|title|url|source)", re.I)  # validation.csv "item" holds event descriptions without names (checked in Q17)

def main():
    res = []
    def check(cid, cat, sev, rule, bad, detail=""):
        res.append({"id": cid, "category": cat, "severity": sev, "rule": rule, "status": "PASS" if bad == 0 else sev,
                    "failures": int(bad), "detail": detail})
    files = {f.name: pd.read_csv(f) for f in sorted(D.glob("*.csv"))}

    # ---- privacy & licensing ----
    unknown = [f"{n}: {c}" for n, df in files.items() for c in df.columns if n not in APPROVED or c not in APPROVED[n]]
    check("Q01", "Privacy", "FAIL", "Data files contain only approved columns", len(unknown), "; ".join(unknown[:5]))
    names = [f"{n}: {c}" for n, df in files.items() for c in df.columns if NAME_COLS.search(c)]
    check("Q02", "Privacy", "FAIL", "No column that could hold names of people or organisations", len(names), "; ".join(names))
    actors = set().union(*[set(df["actor"].dropna().unique()) for df in files.values() if "actor" in df]) - {"ALL"}
    check("Q03", "Privacy", "FAIL", "Actors are only the four role codes US/EU/CN/RU", len(actors - ACTORS), str(actors - ACTORS))
    prices = [f"{n}: {c}" for n, df in files.items() for c in df.columns if PRICE_COLS.search(c)]
    check("Q04", "Licensing", "FAIL", "No price columns are published (Nasdaq.com data stays local)", len(prices), "; ".join(prices))
    gi = (D / ".gitignore").read_text() if (D / ".gitignore").exists() else ""
    check("Q05", "Licensing", "FAIL", "data/local/ (raw prices) is git-ignored", 0 if "local/" in gi else 1)

    # ---- GDELT signal integrity ----
    g = files["gdelt_daily_signals.csv"]
    check("Q06", "Integrity", "FAIL", "One row per date and actor", int(g.duplicated(["date", "actor"]).sum()))
    check("Q07", "Integrity", "FAIL", "Goldstein score within -10..+10", int((~g.goldstein_w.between(-10, 10)).sum()))
    check("Q08", "Integrity", "FAIL", "Conflict share within 0..1", int((~g.conflict_share.between(0, 1)).sum()))
    gaps = sum(int((pd.to_datetime(d.date).sort_values().diff().dt.days > 1).sum()) for _, d in g.groupby("actor"))
    check("Q09", "Completeness", "WARN", "No missing days in the GDELT series", gaps, f"{gaps} gaps across actors")
    low = int((g.n_events < 20).sum())
    check("Q10", "Completeness", "WARN", "Each actor has at least 20 events per day (enough to score tone)", low, f"{low} thin days")

    # ---- derived data consistency ----
    s = files["news_shocks.csv"].dropna(subset=["sentiment_z"])
    bad = int(((s.neg - (-s.sentiment_z).clip(lower=0)).abs() > 1e-9).sum() + ((s.pos - s.sentiment_z.clip(lower=0)).abs() > 1e-9).sum())
    check("Q11", "Consistency", "FAIL", "Negative/positive shocks are the two halves of the sentiment score", bad)
    pcols = [(n, c) for n, df in files.items() for c in df.columns if c in ("p", "p_move", "p_vol", "p_raw", "p_adjusted")]
    badp = sum(int((~files[n][c].dropna().between(0, 1)).sum()) for n, c in pcols)
    check("Q12", "Consistency", "FAIL", "All p-values are between 0 and 1", badp)
    expect = {"event_study.csv": 32, "robustness.csv": 96, "garch_x_coefficients.csv": 32, "garch_x_actor_tests.csv": 20, "garch_x_out_of_sample.csv": 4,
              "har_x_effects.csv": 96, "har_x_out_of_sample.csv": 12, "local_projections.csv": 1344, "stage2_diagnostics.csv": 72,
              "gdelt_daily_econ_policy.csv": 17224, "validation.csv": 105}
    wrong = [f"{n}: {len(files[n])} rows (expected {k})" for n, k in expect.items() if len(files[n]) != k]
    check("Q13", "Completeness", "FAIL", "Every actor x ETF x test combination is present", len(wrong), "; ".join(wrong))
    lr = files["garch_x_actor_tests.csv"]
    check("Q14", "Model", "WARN", "Likelihood-ratio statistics are not negative (optimizer converged)", int((lr.LR < -0.01).sum()))
    pq = json.loads((D / "price_quality.json").read_text())
    check("Q15", "Integrity", "FAIL", "All four price files passed the local price checks", sum(not c["pass"] for c in pq),
          ", ".join(f'{c["ticker"]} {c["rows"]} rows' for c in pq))

    # ---- report text matches the data ----
    rb = files["robustness.csv"].set_index(["ticker", "actor", "news", "sample"])
    html = (ROOT / "dashboard/index.html").read_text()
    va = files["validation.csv"]
    es = files["event_study.csv"]; har = files["har_x_effects.csv"].set_index(["ticker", "h", "actor", "news"])
    lp = files["local_projections.csv"]; dg = files["stage2_diagnostics.csv"]
    vt_dir = es[es.ticker == "VT"].move_day0_pct.abs().max()
    def longest(g):
        best = cur = 0
        for v in (g.sort_values("h").p < .05): cur = cur + 1 if v else 0; best = max(best, cur)
        return best
    vol_runs = lp[lp.outcome == "volatility"].groupby(["ticker", "actor", "news"]).apply(longest)
    drift = dg[dg.check.str.startswith("EU positive")].set_index(["ticker", "sample"]).value
    eu2 = [har.loc[(t, 1, "EU", "negative"), "vol_change_pct"] for t in ["VT", "SPY", "VGK"]]
    claims = [
        ("European stocks swing more: +12% to +22%", round(har.loc[("VGK", 1, "CN", "negative"), "vol_change_pct"]) == 12
             and round(rb.loc[("VGK", "CN", "negative tone", "all days"), "adjusted_vol_change_pct"]) == 22
             and har.loc[("VGK", 1, "CN", "negative"), "p"] < .05 and rb.loc[("VGK", "CN", "negative tone", "all days"), "p_adjusted"] < .05),
        ("The global ETF swings +9% to +13% (borderline)", round(har.loc[("VT", 1, "CN", "negative"), "vol_change_pct"]) == 9
             and round(rb.loc[("VT", "CN", "negative tone", "all days"), "adjusted_vol_change_pct"]) == 13
             and har.loc[("VT", 1, "CN", "negative"), "p"] >= .05 and rb.loc[("VT", "CN", "negative tone", "all days"), "p_adjusted"] >= .05),
        ("±0.72% day becomes about ±0.81%", files["typical_moves.csv"].set_index("ticker").avg_abs_move_pct["VT"].round(2) == 0.72
             and round(0.72 * (1 + rb.loc[("VT", "CN", "negative tone", "all days"), "adjusted_vol_change_pct"] / 100), 2) == 0.81),
        ("finds +8% to +11% on the day", round(min(eu2)) == 8 and round(max(eu2)) == 11),
        ("about 0.1–0.2 percentage points", 0.1 <= vt_dir <= 0.25),
        ("No leadership's news keeps markets jumpier over the following 1–20 days", (vol_runs < 3).all()),
        ("only in 2022–2026, not in 2017–2021", (drift.xs("2017-2021", level="sample").loc[["VT", "SPY", "VGK"]] <= 0).all()
             and (drift.xs("2022-2026", level="sample") > 0).all()),
        ("adding news never improved the forecast", (files["garch_x_out_of_sample.csv"].improvement_pct < 0).all()
             and (files["har_x_out_of_sample.csv"].improvement_pct < 0).all() and len(files["har_x_out_of_sample.csv"]) + 4 == 16),
        ("The April 2025 tariffs scored a normal day (43rd percentile)", int(va.loc[(va.test == "signal check") & va.item.str.startswith("US reciprocal"), "value"].iloc[0]) == 43),
        ("those were among the global ETF's most volatile days", int(va.loc[(va.test == "signal check") & va.item.str.startswith("US reciprocal"), "value3"].iloc[0]) >= 95),
        ("<b>Not measurable:</b> the US", (va[(va.test == "econ activity HAR-X h=1") & (va.actor == "US")].value2 >= .05).all()),
    ]
    bad = [c for c, ok in claims if not ok or c not in html]
    check("Q16", "Report", "FAIL", "Numbers written in the report text match the result files", len(bad), "; ".join(bad))

    allowed = {"US", "steel", "and", "aluminium", "tariffs", "announced", "tariff", "increase", "on", "China", "(announced", "Sunday)",
               "new", "travel", "ban", "from", "Europe", "evening", "before)", "reciprocal", "2", "Apr", "after", "the", "close)", "90-day",
               "pause", "lets", "yuan", "fall", "below", "7", "per", "dollar", "stimulus", "package", "EU", "recovery", "fund", "agreed",
               "Russia", "invades", "Ukraine"}
    words = {w for t in va[va.test.str.contains("signal check")].item for w in t.split()} - allowed
    check("Q17", "Privacy", "FAIL", "Event descriptions use only reviewed words (no names of people or organisations)", len(words), " ".join(sorted(words)))
    df = pd.DataFrame(res)
    lines = ["# Data quality report: political news vs. ETF volatility", "",
             f"**{(df.status == 'PASS').sum()} of {len(df)} checks pass**, {(df.status == 'FAIL').sum()} fail, {(df.status == 'WARN').sum()} warnings.", "",
             "| ID | Category | Severity | Rule | Status | Failures | Detail |", "|---|---|---|---|---|---|---|"]
    lines += [f"| {r.id} | {r.category} | {r.severity} | {r.rule} | {r.status} | {r.failures} | {r.detail} |" for r in df.itertuples()]
    (ROOT / "data_quality").mkdir(exist_ok=True)
    (ROOT / "data_quality/dq_report.md").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))
    sys.exit(1 if (df.status == "FAIL").any() else 0)

if __name__ == "__main__":
    main()
