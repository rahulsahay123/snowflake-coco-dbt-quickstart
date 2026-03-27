{{ config(materialized='view') }}

with lineitem as (
    select * from {{ ref('stg_lineitem') }}
),

return_agg as (
    select
        part_key,
        supplier_key,
        count(*)                                            as total_lineitems,
        count_if(return_flag = 'R')                         as returned_lineitems,
        count_if(return_flag != 'R')                        as non_returned_lineitems,
        sum(case when return_flag = 'R' then quantity else 0 end)
                                                            as total_qty_returned,
        count_if(return_flag = 'R') / nullif(count(*), 0)  as return_rate
    from lineitem
    group by
        part_key,
        supplier_key
)

select * from return_agg
