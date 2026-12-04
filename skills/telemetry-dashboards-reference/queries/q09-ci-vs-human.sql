-- Q09 CI versus human split. example: the resource carries com.example.ci.provider in CI. sample: the attribute org.sample.ci.
-- Same question, two vocabularies, so it needs a CASE per tool. A split by caller belongs to records, never to metric dimensions (TEL-SIG-04).
WITH c AS (
  SELECT service_name AS tool,
         CASE WHEN service_name = 'example' THEN attr(res, 'com.example.ci.provider') IS NOT NULL ELSE attr(attrs, 'org.sample.ci')::BOOLEAN END AS is_ci,
         attr(attrs, 'process.exit.code')::INT AS exit_code,
         coalesce(attr(attrs, 'com.example.command.duration'), attr(attrs, 'org.sample.command.duration'))::DOUBLE AS dur_s
  FROM logs WHERE event_name IN ('com.example.command', 'org.sample.command'))
SELECT tool, CASE WHEN is_ci THEN 'ci' ELSE 'human' END AS actor, count(*) AS commands,
       round(100.0 * count(*) / sum(count(*)) OVER (PARTITION BY tool), 1) AS pct_of_tool,
       round(100.0 * count(*) FILTER (exit_code <> 0) / count(*), 1) AS error_pct, round(quantile_cont(dur_s, 0.5), 2) AS p50_s
FROM c GROUP BY tool, is_ci ORDER BY tool, actor;
