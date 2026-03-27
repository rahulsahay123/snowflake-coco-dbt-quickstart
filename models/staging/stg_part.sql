{{ config(materialized='view') }}

with source as (
    select * from {{ source('tpch', 'PART') }}
),

renamed as (
    select
        p_partkey        as part_key,
        p_name           as part_name,
        p_mfgr           as manufacturer,
        p_brand          as brand,
        p_type           as part_type,
        p_size           as part_size,
        p_container      as container,
        p_retailprice::decimal(15,2) as retail_price,
        p_comment        as comment,
        current_timestamp() as dbt_loaded_at
    from source
)

select * from renamed
