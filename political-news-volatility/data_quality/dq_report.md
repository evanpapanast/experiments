# Data quality report: political news vs. ETF volatility

**15 of 17 checks pass**, 0 fail, 2 warnings.

| ID | Category | Severity | Rule | Status | Failures | Detail |
|---|---|---|---|---|---|---|
| Q01 | Privacy | FAIL | Data files contain only approved columns | PASS | 0 |  |
| Q02 | Privacy | FAIL | No column that could hold names of people or organisations | PASS | 0 |  |
| Q03 | Privacy | FAIL | Actors are only the four role codes US/EU/CN/RU | PASS | 0 | set() |
| Q04 | Licensing | FAIL | No price columns are published (Nasdaq.com data stays local) | PASS | 0 |  |
| Q05 | Licensing | FAIL | data/local/ (raw prices) is git-ignored | PASS | 0 |  |
| Q06 | Integrity | FAIL | One row per date and actor | PASS | 0 |  |
| Q07 | Integrity | FAIL | Goldstein score within -10..+10 | PASS | 0 |  |
| Q08 | Integrity | FAIL | Conflict share within 0..1 | PASS | 0 |  |
| Q09 | Completeness | WARN | No missing days in the GDELT series | WARN | 11 | 11 gaps across actors |
| Q10 | Completeness | WARN | Each actor has at least 20 events per day (enough to score tone) | WARN | 62 | 62 thin days |
| Q11 | Consistency | FAIL | Negative/positive shocks are the two halves of the sentiment score | PASS | 0 |  |
| Q12 | Consistency | FAIL | All p-values are between 0 and 1 | PASS | 0 |  |
| Q13 | Completeness | FAIL | Every actor x ETF x test combination is present | PASS | 0 |  |
| Q14 | Model | WARN | Likelihood-ratio statistics are not negative (optimizer converged) | PASS | 0 |  |
| Q15 | Integrity | FAIL | All four price files passed the local price checks | PASS | 0 | VT 2512 rows, SPY 2512 rows, VGK 2512 rows, MCHI 2512 rows |
| Q16 | Report | FAIL | Numbers written in the report text match the result files | PASS | 0 |  |
| Q17 | Privacy | FAIL | Event descriptions use only reviewed words (no names of people or organisations) | PASS | 0 |  |
