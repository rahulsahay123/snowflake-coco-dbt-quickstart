{{ config(materialized='table') }}

with orders_enriched as (
    select * from {{ ref('int_orders_enriched') }}
),

lineitem as (
    select * from {{ ref('stg_lineitem') }}
),

revenue as (
    select
        oe.market_segment,
        oe.region_name,
        sum(li.quantity * li.extended_price * (1 - li.discount))     as total_net_revenue,
        count(distinct oe.order_key)                                 as total_orders,
        sum(li.quantity * li.extended_price * (1 - li.discount))
            / nullif(count(distinct oe.order_key), 0)               as avg_order_value
    from orders_enriched oe
    inner join lineitem li
        on oe.order_key = li.order_key
    group by
        oe.market_segment,
        oe.region_name
)

select * from revenue
