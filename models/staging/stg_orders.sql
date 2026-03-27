{{ config(materialized='view') }}

with source as (
    select * from {{ source('tpch', 'ORDERS') }}
),

renamed as (
    select
        o_orderkey          as order_key,
        o_custkey           as customer_key,
        o_orderstatus       as order_status,
        o_totalprice::decimal(15,2) as total_price,
        o_orderdate::date   as order_date,
        o_orderpriority     as order_priority,
        o_clerk             as clerk,
        o_shippriority      as ship_priority,
        o_comment           as comment,
        current_timestamp() as dbt_loaded_at
    from source
)

select * from renamed
