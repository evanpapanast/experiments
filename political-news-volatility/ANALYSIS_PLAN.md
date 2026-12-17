# Analysis plan for the second stage (written before running it)

Stage 1 (GJR-GARCH-X, event study) is done. Stage 2 adds two models to test the same question with a cleaner
volatility measure and over longer horizons. These rules were fixed before any stage-2 result was seen.

**Volatility measure.** Overnight gap plus Garman–Klass intraday range, from daily open, high, low and close
(`σ² = ln(O/C₋₁)² + 0.5·ln(H/L)² − (2ln2−1)·ln(C/O)²`), in % per day, modelled in logs. The overnight part
matters because European and Asian news often arrives while US markets are closed.

**News days.** Same definition as stage 1: each leadership's 5% most negative and 5% most positive sentiment days
(8 dummies, entered together, so each effect is net of the others).

**Model A: HAR-X.** log volatility over the next h days (h = 1, 5, 22) on yesterday's, last week's and last month's
log volatility plus the 8 news-day dummies. Newey–West standard errors. Out-of-sample: fit 2017–2022,
forecast 2023–2026, compare squared errors with and without news (Diebold–Mariano).

**Model B: local projections.** For each horizon h = 0…20 trading days: log volatility on day t+h, and the
cumulative return from t to t+h, on the 8 news-day dummies at t, controlling for the HAR volatility terms at t−1
and the previous 5 days' news. Newey–West standard errors with h+1 lags.

**What counts as a finding.**
1. An effect counts only if it is statistically clear (p < 0.05) in **both** the stage-1 fair comparison
   (or GJR-GARCH-X) **and** HAR-X at h = 1, for the same ETF and leadership.
2. A longer-horizon effect counts only if the local-projection path is clear at **3 or more consecutive** horizons.
3. With 4 ETFs × 4 leaderships × 2 news types, about 1–2 "clear" results are expected by chance; single isolated
   hits are reported as "not confirmed".
4. If stage 2 contradicts stage 1, both results are shown and the report says so.
