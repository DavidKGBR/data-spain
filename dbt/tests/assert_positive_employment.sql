-- assert_positive_employment.sql
-- Custom test: ensures that employment rate is never negative.
-- dbt expects this query to return zero rows for the test to pass.

select
    periodo,
    comunidad_autonoma,
    tasa_empleo
from {{ ref('mart_aragon_employment') }}
where tasa_empleo < 0
