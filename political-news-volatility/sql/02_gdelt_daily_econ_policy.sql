-- Validation signal: economic-policy actions per actor per day (CAMEO event codes), GDELT 2.0 public BigQuery data.
-- GDPR: only country/role codes. Cost: one scan of ~31 GB (inside BigQuery's free 1 TB/month).
-- econ_conflict: 1312 threaten sanctions/boycott/embargo, 163 impose embargo/boycott/sanctions,
--                1211 reject economic cooperation, 1621 reduce or stop economic assistance
-- econ_coop:     061 cooperate economically, 0311 express intent to cooperate economically
SELECT PARSE_DATE('%Y%m%d', CAST(SQLDATE AS STRING)) AS d,
  CASE WHEN Actor1Code = 'USAGOV' THEN 'US' WHEN Actor1Code = 'CHNGOV' THEN 'CN'
       WHEN Actor1Code = 'RUSGOV' THEN 'RU' WHEN Actor1KnownGroupCode = 'EEC' THEN 'EU' END AS actor,
  SUM(IF(EventCode IN ('1312','163','1211','1621'), NumMentions, 0)) AS econ_conflict_mentions,
  SUM(IF(EventCode IN ('061','0311'), NumMentions, 0)) AS econ_coop_mentions,
  SUM(NumMentions) AS all_mentions
FROM `gdelt-bq.gdeltv2.events_partitioned`
WHERE _PARTITIONTIME >= TIMESTAMP('2015-03-01') AND IsRootEvent = 1 AND SQLDATE >= 20150301
  AND (Actor1Code IN ('USAGOV','CHNGOV','RUSGOV') OR Actor1KnownGroupCode = 'EEC')
GROUP BY d, actor
ORDER BY d, actor;
