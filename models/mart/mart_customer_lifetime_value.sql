{{ config(materialized='table') }}

with customer_summary as (
    select * from {{ ref('int_customer_order_summary') }}
),

clv_by_nation_segment as (
    select
        nation_name,
        market_segment,
        count(*)                                                    as total_customers,
        sum(total_spend)                                            as total_spend,
        sum(total_orders)                                           as total_orders,
        sum(total_spend) / nullif(sum(total_orders), 0)             as avg_order_value,
        avg(tenure_months)                                          as avg_tenure_months,
        avg(total_spend)                                            as avg_customer_total_spend,
        avg(total_orders)                                           as avg_orders_per_customer,
        avg(total_spend / nullif(tenure_months, 0))                 as avg_spend_per_month
    from customer_summary
    group by
        nation_name,
        market_segment
)

select * from clv_by_nation_segment
