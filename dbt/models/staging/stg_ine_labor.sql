-- stg_ine_labor.sql
-- Staging model: reads from the silver layer and applies standard
-- renaming and type casting for downstream consumption.

with source as (
    select * from {{ source('ine', 'silver_epa') }}
),

renamed as (
    select
        cast(periodo            as varchar(10))  as periodo,
        cast(anio               as int)          as anio,
        cast(trimestre          as int)          as trimestre,
        cast(comunidad_autonoma as varchar(100)) as comunidad_autonoma,
        cast(codigo_comunidad_autonoma as varchar(5)) as codigo_comunidad_autonoma,
        cast(tasa_desempleo     as decimal(5,2)) as tasa_desempleo,
        cast(tasa_empleo        as decimal(5,2)) as tasa_empleo,
        cast(poblacion_activa   as bigint)       as poblacion_activa,
        cast(is_aragon          as bit)          as is_aragon,
        cast(ingestion_timestamp as datetime2)   as ingestion_timestamp,
        source_system
    from source
)

select * from renamed
