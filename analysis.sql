CREATE VIEW analysis AS
WITH series AS (
 SELECT period, geo, dguid,
 MAX(CASE WHEN measure='Remand' THEN value END) AS remand,
 MAX(CASE WHEN measure='Sentenced' THEN value END) AS sentenced,
 MAX(CASE WHEN measure='Other custodial statuses' THEN value END) AS other_custody,
 MAX(CASE WHEN measure='Total custodial admissions' THEN value END) AS custody,
 MAX(CASE WHEN measure='Total community admissions' THEN value END) AS community
 FROM facts GROUP BY period, geo, dguid
)
SELECT
 period,
 geo,
 dguid,
 remand,
 sentenced,
 other_custody,
 custody,
 community,
 CASE
  WHEN remand IS NOT NULL AND custody IS NOT NULL AND custody > 0
  THEN 100.0 * remand / custody
 END AS remand_pct,
 custody - remand - sentenced - other_custody AS residual
FROM series;

CREATE VIEW analysis_extended AS
SELECT
 period,
 geo,
 dguid,
 CASE WHEN geo = 'Provinces and territories' THEN 1 ELSE 0 END AS is_aggregate,
 remand,
 sentenced,
 other_custody,
 custody,
 community,
 remand_pct,
 CASE
  WHEN sentenced IS NOT NULL AND custody IS NOT NULL AND custody > 0
  THEN 100.0 * sentenced / custody
 END AS sentenced_pct,
 CASE
  WHEN other_custody IS NOT NULL AND custody IS NOT NULL AND custody > 0
  THEN 100.0 * other_custody / custody
 END AS other_custody_pct,
 CASE
  WHEN remand IS NOT NULL AND sentenced IS NOT NULL
  THEN remand + sentenced
 END AS remand_plus_sentenced,
 CASE
  WHEN remand IS NOT NULL AND sentenced IS NOT NULL AND (remand + sentenced) > 0
  THEN 100.0 * remand / (remand + sentenced)
 END AS remand_pct_excl_other,
 residual,
 CASE
  WHEN custody IS NULL AND remand IS NULL AND sentenced IS NULL AND other_custody IS NULL
   THEN 'all_custody_missing'
  WHEN custody IS NOT NULL AND remand IS NOT NULL AND sentenced IS NOT NULL AND other_custody IS NOT NULL AND residual = 0
   THEN 'reconciled'
  WHEN custody IS NOT NULL AND remand IS NOT NULL AND sentenced IS NOT NULL AND other_custody IS NOT NULL AND residual != 0
   THEN 'nonzero_residual'
  ELSE 'missing_component'
 END AS reconciliation_status
FROM analysis;

CREATE VIEW ontario_primary AS
SELECT
 period,
 geo,
 remand,
 sentenced,
 other_custody,
 custody,
 community,
 remand_pct,
 remand_pct_excl_other,
 residual,
 remand - LAG(remand) OVER (ORDER BY period) AS remand_yoy_change,
 sentenced - LAG(sentenced) OVER (ORDER BY period) AS sentenced_yoy_change,
 other_custody - LAG(other_custody) OVER (ORDER BY period) AS other_custody_yoy_change,
 custody - LAG(custody) OVER (ORDER BY period) AS custody_yoy_change,
 community - LAG(community) OVER (ORDER BY period) AS community_yoy_change,
 remand_pct - LAG(remand_pct) OVER (ORDER BY period) AS remand_pct_yoy_pp,
 remand_pct_excl_other - LAG(remand_pct_excl_other) OVER (ORDER BY period) AS remand_pct_excl_other_yoy_pp
FROM analysis_extended
WHERE geo = 'Ontario'
  AND period BETWEEN '2019/2020' AND '2023/2024'
ORDER BY period;

CREATE VIEW reconciliation_exceptions AS
SELECT
 period,
 geo,
 dguid,
 is_aggregate,
 remand,
 sentenced,
 other_custody,
 custody,
 community,
 residual,
 reconciliation_status
FROM analysis_extended
WHERE reconciliation_status != 'reconciled'
ORDER BY geo, period;
