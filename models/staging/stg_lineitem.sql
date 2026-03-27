{{ config(materialized='view') }}

with source as (
    select * from {{ source('tpch', 'LINEITEM') }}
),

renamed as (
    select
        l_orderkey       as order_key,
        l_partkey        as part_key,
        l_suppkey        as supplier_key,
        l_linenumber     as line_number,
        l_quantity::decimal(15,2)       as quantity,
        l_extendedprice::decimal(15,2)  as extended_price,
        l_discount::decimal(15,2)       as discount,
        l_tax::decimal(15,2)            as tax,
        l_returnflag     as return_flag,
        l_linestatus     as line_status,
        l_shipdate::date as ship_date,
        l_commitdate::date as commit_date,
        l_receiptdate::date as receipt_date,
        l_shipinstruct   as ship_instruct,
        l_shipmode       as ship_mode,
        l_comment        as comment,
        current_timestamp() as dbt_loaded_at
    from source
)

select * from renamed
