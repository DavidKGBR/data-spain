-- mart_spain_labor_trends.sql
-- National comparison table: contextualises Aragón against the Spanish average.
-- Shows each community's metrics alongside the national average for the same period.

with regional as (
    select * from {{ ref('int_labor_by_region') }}
),

-- National average per period
national_avg as (
    select
        periodo,
        anio,
        trimestre,
        avg(tasa_desempleo)   as avg_nacional_desempleo,
        avg(tasa_empleo)      as avg_nacional_empleo,
        sum(poblacion_activa) as total_nacional_poblacion_activa
    from regional
    group by periodo, anio, trimestre
),

-- Join each community with the national average
enriched as (
    select
        r.periodo,
        r.anio,
        r.trimestre,
        r.comunidad_autonoma,
        r.codigo_comunidad_autonoma,
        r.is_aragon,

        r.tasa_desempleo,
        r.tasa_empleo,
        r.poblacion_activa,
        r.tasa_desempleo_ma4,

        n.avg_nacional_desempleo,
        n.avg_nacional_empleo,

        -- Difference vs national average (positive = worse than average)
        round(r.tasa_desempleo - n.avg_nacional_desempleo, 2) as diff_vs_nacional_desempleo,
        round(r.tasa_empleo - n.avg_nacional_empleo, 2)       as diff_vs_nacional_empleo,

        -- Rank among all communities (1 = lowest unemployment)
        rank() over (
            partition by r.periodo
            order by r.tasa_desempleo
        ) as ranking_desempleo

    from regional r
    inner join national_avg n
        on r.periodo = n.periodo
)

select * from enriched
order by anio, trimestre, ranking_desempleo
