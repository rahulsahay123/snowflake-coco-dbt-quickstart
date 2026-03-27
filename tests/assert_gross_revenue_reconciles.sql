-- Reconciliation test: gross revenue in mart_parts_profitability
-- should match within 1% of the raw LINEITEM source calculation.
-- This test intentionally queries the raw source to validate data integrity.

with mart_total as (
    select sum(gross_revenue) as mart_gross_revenue
    from {{ ref('mart_parts_profitability') }}
),

raw_total as (
    select sum(l_extendedprice * (1 - l_discount)) as raw_gross_revenue
    from {{ source('tpch', 'LINEITEM') }}
),

comparison as (
    select
        m.mart_gross_revenue,
        r.raw_gross_revenue,
        abs(m.mart_gross_revenue - r.raw_gross_revenue)
            / nullif(r.raw_gross_revenue, 0) * 100 as pct_difference
    from mart_total m
    cross join raw_total r
)

select *
from comparison
where pct_difference > 1
