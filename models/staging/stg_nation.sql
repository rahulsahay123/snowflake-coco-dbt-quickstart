{{ config(materialized='view') }}

with source as (
    select * from {{ source('tpch', 'NATION') }}
),

renamed as (
    select
        n_nationkey      as nation_key,
        n_name           as nation_name,
        n_regionkey      as region_key,
        n_comment        as comment,
        current_timestamp() as dbt_loaded_at
    from source
)

select * from renamed
