# Data dictionary

| File | Grain | Columns |
|---|---|---|
| `data/gdelt_daily_signals.csv` | calendar day × actor | `n_events` root events where the actor acts · `mentions` total mentions · `goldstein_w` mention-weighted Goldstein score (−10 conflict … +10 cooperation) · `tone_w` mention-weighted article tone · `conflict_share` share of mentions in conflict classes (QuadClass 3–4) |
| `data/news_shocks.csv` | trading day × actor | `goldstein`, `tone`, `mentions` pooled to the trading day · `sentiment_z` news shock in SD (negative = bad news) · `attention_z` z-score of log mentions · `neg`, `pos` negative / positive half of `sentiment_z` |
| `data/event_study.csv` | actor × news type × ETF | `n_days` extreme days · `move_day0_pct` average move vs. normal day (pp) · `vol_change_day0_pct` % change in average absolute move · `cum_move_day0_3_pct` cumulative abnormal move days 0–3 · `p_*` bootstrap p-values |
| `data/robustness.csv` | ETF × actor × news type × sample | `raw_vol_change_pct` vs. average day · `adjusted_vol_change_pct` vs. GARCH-expected volatility · `p_raw`, `p_adjusted` |
| `data/garch_x_coefficients.csv` | ETF × actor × news sign | `delta` variance coefficient · `vol_change_per_1sd_pct` = exp(δ/2)−1 · `se`, `p` (inverse-Hessian) · `return_effect_per_1sd_pct` mean-equation effect |
| `data/garch_x_actor_tests.csv` | ETF × actor | `LR` likelihood-ratio statistic for dropping that actor's news (ALL = all news) · `df` · `p` |
| `data/garch_x_out_of_sample.csv` | ETF | `qlike_no_news`, `qlike_with_news` mean QLIKE 2023–2026 · `improvement_pct` (negative = news made forecasts worse) · `dm_stat`, `p` Diebold–Mariano |
| `data/typical_moves.csv` | ETF | `avg_abs_move_pct` average absolute daily move |
| `data/price_quality.json` | ETF | results of the local price checks (rows, dates, duplicates, bad prices, gaps, stale runs) |
| `data/har_x_effects.csv` | ETF × horizon × actor × news sign | `h` horizon in trading days (1, 5, 22) · `vol_change_pct` % change in volatility on/after a news day · `ci_low`, `ci_high` 95% range · `p` |
| `data/har_x_out_of_sample.csv` | ETF × horizon | `mse_no_news`, `mse_with_news` 2023–2026 squared errors of log volatility · `improvement_pct` (negative = worse with news) · `dm_stat`, `p` |
| `data/local_projections.csv` | ETF × outcome × horizon × actor × news sign | `outcome` volatility (effect in %) or cumulative_return (effect in pp) · `h` 0–20 days · `effect`, `ci_low`, `ci_high`, `p` |
| `data/stage2_diagnostics.csv` | check × ETF × actor × sample | extra checks not in the analysis plan: HAR-X without COVID (`value` in %), EU positive-news 15-day return gap by period (`value` in pp) |
| `data/gdelt_daily_econ_policy.csv` | calendar day × actor | `econ_conflict_mentions` mentions of sanctions, embargoes, economic threats (CAMEO 1312, 163, 1211, 1621) · `econ_coop_mentions` economic cooperation (061, 0311) · `all_mentions` |
| `data/validation.csv` | test × item × ETF | `test` signal check, minimum detectable effect, injection, placebo, previous-day news, econ signal check, econ activity HAR-X · `value`, `value2`, `value3` as described in `note` |

Actor codes: `US` = GDELT `USAGOV`, `CN` = `CHNGOV`, `RU` = `RUSGOV`, `EU` = known group `EEC` (European Union institutions).
