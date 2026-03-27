{{ config(materialized='view') }}

with orders as (
    select * from {{ ref('stg_orders') }}
),

customer as (
    select * from {{ ref('stg_customer') }}
),

nation as (
    select * from {{ ref('stg_nation') }}
),

region as (
    select * from {{ ref('stg_region') }}
),

enriched as (
    select
        o.order_key,
        o.customer_key,
        o.order_status,
        o.total_price,
        o.order_date,
        o.order_priority,
        o.clerk,
        o.ship_priority,
        c.customer_name,
        c.market_segment,
        n.nation_name,
        r.region_name,
        o.dbt_loaded_at
    from orders o
    left join customer c on o.customer_key = c.customer_key
    left join nation n on c.nation_key = n.nation_key
    left join region r on n.region_key = r.region_key
)

select * from enriched
