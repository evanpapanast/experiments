-- Daily political-news signals per actor from GDELT 2.0 (public BigQuery dataset).
-- GDPR: only country/role codes are selected. No names of people or organisations.
-- Cost: one scan of ~49 GB (inside BigQuery's free 1 TB/month query allowance).
WITH e AS (
  SELECT PARSE_DATE('%Y%m%d', CAST(SQLDATE AS STRING)) AS d,
    CASE WHEN Actor1Code = 'USAGOV' THEN 'US'      -- US government / leadership
         WHEN Actor1Code = 'CHNGOV' THEN 'CN'      -- China government / leadership
         WHEN Actor1Code = 'RUSGOV' THEN 'RU'      -- Russia government / leadership
         WHEN Actor1KnownGroupCode = 'EEC' THEN 'EU' -- European Union institutions
    END AS actor,
    QuadClass, GoldsteinScale, AvgTone, NumMentions
  FROM `gdelt-bq.gdeltv2.events_partitioned`
  WHERE _PARTITIONTIME >= TIMESTAMP('2015-03-01')
    AND IsRootEvent = 1 AND SQLDATE >= 20150301
    AND (Actor1Code IN ('USAGOV','CHNGOV','RUSGOV') OR Actor1KnownGroupCode = 'EEC'))
SELECT d, actor,
  COUNT(*)          AS n_events,
  SUM(NumMentions)  AS mentions,
  SAFE_DIVIDE(SUM(GoldsteinScale * NumMentions), SUM(NumMentions)) AS goldstein_w,  -- -10 conflict .. +10 cooperation
  SAFE_DIVIDE(SUM(AvgTone * NumMentions), SUM(NumMentions))        AS tone_w,       -- article tone
  SAFE_DIVIDE(SUM(IF(QuadClass IN (3,4), NumMentions, 0)), SUM(NumMentions)) AS conflict_share
FROM e
GROUP BY d, actor
ORDER BY d, actor;
