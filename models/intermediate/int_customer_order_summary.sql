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

customer_summary as (
    select
        o.customer_key,
        c.customer_name,
        c.market_segment,
        n.nation_name,
        count(o.order_key)  as total_orders,
        sum(o.total_price)  as total_spend,
        min(o.order_date)   as first_order_date,
        max(o.order_date)   as last_order_date,
        datediff('month', min(o.order_date), max(o.order_date)) as tenure_months
    from orders o
    left join customer c on o.customer_key = c.customer_key
    left join nation n on c.nation_key = n.nation_key
    group by
        o.customer_key,
        c.customer_name,
        c.market_segment,
        n.nation_name
)

select * from customer_summary
