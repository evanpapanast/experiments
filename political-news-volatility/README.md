# Do political headlines move your ETF?

**Question:** when the leadership of the United States, the European Union, China or Russia is in the news, positively or negatively, how much do equity ETFs move, and whose news matters most?

**Live report:** [evanpapanast.github.io/experiments/political-news-volatility/dashboard/](https://evanpapanast.github.io/experiments/political-news-volatility/dashboard/)

## Key findings (Dec 2016 – Dec 2026, 2,511 trading days)

Two volatility models were used: **Model 1** (event study + GJR-GARCH-X, close-to-close moves) and **Model 2**
(HAR-X + local projections, range-based volatility incl. the overnight gap). The Model 2 rules were fixed in
[ANALYSIS_PLAN.md](ANALYSIS_PLAN.md) before it was run: an effect is **confirmed** only if both models find it clearly.

1. **Investors hardly change direction after the news.** On news days the global ETF's move differs by only 0.1–0.2 pp from a normal day. Markets kept rising for 1–3 weeks after the EU's most positive news days, but only in 2022–2026 (not 2017–2021), so it isn't reliable.
2. **The effect lasts about one day.** No leadership's news keeps volatility higher over the following 1–20 days (local projections).
3. **Confirmed: negative China news → European stocks** swing +12% (Model 2) to +22% (Model 1) more than expected. Global ETF +9% to +13%, borderline in both. A typical ±0.72% day becomes about ±0.81%.
4. **Mixed: negative EU news** → +8% to +11% on the day in Model 2 (also without the COVID crash), nothing in Model 1. The raw +49% in Model 1 was the March 2020 crash.
5. **Positive news and Russia:** no confirmed effect.
6. **US: not measurable with this data.** The US government is in the news so much every day that single announcements barely move the daily tone: the April 2025 tariffs scored the 43rd percentile, a normal day, although they were among VT's most volatile days. "No US effect" would be the wrong conclusion.
7. **News can't predict the swings:** in 16 out-of-sample forecast tests (2023–2026; 2 models; 1 day, 1 week, 1 month ahead), adding news never improved the forecast.

## How reliable is this? (validation, `scripts/10_validation.py`)

| Test | Result | Meaning |
|---|---|---|
| Inject a +20% volatility effect on US news days | found in 4 of 4 ETFs (as +13% to +18%) | the method works, and slightly understates sizes |
| Minimum detectable effect (80% power) | about 11–17% | smaller effects go unseen |
| 500 placebo runs with block-shuffled news dates | 1.7 "clear" results by chance; 14% of runs as many as the real data (4) | single hits are weak; only results both models confirm count |
| Previous-day news (announcements after the US close) | 0 clear effects | timing is not the issue |
| Does the tone signal catch known events? | yes for Russia (Ukraine invasion, 0th pct) and the EU (recovery fund, 98th); **no** for the US tariffs of 2018 and 2025 | the US signal is diluted |
| Targeted economic-policy signal (`sql/02_gdelt_daily_econ_policy.sql`, 31 GB scan) | catches the 2019 and 2025 tariff days (94th–99th pct) but 0 of 4 ETFs show a clear US effect | US still not measurable with daily GDELT data |

**Confidence:** high that the general tone of political news doesn't predict ETF volatility and effects fade within about a day; medium for China → European stocks; low for the EU; the US is not measurable with this data.

**Safe note:** political headlines can make markets a little jumpier for a day, but the effect fades quickly and doesn't change the long-term direction. For a long-term investor in a broad global ETF, the sensible reaction to political news is usually no reaction: stay diversified and stick to the plan.

## Pipeline

```
GDELT 2.0 events (BigQuery public data)  ──►  sql/01_gdelt_daily_signals.sql  ──►  data/gdelt_daily_signals.csv
Nasdaq.com daily prices (downloaded by hand, not committed)  ──►  data/local/prices/*.csv
scripts/01_prices_quality.py     price checks + daily % returns (local)
scripts/02_build_signals.py      daily news shock per actor (tone + cooperation score, 250-day z-score)
scripts/03_event_study.py        5% most negative / positive news days vs. 5,000 random-day draws
scripts/04_garch_x.py            GJR-GARCH(1,1)-X, Student-t; likelihood-ratio tests; out-of-sample 2023-26
scripts/05_robustness.py         "fair" comparison vs. GARCH-expected volatility; excl. COVID; attention
scripts/08_har_local_projections.py  Model 2: HAR-X (h = 1, 5, 22), out-of-sample, local projections h = 0..20
scripts/09_stage2_diagnostics.py  extra checks not in the plan: Model 2 without COVID; EU positive drift by period
scripts/10_validation.py         validation: injection, power, placebo, timing, known-event check, economic-policy signal
scripts/06_build_report_data.py  dashboard/data.js (incl. rule-based "confirmed / mixed / none" verdicts)
scripts/07_data_quality.py       17 privacy, licensing, integrity and report-text checks (runs in GitHub Actions)
```

## Model

- **News shock:** for each actor and day, the mention-weighted GDELT tone and Goldstein cooperation/conflict score, each z-scored against the previous 250 days, averaged and rescaled to 1 SD. News from weekends and holidays counts on the next trading day. Negative and positive halves enter separately.
- **GJR-GARCH(1,1)-X:** `σ²_t = (ω + (α + γ·1[ε_{t-1}<0])·ε²_{t-1} + β·σ²_{t-1}) · exp(Σ δ_k x_kt)`, Student-t errors, fitted by maximum likelihood. `exp(δ/2) − 1` is the % change in expected volatility per 1 SD of news. The multiplicative form keeps variance positive for any news value.
- **Fair comparison:** |move| ÷ volatility expected by the no-news GJR-GARCH model, on extreme news days vs. all days.
- **Out-of-sample:** fit on 2017–2022, freeze the parameters, forecast 2023–2026; QLIKE loss, Diebold–Mariano test.
- **Model 2 volatility:** `σ² = ln(O/C₋₁)² + 0.5·ln(H/L)² − (2ln2−1)·ln(C/O)²` (overnight gap + Garman–Klass range), in logs.
- **HAR-X:** mean log volatility over the next h days (1, 5, 22) on yesterday's, last week's and last month's log volatility, yesterday's negative return, and 8 news-day dummies (5% most negative / positive per actor). Newey–West errors.
- **Local projections:** for h = 0…20, log volatility on day t+h and the cumulative return t…t+h on the news-day dummies at t, controlling for HAR terms and the previous 5 days' news.

## Rerun

```bash
pip install -r requirements.txt   # pandas, numpy, scipy, numba, statsmodels
# 1. Run sql/01_gdelt_daily_signals.sql in BigQuery (≈49 GB scan, inside the free 1 TB/month); save as data/gdelt_daily_signals.csv
# 2. Download daily history (10Y) for VT, SPY, VGK, MCHI from https://www.nasdaq.com/market-activity/etf/<ticker>/historical
#    and save as data/local/prices/<ticker>_nasdaq.csv
cd scripts
python 01_prices_quality.py && python 02_build_signals.py && python 03_event_study.py
python 04_garch_x.py      # ≈3.5 minutes
python 05_robustness.py && python 08_har_local_projections.py && python 09_stage2_diagnostics.py
python 10_validation.py   # needs data/gdelt_daily_econ_policy.csv from sql/02 (≈31 GB scan)
python 06_build_report_data.py && python 07_data_quality.py
```

Prices were downloaded on 17 Dec 2026. The checks in `data_quality/dq_report.md` run on the committed files only, so GitHub Actions can run them without the price files.

## Data, privacy and licences

- **GDELT 2.0** (The GDELT Project), public BigQuery dataset `gdelt-bq.gdeltv2`, free and open for any use with citation. Only actor **role codes** are queried (`USAGOV`, `CHNGOV`, `RUSGOV`, EU institutions): never names of people or organisations (GDPR data minimisation). This is also why "the president" cannot be separated from "the government".
- **Prices:** Nasdaq.com historical data, used locally and **not republished**. Only derived statistics (effect sizes, p-values, average daily move) are published.
- **VWCE** (Vanguard FTSE All-World, EUR) is not on Nasdaq.com; **VT** (FTSE Global All Cap) is its stand-in. VWCE's EUR/USD currency effect is not covered.

## Limits

GDELT codes news coverage automatically and is noisy; daily data can't separate the time of a statement within the day; US-listed ETFs trade in US hours, so Asian news is partly priced in already; prices are not dividend-adjusted (little effect on daily swing sizes); "no clear effect" means none detectable with daily data, not that single big events never matter. GDELT has short gaps in June–July 2025 (see the data-quality report).

*Research on public data, not investment advice.*
