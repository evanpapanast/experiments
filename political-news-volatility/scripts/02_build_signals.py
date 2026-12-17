"""Turn daily GDELT signals into one 'news shock' per actor per trading day.
Sentiment = average of the z-scored cooperation/conflict score (Goldstein) and article tone,
measured against the previous 250 days so slow changes in news coverage don't bias it.
Weekend/holiday news is pooled into the next trading day."""
import pandas as pd, numpy as np, pathlib
ROOT = pathlib.Path(__file__).resolve().parents[1]
g = pd.read_csv(ROOT / "data/gdelt_daily_signals.csv", parse_dates=["date"])
ret = pd.read_csv(ROOT / "data/local/returns.csv", parse_dates=["date"])
tdays = pd.DatetimeIndex(sorted(ret.date.unique()))
# before the price history starts, use weekdays as the calendar so the 250-day baseline can warm up
tdays = pd.bdate_range(g.date.min(), tdays.min() - pd.Timedelta(days=1)).union(tdays)
# map every calendar day to the trading day whose return it can affect (same day or next open)
cal = pd.DataFrame({"date": pd.date_range(g.date.min(), tdays.max())})
cal["tday"] = tdays[np.searchsorted(tdays, cal.date)].where(np.searchsorted(tdays, cal.date) < len(tdays))
g = g.merge(cal, on="date").dropna(subset=["tday"])
agg = (g.assign(gw=g.goldstein_w * g.mentions, tw=g.tone_w * g.mentions, cw=g.conflict_share * g.mentions)
         .groupby(["tday", "actor"])[["gw", "tw", "cw", "mentions"]].sum())
agg["goldstein"] = agg.gw / agg.mentions; agg["tone"] = agg.tw / agg.mentions
agg = agg[["goldstein", "tone", "mentions"]].reset_index().rename(columns={"tday": "date"})
out = []
for a, d in agg.groupby("actor"):
    d = d.sort_values("date").set_index("date")
    def z(s):
        m, sd = s.rolling(250, min_periods=120).mean().shift(1), s.rolling(250, min_periods=120).std().shift(1)
        return (s - m) / sd
    d["sentiment_z"] = ((z(d.goldstein) + z(d.tone)) / 2)
    d["sentiment_z"] = d.sentiment_z / d.sentiment_z.std()          # rescale to 1 SD
    d["attention_z"] = z(np.log(d.mentions))
    d["actor"] = a
    out.append(d.reset_index())
s = pd.concat(out)
s = s[s.date >= tdays.min()]
s["neg"] = s.sentiment_z.clip(upper=0).abs(); s["pos"] = s.sentiment_z.clip(lower=0)
s.to_csv(ROOT / "data/news_shocks.csv", index=False)
w = s.pivot(index="date", columns="actor", values="sentiment_z")
print("trading days with signals:", len(w), "| missing:", w.isna().sum().to_dict())
print("correlation between actors' sentiment:\n", w.corr().round(2))
