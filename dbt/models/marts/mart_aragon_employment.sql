-- mart_aragon_employment.sql
-- Final table: Aragón employment time series, ready for Power BI.
-- Includes year-over-year (YoY) change for trend analysis.

with aragon as (
    select * from {{ ref('int_labor_by_region') }}
    where is_aragon = 1
),

with_yoy as (
    select
        periodo,
        anio,
        trimestre,
        comunidad_autonoma,

        tasa_desempleo,
        tasa_empleo,
        poblacion_activa,
        tasa_desempleo_ma4,
        tasa_empleo_ma4,

        -- Year-over-year change in unemployment rate (percentage points)
        tasa_desempleo - lag(tasa_desempleo, 4) over (
            order by anio, trimestre
        ) as yoy_desempleo_pp,

        -- Year-over-year change in employment rate (percentage points)
        tasa_empleo - lag(tasa_empleo, 4) over (
            order by anio, trimestre
        ) as yoy_empleo_pp,

        -- YoY percentage change in active population
        case
            when lag(poblacion_activa, 4) over (order by anio, trimestre) > 0
            then round(
                (cast(poblacion_activa as float)
                 - lag(poblacion_activa, 4) over (order by anio, trimestre))
                / lag(poblacion_activa, 4) over (order by anio, trimestre)
                * 100, 2
            )
        end as yoy_poblacion_activa_pct

    from aragon
)

select * from with_yoy
order by anio, trimestre
