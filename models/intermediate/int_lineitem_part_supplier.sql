{{ config(materialized='view') }}

with lineitem as (
    select * from {{ ref('stg_lineitem') }}
),

partsupp as (
    select * from {{ ref('stg_partsupp') }}
),

part as (
    select * from {{ ref('stg_part') }}
),

supplier as (
    select * from {{ ref('stg_supplier') }}
),

nation as (
    select * from {{ ref('stg_nation') }}
),

region as (
    select * from {{ ref('stg_region') }}
),

enriched as (
    select
        li.order_key,
        li.part_key,
        li.supplier_key,
        li.line_number,
        li.quantity,
        li.extended_price,
        li.discount,
        li.tax,
        li.return_flag,
        li.ship_mode,
        ps.supply_cost,
        ps.available_qty,
        p.part_name,
        p.brand,
        p.part_type,
        p.part_size,
        p.container,
        s.supplier_name,
        n.nation_name      as supplier_nation,
        r.region_name      as supplier_region
    from lineitem li
    inner join partsupp ps
        on li.part_key = ps.part_key
        and li.supplier_key = ps.supplier_key
    left join part p
        on li.part_key = p.part_key
    left join supplier s
        on li.supplier_key = s.supplier_key
    left join nation n
        on s.nation_key = n.nation_key
    left join region r
        on n.region_key = r.region_key
)

select * from enriched
