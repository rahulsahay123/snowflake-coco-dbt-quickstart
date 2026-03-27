{{ config(materialized='view') }}

with source as (
    select * from {{ source('tpch', 'REGION') }}
),

renamed as (
    select
        r_regionkey      as region_key,
        r_name           as region_name,
        r_comment        as comment,
        current_timestamp() as dbt_loaded_at
    from source
)

select * from renamed
