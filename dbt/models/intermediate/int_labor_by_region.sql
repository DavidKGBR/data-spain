-- int_labor_by_region.sql
-- Intermediate aggregation by region and period.
-- Calculates a 4-quarter moving average to smooth seasonality.

with staged as (
    select * from {{ ref('stg_ine_labor') }}
),

aggregated as (
    select
        periodo,
        anio,
        trimestre,
        comunidad_autonoma,
        codigo_comunidad_autonoma,
        is_aragon,

        avg(tasa_desempleo)   as tasa_desempleo,
        avg(tasa_empleo)      as tasa_empleo,
        sum(poblacion_activa) as poblacion_activa,

        -- 4-quarter moving average (smooths seasonal effects)
        avg(avg(tasa_desempleo)) over (
            partition by comunidad_autonoma
            order by anio, trimestre
            rows between 3 preceding and current row
        ) as tasa_desempleo_ma4,

        avg(avg(tasa_empleo)) over (
            partition by comunidad_autonoma
            order by anio, trimestre
            rows between 3 preceding and current row
        ) as tasa_empleo_ma4

    from staged
    group by
        periodo,
        anio,
        trimestre,
        comunidad_autonoma,
        codigo_comunidad_autonoma,
        is_aragon
)

select * from aggregated
