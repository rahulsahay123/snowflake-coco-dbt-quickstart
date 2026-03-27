{{ config(materialized='view') }}

with source as (
    select * from {{ source('tpch', 'PARTSUPP') }}
),

renamed as (
    select
        ps_partkey       as part_key,
        ps_suppkey       as supplier_key,
        ps_availqty      as available_qty,
        ps_supplycost::decimal(15,2) as supply_cost,
        ps_comment       as comment,
        current_timestamp() as dbt_loaded_at
    from source
)

select * from renamed
