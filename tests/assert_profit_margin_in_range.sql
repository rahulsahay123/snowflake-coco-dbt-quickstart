-- Sanity check: no row in mart_parts_profitability should have
-- a profit margin below -100% or above 100%.

select
    brand,
    part_type,
    ship_mode,
    supplier_region,
    profit_margin_pct
from {{ ref('mart_parts_profitability') }}
where profit_margin_pct < -100
   or profit_margin_pct > 100
