-- Verification for 001_grants_capture.sql.
-- Target-agnostic: run against local or Railway with the same output.
-- Takes no arguments and writes nothing; safe to run against production.

\echo '=== schemas (expect: grants) ==='
\dn

\echo ''
\echo '=== tables in grants (expect: 11) ==='
\dt grants.*

\echo ''
\echo '=== table count ==='
SELECT count(*) AS table_count,
       CASE WHEN count(*) = 11 THEN 'PASS' ELSE 'FAIL' END AS result
FROM information_schema.tables
WHERE table_schema = 'grants' AND table_type = 'BASE TABLE';

\echo ''
\echo '=== seed row in grants.match_profile (expect: 5 states) ==='
SELECT version,
       is_active,
       geographies,
       array_length(geographies, 1) AS n_states,
       array_length(focus_areas, 1) AS n_focus_areas,
       array_length(support_types, 1) AS n_support_types,
       min_lead_days
FROM grants.match_profile;

\echo ''
\echo '=== seed assertion ==='
SELECT CASE
         WHEN count(*) = 1 AND min(array_length(geographies, 1)) = 5
           THEN 'PASS - 1 seed row with 5 states'
         ELSE 'FAIL'
       END AS result
FROM grants.match_profile
WHERE is_active;

\echo ''
\echo '=== forward-reference FK resolved (expect: sightings -> opportunities) ==='
SELECT conname,
       conrelid::regclass  AS from_table,
       confrelid::regclass AS to_table,
       confdeltype         AS on_delete
FROM pg_constraint
WHERE contype = 'f'
  AND conrelid = 'grants.sightings'::regclass;
