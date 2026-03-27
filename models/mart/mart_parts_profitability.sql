{{ config(materialized='table') }}

with lps as (
    select * from {{ ref('int_lineitem_part_supplier') }}
),

profitability as (
    select
        brand,
        part_type,
        ship_mode,
        supplier_region,
        sum(extended_price * (1 - discount))                        as gross_revenue,
        sum(extended_price * discount + extended_price * tax)       as total_cost,
        sum(extended_price * (1 - discount))
            - sum(extended_price * discount + extended_price * tax) as net_profit,
        (sum(extended_price * (1 - discount))
            - sum(extended_price * discount + extended_price * tax))
            / nullif(sum(extended_price * (1 - discount)), 0) * 100 as profit_margin_pct,
        sum((extended_price * (1 - discount)) - (supply_cost * quantity))
                                                                    as supply_chain_profit,
        count(distinct order_key)                                   as total_orders,
        count(*)                                                    as total_lineitems,
        count_if(return_flag = 'R') / nullif(count(*), 0)          as return_rate,
        sum(case when return_flag = 'R' then quantity else 0 end)  as total_qty_returned,
        (count_if(return_flag = 'R') / nullif(count(*), 0))
            * sum(case when return_flag = 'R' then quantity else 0 end)
            / nullif(count(distinct order_key), 0)                  as return_risk_score
    from lps
    group by
        brand,
        part_type,
        ship_mode,
        supplier_region
)

select * from profitability
