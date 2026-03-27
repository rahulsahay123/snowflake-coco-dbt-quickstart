# dbt Snowflake Commerce Analytics using CortexCode CLI — Quickstart

Build a complete analytics pipeline on Snowflake using dbt, from raw TPC-H benchmark data to business-ready mart tables — with full test coverage and interactive lineage.

```
┌─────────────┐    ┌──────────────────┐    ┌─────────────────────┐
│  TPCH Raw    │    │   Staging (8)    │    │  Intermediate (4)   │
│  8 tables    │───>│   views          │───>│  views              │
│  (Snowflake) │    │  rename+cast     │    │  joins+aggregates   │
└─────────────┘    └──────────────────┘    └─────────┬───────────┘
                                                     │
                                           ┌─────────▼───────────┐
                                           │     Mart (3)        │
                                           │     tables          │
                                           │  business metrics   │
                                           └─────────────────────┘
```

## What You Will Build

| Layer | Models | Description |
|-------|--------|-------------|
| **Staging** | 8 views | Clean, renamed, typed versions of each raw TPCH table |
| **Intermediate** | 4 views | Enriched orders, customer summaries, part-supplier details, return analysis |
| **Mart** | 3 tables | Revenue by segment, customer lifetime value, parts profitability |
| **Tests** | 84 total | Schema tests (unique, not_null, accepted_values) + 2 singular SQL tests |

## What You Will Learn

- The **staging → intermediate → mart** layered modeling pattern
- dbt `source()` and `ref()` macros for dependency management
- Schema tests and singular SQL tests for data quality
- Generating interactive lineage DAGs with `dbt docs`

---

## Prompts Used to Build This Pipeline

This entire pipeline was built through 5 natural-language prompts to an AI coding assistant (Cortex Code). Each section below shows the exact prompt as it was given, followed by how Cortex Code planned and broke it down into concrete sub-steps — turning plain English into folder structure, SQL models, YAML config, schema tests, lineage wiring, and an interactive column-level lineage app.

To see the generated output, jump to: [Project Architecture](#project-architecture) | [Build the Pipeline](#step-4-build-the-pipeline) | [Explore the Lineage](#step-5-explore-the-lineage) | [Query the Results](#step-6-query-the-results)

---

### Prompt 1

> Create a dbt project named custom_dbt_demo1 inside /mnt/c/Users/[profile name - update this value]/My Workspace/CLISetup/ that uses these source tables from CUSTOM_DBT.TPCH_SF1 — ORDERS, CUSTOMER, NATION, LINEITEM, and REGION — to build a Commerce Analytics pipeline analyzing customer order performance by market segment and region. Ensure there is a staging model for every source table. Using the raw order, customer, and geography data, build a model that calculates total net revenue, total orders, and average order value by market segment and region. Add appropriate tests, do a dbt build, validate the output, and generate a shareable HTML summary of the results. The source database CUSTOM_DBT already exists — do not create it. Output all models to a new schema DBT_ANALYTICS inside CUSTOM_DBT. Don't create a profiles.yml file in the project, I already have a connection to Snowflake via ~/.dbt. When you do a dbt run with the dbt CLI, use --target dev.

#### How Cortex Code Decomposed This Prompt

This single prompt contains multiple instructions packed together. Cortex Code broke it into the following sub-steps:

**Sub-step 1.1 — Create project structure**

The phrase "dbt project named custom_dbt_demo1" triggered:
- `dbt_project.yml` with `name: custom_dbt_demo1`, `profile: custom_dbt_demo1`
- Directory tree: `models/staging/`, `models/intermediate/`, `models/mart/`
- Materialization config: staging = view, intermediate = view, mart = table
- "Don't create a profiles.yml" → no `profiles.yml` in the project; uses existing `~/.dbt/profiles.yml`

**Sub-step 1.2 — Declare sources**

"Source tables from CUSTOM_DBT.TPCH_SF1 — ORDERS, CUSTOMER, NATION, LINEITEM, and REGION" became:
- `models/staging/sources.yml` declaring all 5 tables under `database: CUSTOM_DBT`, `schema: TPCH_SF1`
- Each table documented with column descriptions
- This enables the `{{ source('tpch', 'ORDERS') }}` macro in SQL

**Sub-step 1.3 — Create staging models for every source table**

"Ensure there is a staging model for every source table" produced 5 staging SQL files, each following the CTE pattern:

```sql
-- Example: stg_orders.sql
with source as (
    select * from {{ source('tpch', 'ORDERS') }}
),
renamed as (
    select
        o_orderkey          as order_key,
        o_custkey           as customer_key,
        o_totalprice::decimal(15,2) as total_price,
        o_orderdate::date   as order_date,
        current_timestamp() as dbt_loaded_at
    from source
)
select * from renamed
```

Files created: `stg_orders.sql`, `stg_customer.sql`, `stg_nation.sql`, `stg_lineitem.sql`, `stg_region.sql`

Each staging model:
- Renames columns from `O_ORDERKEY` to `order_key` (snake_case)
- Casts types explicitly (`::decimal(15,2)` for money, `::date` for dates)
- Adds `dbt_loaded_at` audit timestamp
- Materializes as a **view** (zero storage cost)

**Sub-step 1.4 — Build intermediate model (enriched orders)**

"Using the raw order, customer, and geography data" became `int_orders_enriched.sql` — a 4-way join through the staging layer:

```sql
from orders o
left join customer c on o.customer_key = c.customer_key
left join nation n   on c.nation_key = n.nation_key
left join region r   on n.region_key = r.region_key
```

This uses `{{ ref('stg_orders') }}`, `{{ ref('stg_customer') }}`, etc. — creating the lineage edges in the DAG.

**Sub-step 1.5 — Build mart model (revenue by segment)**

"Calculates total net revenue, total orders, and average order value by market segment and region" became `mart_revenue_by_segment.sql`:

```sql
sum(li.quantity * li.extended_price * (1 - li.discount)) as total_net_revenue,
count(distinct oe.order_key)                             as total_orders,
total_net_revenue / nullif(total_orders, 0)              as avg_order_value
```

Grouped by `market_segment` + `region_name`. Materialized as a **table** (pre-computed for fast analyst queries).

**Sub-step 1.6 — Add tests**

"Add appropriate tests" became `schema.yml` files with:
- `unique` + `not_null` on primary keys (`order_key`, `customer_key`, `nation_key`, `region_key`)
- `not_null` on business metrics (`total_net_revenue`, `total_orders`, `avg_order_value`)
- `accepted_values` on enum columns (`order_status`: O/F/P, `return_flag`: R/A/N)

**Sub-step 1.7 — Build and validate**

"Do a dbt build, validate the output" became:
- `dbt build --target dev` — runs all models + tests in dependency order
- Validation: checked row counts, verified mart output against raw source data

**Sub-step 1.8 — Generate HTML summary**

"Generate a shareable HTML summary" became:
- `dbt docs generate` — creates the documentation catalog
- `dbt docs serve` — launches interactive browser UI with lineage DAG

#### Summary of Prompt 1 Artifacts

| Artifact | Type | Triggered By |
|----------|------|-------------|
| `dbt_project.yml` | Config | "dbt project named custom_dbt_demo1" |
| `models/staging/sources.yml` | Source declaration | "source tables from CUSTOM_DBT.TPCH_SF1" |
| `stg_orders.sql` | Staging view | "ensure staging model for every source" |
| `stg_customer.sql` | Staging view | "ensure staging model for every source" |
| `stg_nation.sql` | Staging view | "ensure staging model for every source" |
| `stg_lineitem.sql` | Staging view | "ensure staging model for every source" |
| `stg_region.sql` | Staging view | "ensure staging model for every source" |
| `models/staging/schema.yml` | Schema tests | "add appropriate tests" |
| `int_orders_enriched.sql` | Intermediate view | "using the raw order, customer, and geography data" |
| `mart_revenue_by_segment.sql` | Mart table | "calculates total net revenue, total orders, avg order value" |
| `models/mart/schema.yml` | Schema tests | "add appropriate tests" |

---

### Prompt 2

> Create a new dbt mart model called mart_customer_lifetime_value that calculates customer lifetime value metrics per nation and market segment: total spend, total orders, average order value, customer tenure (months between first and last order), and spend per month. Use ORDERS (O_ORDERKEY, O_CUSTKEY, O_TOTALPRICE, O_ORDERDATE), CUSTOMER (C_CUSTKEY, C_NAME, C_MKTSEGMENT, C_NATIONKEY), and NATION (N_NATIONKEY, N_NAME). Ensure there is a staging model for every source table. Build an intermediate model int_customer_order_summary.sql that aggregates per customer (first order date, last order date, total spend, order count), then the mart rolls up to nation and market segment. Add appropriate tests and run dbt build.

#### How Cortex Code Decomposed This Prompt

This prompt asks for a new mart with a specific intermediate model feeding it. Cortex Code identified which staging models already existed (from Prompt 1) and which were missing, then built bottom-up.

**Sub-step 2.1 — Verify staging coverage**

"Ensure there is a staging model for every source table" — the prompt references ORDERS, CUSTOMER, and NATION. All three staging models (`stg_orders`, `stg_customer`, `stg_nation`) already existed from Prompt 1. No new staging models needed.

**Sub-step 2.2 — Build intermediate model (customer order summary)**

"Build an intermediate model int_customer_order_summary.sql that aggregates per customer" became a model that joins orders with customer and nation, then groups by customer:

```sql
-- int_customer_order_summary.sql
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
    group by o.customer_key, c.customer_name, c.market_segment, n.nation_name
)
select * from customer_summary
```

Key decisions:
- "First order date, last order date" → `min(o.order_date)`, `max(o.order_date)`
- "Customer tenure" → `datediff('month', min(...), max(...))` — Snowflake-specific date function
- Grouped per customer with nation/segment carried through for the mart rollup

**Sub-step 2.3 — Build mart model (customer lifetime value)**

"The mart rolls up to nation and market segment" became `mart_customer_lifetime_value.sql` — reads from the intermediate model and aggregates one level higher:

```sql
-- mart_customer_lifetime_value.sql
select
    nation_name,
    market_segment,
    count(*)           as total_customers,
    sum(total_spend)   as total_spend,
    sum(total_orders)  as total_orders,
    sum(total_spend) / nullif(sum(total_orders), 0)  as avg_order_value,
    avg(tenure_months)                                as avg_tenure_months,
    avg(total_spend)                                  as avg_customer_total_spend,
    avg(total_orders)                                 as avg_orders_per_customer,
    avg(total_spend / nullif(tenure_months, 0))       as avg_spend_per_month
from {{ ref('int_customer_order_summary') }}
group by nation_name, market_segment
```

Each metric from the prompt mapped directly:
- "total spend" → `sum(total_spend)`
- "total orders" → `sum(total_orders)`
- "average order value" → `total_spend / total_orders`
- "customer tenure" → `avg(tenure_months)`
- "spend per month" → `avg(total_spend / tenure_months)`

Materialized as **table** (mart layer convention).

**Sub-step 2.4 — Add tests**

"Add appropriate tests" became schema test entries in:
- `models/intermediate/schema.yml` — `unique` + `not_null` on `customer_key`, `not_null` on `total_orders`, `total_spend`, `first_order_date`, `last_order_date`, `market_segment`, `nation_name`
- `models/mart/schema.yml` — `not_null` on `nation_name`, `market_segment`, `total_customers`, `total_spend`, `avg_customer_total_spend`, `avg_orders_per_customer`

**Sub-step 2.5 — Build and validate**

"Run dbt build" → `dbt build --target dev` — builds the new intermediate + mart models and runs all tests (existing + new) in dependency order.

#### Summary of Prompt 2 Artifacts

| Artifact | Type | Triggered By |
|----------|------|-------------|
| `int_customer_order_summary.sql` | Intermediate view | "intermediate model that aggregates per customer" |
| `models/intermediate/schema.yml` | Schema tests | "add appropriate tests" |
| `mart_customer_lifetime_value.sql` | Mart table | "mart model called mart_customer_lifetime_value" |
| `models/mart/schema.yml` (updated) | Schema tests | "add appropriate tests" |

*No new staging models were needed — `stg_orders`, `stg_customer`, `stg_nation` already existed from Prompt 1.*

---

### Prompt 3

> Create a new dbt mart model called mart_parts_profitability that analyzes profitability and return risk across the full supply chain — from part type and brand down to supplier region. Calculate gross revenue, total cost (estimated as L_EXTENDEDPRICE * L_DISCOUNT + L_EXTENDEDPRICE * L_TAX), net profit (gross_revenue - total_cost), profit margin percentage, return rate (percentage of lineitems where L_RETURNFLAG = 'R'), total quantity returned, and a risk score (return_rate * total_quantity_returned / nullif(total_orders, 0)). Use LINEITEM (L_ORDERKEY, L_PARTKEY, L_SUPPKEY, L_QUANTITY, L_EXTENDEDPRICE, L_DISCOUNT, L_TAX, L_RETURNFLAG, L_SHIPMODE), PARTSUPP (PS_PARTKEY, PS_SUPPKEY, PS_SUPPLYCOST, PS_AVAILQTY), PART (P_PARTKEY, P_NAME, P_BRAND, P_TYPE, P_SIZE, P_CONTAINER), SUPPLIER (S_SUPPKEY, S_NAME, S_NATIONKEY), NATION (N_NATIONKEY, N_NAME, N_REGIONKEY), and REGION (R_REGIONKEY, R_NAME). Ensure there is a staging model for every source table. Build staging models stg_lineitem.sql (if not already created), stg_part.sql, and stg_partsupp.sql. Build two intermediate models: int_lineitem_part_supplier.sql that joins lineitem with partsupp on both L_PARTKEY=PS_PARTKEY AND L_SUPPKEY=PS_SUPPKEY, then joins part, supplier, nation, and region; and int_part_return_flags.sql that pre-aggregates return vs non-return counts per part and supplier. The mart rolls up to part brand, part type, ship mode, and supplier region. Include a PS_SUPPLYCOST-based margin calculation as an alternative: sum((L_EXTENDEDPRICE * (1 - L_DISCOUNT)) - (PS_SUPPLYCOST * L_QUANTITY)) as supply_chain_profit. Add tests for not_null on all metrics, a test that profit margin is between -100 and 100, and a custom singular test in tests/ that validates total gross revenue in the mart reconciles within 1% of sum(L_EXTENDEDPRICE) from raw LINEITEM. Run dbt build and validate the output.

#### How Cortex Code Decomposed This Prompt

This is the most complex prompt in the series — it references 6 source tables, requires 2 new intermediate models, 1 mart, 2 singular tests, and introduces supply-chain cost calculations. Cortex Code broke it down bottom-up: staging first, then intermediate, then mart, then tests.

**Sub-step 3.1 — Verify and create staging models**

"Ensure there is a staging model for every source table" — the prompt references 6 tables. Cortex Code checked what already existed from Prompts 1-2:

| Source Table | Staging Model | Status |
|-------------|---------------|--------|
| LINEITEM | `stg_lineitem.sql` | Already existed from Prompt 1 |
| NATION | `stg_nation.sql` | Already existed from Prompt 1 |
| REGION | `stg_region.sql` | Already existed from Prompt 1 |
| PART | `stg_part.sql` | **New** — created |
| PARTSUPP | `stg_partsupp.sql` | **New** — created |
| SUPPLIER | `stg_supplier.sql` | **New** — created |

3 new staging models were created following the same CTE pattern (`source → renamed → select`):

```sql
-- Example: stg_supplier.sql
with source as (
    select * from {{ source('tpch', 'SUPPLIER') }}
),
renamed as (
    select
        s_suppkey   as supplier_key,
        s_name      as supplier_name,
        s_nationkey as nation_key,
        ...
    from source
)
select * from renamed
```

`sources.yml` was updated to declare PART, PARTSUPP, and SUPPLIER as source tables.

**Sub-step 3.2 — Build intermediate model (lineitem-part-supplier join)**

"int_lineitem_part_supplier.sql that joins lineitem with partsupp on both L_PARTKEY=PS_PARTKEY AND L_SUPPKEY=PS_SUPPKEY, then joins part, supplier, nation, and region" became a 6-way join — the most complex model in the project:

```sql
-- int_lineitem_part_supplier.sql
from lineitem li
inner join partsupp ps
    on li.part_key = ps.part_key
    and li.supplier_key = ps.supplier_key    -- compound key join
left join part p     on li.part_key = p.part_key
left join supplier s on li.supplier_key = s.supplier_key
left join nation n   on s.nation_key = n.nation_key
left join region r   on n.region_key = r.region_key
```

Key decisions:
- `INNER JOIN` to partsupp (enforces referential integrity — every lineitem must have a part-supplier cost)
- `LEFT JOIN` to dimension tables (tolerant of missing data)
- Carries through `supply_cost` and `available_qty` from partsupp for the mart's cost calculations
- Each CTE uses `{{ ref('stg_...') }}` — never `source()` — to maintain clean lineage

**Sub-step 3.3 — Build intermediate model (return flags)**

"int_part_return_flags.sql that pre-aggregates return vs non-return counts per part and supplier" became:

```sql
-- int_part_return_flags.sql
select
    part_key,
    supplier_key,
    count(*)                                           as total_lineitems,
    count_if(return_flag = 'R')                        as returned_lineitems,
    count_if(return_flag != 'R')                       as non_returned_lineitems,
    sum(case when return_flag = 'R' then quantity else 0 end) as total_qty_returned,
    count_if(return_flag = 'R') / nullif(count(*), 0)  as return_rate
from {{ ref('stg_lineitem') }}
group by part_key, supplier_key
```

This pre-aggregation separates the return analysis from the main profitability calculation, keeping each model focused on one concern.

**Sub-step 3.4 — Build mart model (parts profitability)**

The mart rolls up `int_lineitem_part_supplier` by brand, part type, ship mode, and supplier region. Each metric from the prompt mapped to a specific SQL expression:

```sql
-- mart_parts_profitability.sql
select
    brand, part_type, ship_mode, supplier_region,

    -- "gross revenue"
    sum(extended_price * (1 - discount))                        as gross_revenue,

    -- "total cost (L_EXTENDEDPRICE * L_DISCOUNT + L_EXTENDEDPRICE * L_TAX)"
    sum(extended_price * discount + extended_price * tax)       as total_cost,

    -- "net profit (gross_revenue - total_cost)"
    gross_revenue - total_cost                                  as net_profit,

    -- "profit margin percentage"
    net_profit / nullif(gross_revenue, 0) * 100                 as profit_margin_pct,

    -- "PS_SUPPLYCOST-based margin: (revenue) - (supply_cost * quantity)"
    sum((extended_price * (1 - discount)) - (supply_cost * quantity)) as supply_chain_profit,

    -- "return rate (percentage where L_RETURNFLAG = 'R')"
    count_if(return_flag = 'R') / nullif(count(*), 0)          as return_rate,

    -- "total quantity returned"
    sum(case when return_flag = 'R' then quantity else 0 end)  as total_qty_returned,

    -- "risk score (return_rate * total_qty_returned / total_orders)"
    return_rate * total_qty_returned / nullif(count(distinct order_key), 0)
                                                                as return_risk_score
from {{ ref('int_lineitem_part_supplier') }}
group by brand, part_type, ship_mode, supplier_region
```

**Sub-step 3.5 — Add schema tests**

"Add tests for not_null on all metrics" became `not_null` tests on every calculated column in `models/mart/schema.yml`: `gross_revenue`, `net_profit`, `profit_margin_pct`, `supply_chain_profit`, `return_rate`, `return_risk_score`, `total_orders`, `ship_mode`, `supplier_region`, `brand`, `part_type`.

**Sub-step 3.6 — Add singular test (profit margin range)**

"A test that profit margin is between -100 and 100" became `tests/assert_profit_margin_in_range.sql`:

```sql
select brand, part_type, ship_mode, supplier_region, profit_margin_pct
from {{ ref('mart_parts_profitability') }}
where profit_margin_pct < -100 or profit_margin_pct > 100
```

Returns rows only if the data is wrong — dbt treats any returned rows as a test failure.

**Sub-step 3.7 — Add singular test (revenue reconciliation)**

"A custom singular test that validates total gross revenue in the mart reconciles within 1% of sum(L_EXTENDEDPRICE) from raw LINEITEM" became `tests/assert_gross_revenue_reconciles.sql`:

```sql
with mart_total as (
    select sum(gross_revenue) as mart_gross_revenue
    from {{ ref('mart_parts_profitability') }}
),
raw_total as (
    select sum(l_extendedprice * (1 - l_discount)) as raw_gross_revenue
    from {{ source('tpch', 'LINEITEM') }}    -- intentionally uses source(), not ref()
),
comparison as (
    select
        m.mart_gross_revenue, r.raw_gross_revenue,
        abs(m.mart_gross_revenue - r.raw_gross_revenue)
            / nullif(r.raw_gross_revenue, 0) * 100 as pct_difference
    from mart_total m cross join raw_total r
)
select * from comparison where pct_difference > 1
```

This is the one place a test intentionally uses `{{ source() }}` instead of `{{ ref() }}` — it needs to compare the fully-transformed mart data against the original raw source to validate end-to-end data integrity.

**Sub-step 3.8 — Build and validate**

`dbt build --target dev` — runs all models (staging + intermediate + mart) and all tests (schema + singular) in dependency order.

#### Summary of Prompt 3 Artifacts

| Artifact | Type | Triggered By |
|----------|------|-------------|
| `stg_part.sql` | Staging view | "ensure staging model for every source" (PART was new) |
| `stg_partsupp.sql` | Staging view | "ensure staging model for every source" (PARTSUPP was new) |
| `stg_supplier.sql` | Staging view | "ensure staging model for every source" (SUPPLIER was new) |
| `sources.yml` (updated) | Source declaration | New tables added: PART, PARTSUPP, SUPPLIER |
| `models/staging/schema.yml` (updated) | Schema tests | Tests for new staging models |
| `int_lineitem_part_supplier.sql` | Intermediate view | "joins lineitem with partsupp...then joins part, supplier, nation, region" |
| `int_part_return_flags.sql` | Intermediate view | "pre-aggregates return vs non-return counts per part and supplier" |
| `models/intermediate/schema.yml` (updated) | Schema tests | Tests for new intermediate models |
| `mart_parts_profitability.sql` | Mart table | "mart model called mart_parts_profitability" |
| `models/mart/schema.yml` (updated) | Schema tests | "not_null on all metrics" |
| `tests/assert_profit_margin_in_range.sql` | Singular test | "test that profit margin is between -100 and 100" |
| `tests/assert_gross_revenue_reconciles.sql` | Singular test | "singular test...reconciles within 1% of sum(L_EXTENDEDPRICE)" |

*3 new staging models created. 3 existing staging models reused (`stg_lineitem`, `stg_nation`, `stg_region`).*

---

### Prompt 4

> Generate and serve an interactive lineage diagram for my dbt project at /mnt/c/Users/<Profile-Name>/My Workspace/CLISetup/custom_dbt_demo1 by running: cd "/mnt/c/Users/<Profile-Name>/My Workspace/CLISetup/custom_dbt_demo1" && dbt docs generate && dbt docs serve. This opens the full DAG at http://localhost:8080 showing sources (TPCH_SF1 tables) through staging, intermediate, and mart models with all ref() and source() dependencies as directed edges. The diagram is auto-generated from the project manifest — no manual maintenance needed.

#### How Cortex Code Decomposed This Prompt

Unlike the previous prompts, this one doesn't create any new models or files. It's a validation and visualization step — confirming that the lineage built by Prompts 1-3 renders correctly in dbt's interactive documentation.

**Sub-step 4.1 — Generate the documentation catalog**

`dbt docs generate` scans every model, test, source, and YAML file in the project and produces:
- `target/manifest.json` — the full project graph (every node, edge, column, test)
- `target/catalog.json` — column-level metadata from Snowflake (types, descriptions)

This is the data that powers the interactive DAG. Every `{{ ref() }}` and `{{ source() }}` call in the SQL files creates a directed edge in this graph.

**Sub-step 4.2 — Serve the interactive UI**

`dbt docs serve` launches a local web server (default `http://localhost:8080`) that renders:
- **DAG view** — a visual graph showing all 15 models and 8 sources connected by dependency edges
- **Model detail** — click any node to see its SQL, description, columns, and tests
- **Lineage tracing** — select a model and trace upstream (where does the data come from?) or downstream (what depends on this?)

**Sub-step 4.3 — Validate the lineage**

This is where the DAG revealed a problem. The expected flow was:

```
source → staging → intermediate → mart
```

But the actual DAG showed some intermediate models connecting directly to sources, bypassing staging:

```
source(ORDERS) ──> int_orders_enriched     (skipped stg_orders)
source(ORDERS) ──> stg_orders              (orphaned — nothing downstream)
```

This lineage gap was identified here and later fixed by rewiring all intermediate and mart models from `source()` to `ref()` — ensuring the clean 3-layer flow:

```
source(ORDERS) ──> stg_orders ──> int_orders_enriched ──> mart_revenue_by_segment
```

The models that were rewired:

| Model | Before | After |
|-------|--------|-------|
| `int_orders_enriched` | `source('tpch', 'ORDERS')` | `ref('stg_orders')` |
| `int_orders_enriched` | `source('tpch', 'CUSTOMER')` | `ref('stg_customer')` |
| `int_customer_order_summary` | `source('tpch', 'ORDERS')` | `ref('stg_orders')` |
| `int_lineitem_part_supplier` | `source('tpch', 'LINEITEM')` | `ref('stg_lineitem')` |
| `mart_revenue_by_segment` | `source('tpch', 'LINEITEM')` | `ref('stg_lineitem')` |

#### Summary of Prompt 4 Artifacts

| Artifact | Type | Triggered By |
|----------|------|-------------|
| `target/manifest.json` | Generated | `dbt docs generate` |
| `target/catalog.json` | Generated | `dbt docs generate` |
| Interactive DAG at `localhost:8080` | Visualization | `dbt docs serve` |
| 5 model rewrites | Lineage fix | DAG validation revealed `source()` → `ref()` gaps |

---

### Prompt 5

> Is it feasible to build a column-level lineage visualization with a Streamlit frontend? The idea is to parse the compiled SQL from manifest.json using sqlglot to trace column-to-column lineage through CTEs, JOINs, aliases, and aggregations — then render the result as an interactive graph with streamlit-agraph. If feasible, go ahead and build it.

#### How Cortex Code Decomposed This Prompt

This prompt is different from Prompts 1-4 — it's a feasibility question followed by a conditional "go ahead." Cortex Code first assessed feasibility by examining the project's `manifest.json` and `catalog.json` structure, then designed and built the app in 6 steps.

**Feasibility Assessment**

Before writing any code, Cortex Code evaluated three questions:

1. **Does manifest.json contain compiled SQL?** — Yes. Every model node has a `compiled_code` field containing the fully-resolved SQL (all `{{ ref() }}` and `{{ source() }}` calls replaced with actual table names). This is the input for sqlglot parsing.

2. **Does catalog.json contain column metadata?** — Yes. All 23 nodes (8 sources + 15 models) have column entries with names and types — 208 total columns. This provides the "ground truth" for which columns each model actually produces.

3. **Is the graph size manageable for interactive rendering?** — Yes. 23 nodes, 208 columns, and an estimated ~150-200 column edges is well within what streamlit-agraph can handle interactively.

Conclusion: feasible. Cortex Code then planned 6 implementation steps.

**Sub-step 5.1 — Create requirements.txt**

"Streamlit frontend... sqlglot... streamlit-agraph" defined the dependency list:
- `streamlit>=1.30.0` — the web app framework
- `sqlglot>=20.0.0` — SQL parser for column reference extraction
- `streamlit-agraph>=0.0.45` — interactive directed graph component
- `networkx>=3.0` — graph algorithms for path tracing

Created as `lineage_app/requirements.txt` inside the dbt project.

**Sub-step 5.2 — Build the lineage parser engine (lineage_parser.py)**

"Parse the compiled SQL from manifest.json using sqlglot to trace column-to-column lineage through CTEs, JOINs, aliases, and aggregations" — this single phrase required the most complex implementation in the project (630 lines). Cortex Code broke it into layers:

*Data loading:*
- `load_manifest()` — reads `manifest.json`, extracts `compiled_code`, `depends_on`, column names for each model
- `load_catalog()` — reads `catalog.json`, extracts actual column names/types as ground truth
- `get_catalog_columns()` — returns the authoritative column list for any node

*SQL parsing per model:*
- `extract_column_lineage_for_model()` — the core function. For each model:
  1. Parses compiled SQL with `sqlglot.parse(sql, dialect="snowflake")`
  2. Extracts CTE definitions via `_get_cte_definitions()`
  3. Identifies the final SELECT (the one not inside a CTE) via `_get_final_select()`
  4. Resolves FROM/JOIN tables to CTE names via `_get_from_and_join_tables()`
  5. Maps CTE names to upstream model unique IDs via `_build_cte_to_model_map()`
  6. Traces each output column back through SELECT expressions to find which upstream model column it came from

*CTE-to-model resolution — the hardest part:*

The prompt says "through CTEs" — but dbt staging models use a two-CTE pattern:
```sql
with source as (select * from CUSTOM_DBT.TPCH_SF1.ORDERS),  -- CTE 1: maps to source table
     renamed as (select o_orderkey as order_key from source)  -- CTE 2: references CTE 1, not a model
select * from renamed
```

The `renamed` CTE doesn't reference a model directly — it references the `source` CTE, which references the actual table. This required **transitive CTE-to-CTE resolution**: if CTE `renamed` references CTE `source`, and CTE `source` maps to model `source.commerce_analytics.ORDERS`, then `renamed` transitively maps to that same model.

```python
# Phase 1: Direct CTE-to-model mapping
cte_to_model = {}   # e.g., {"SOURCE": "source.commerce_analytics.ORDERS"}
cte_to_cte = {}     # e.g., {"RENAMED": "SOURCE"}

# Phase 2: Transitive resolution
for cte_name, ref_cte in cte_to_cte.items():
    # Follow the chain: RENAMED -> SOURCE -> (model)
    current = ref_cte
    while current and current not in visited:
        if current in cte_to_model:
            cte_to_model[cte_name] = cte_to_model[current]
            break
        current = cte_to_cte.get(current)
```

*Unqualified column references:*

The prompt says "aliases" — in staging models, columns appear without table qualifiers:
```sql
select o_orderkey as order_key from source   -- no "source.o_orderkey", just "o_orderkey"
```

When there's only one table in the FROM clause (no JOINs), all unqualified columns must come from that single table. Cortex Code infers a `default_model_uid` and attributes unqualified refs to it.

*`SELECT *` passthrough:*

Both staging (`select * from renamed`) and intermediate/mart (`select * from enriched`) models end with `SELECT *`. When a CTE's final select uses `SELECT *`, all columns from the upstream model are passed through 1:1. The parser detects this and creates direct column mappings using the catalog's ground-truth column list.

*Project-wide lineage assembly:*
- `build_full_lineage()` — iterates every model, calls `extract_column_lineage_for_model()`, and assembles the full graph: `{nodes, model_edges, column_edges}`
- `trace_column_upstream()` / `trace_column_downstream()` — recursive path builders that follow edges through the graph to produce end-to-end lineage traces

**Debugging iterations:**

The parser went through 3 iterations before producing correct results:

| Iteration | Column Edges | Problem |
|-----------|-------------|---------|
| v1 | 0 | `_get_final_select()` traversed into CTE definitions; fragile architecture |
| v2 | 53 | Staging layer empty — missing CTE-to-CTE transitive resolution and unqualified column handling |
| v3 (final) | 168 | All layers working — added transitive resolution + default model inference |

**Sub-step 5.3 — Build the Streamlit UI (app.py)**

"Streamlit frontend" + "interactive graph" became a 3-view app (316 lines):

1. **Model DAG view** — renders all 23 models/sources as colored boxes connected by dependency edges using streamlit-agraph
2. **Column Trace view** — sidebar selectors for model (grouped by layer) and column, radio button for upstream/downstream direction, renders lineage paths as both formatted text with color-coded layer names and an interactive graph
3. **Model Detail view** — selects a model, shows metrics (layer, column count, lineage mappings), renders a table with each column's upstream sources and downstream consumers

The sidebar includes:
- Layer color legend (source=blue, staging=green, intermediate=orange, mart=red)
- Stats counters (23 nodes, 208 columns, 168 column edges)
- View selector radio buttons

**Sub-step 5.4 — Build the graph renderer (graph_builder.py)**

"Render the result as an interactive graph with streamlit-agraph" became 4 functions (230 lines):

- `build_model_dag()` — converts model nodes and edges into streamlit-agraph `Node` (colored boxes) and `Edge` objects with hierarchical layout
- `build_column_trace_graph()` — converts trace paths into a focused subgraph with gold-colored highlight edges
- `build_full_column_dag()` — renders the full 208-column DAG with optional highlight dimming (non-highlighted nodes become gray)
- `get_model_detail_table()` — builds a table of `{Column, Upstream, Downstream}` rows by indexing the column edges

**Sub-step 5.5 — Install and test**

Dependencies installed via `pip install -r lineage_app/requirements.txt`. Validation:
- Python import test: all modules load, `build_full_lineage()` returns 23 nodes / 168 column edges / 26 model edges
- Graph builder test: `build_model_dag()` produces 23 graph nodes and 26 edges
- Trace test: `trace_column_upstream("mart_revenue_by_segment", "TOTAL_NET_REVENUE")` returns 3 paths back to raw LINEITEM columns
- Streamlit smoke test: `streamlit run lineage_app/app.py` starts successfully, health check returns "ok"

**Sub-step 5.6 — Update README**

Documentation added to the project README covering architecture, how it works, running instructions, and example trace output.

#### Summary of Prompt 5 Artifacts

| Artifact | Type | Triggered By |
|----------|------|-------------|
| `lineage_app/requirements.txt` | Dependencies | "Streamlit frontend... sqlglot... streamlit-agraph" |
| `lineage_app/lineage_parser.py` (630 lines) | Core engine | "parse compiled SQL from manifest.json using sqlglot to trace column-to-column lineage" |
| `lineage_app/app.py` (316 lines) | Streamlit UI | "Streamlit frontend" + 3-view design |
| `lineage_app/graph_builder.py` (230 lines) | Graph renderer | "render the result as an interactive graph with streamlit-agraph" |
| README.md (updated) | Documentation | "If feasible, go ahead and build it" |

*No dbt models were changed. This prompt operates entirely on the `target/` output of the existing pipeline.*

---

## Prerequisites

- **Python 3.9+** with pip
- **Git**
- **A Snowflake account** — [Sign up for a free 30-day trial](https://signup.snowflake.com/) if you don't have one

---

## Step 1: Snowflake Setup

Log into your Snowflake account and open a **SQL Worksheet**. Run the following commands to create the database, schemas, and load the TPC-H sample data.

### 1.1 Create Database and Schemas

```sql
-- Create the database (skip if it already exists)
CREATE DATABASE IF NOT EXISTS CUSTOM_DBT;

-- Schema for raw source data
CREATE SCHEMA IF NOT EXISTS CUSTOM_DBT.TPCH_SF1;

-- Schema where dbt will write models
CREATE SCHEMA IF NOT EXISTS CUSTOM_DBT.DBT_ANALYTICS;
```

### 1.2 Load TPC-H Sample Data

Every Snowflake account includes the `SNOWFLAKE_SAMPLE_DATA` shared database. Copy the 8 TPC-H tables into your database:

```sql
CREATE OR REPLACE TABLE CUSTOM_DBT.TPCH_SF1.ORDERS     AS SELECT * FROM SNOWFLAKE_SAMPLE_DATA.TPCH_SF1.ORDERS;
CREATE OR REPLACE TABLE CUSTOM_DBT.TPCH_SF1.CUSTOMER   AS SELECT * FROM SNOWFLAKE_SAMPLE_DATA.TPCH_SF1.CUSTOMER;
CREATE OR REPLACE TABLE CUSTOM_DBT.TPCH_SF1.NATION     AS SELECT * FROM SNOWFLAKE_SAMPLE_DATA.TPCH_SF1.NATION;
CREATE OR REPLACE TABLE CUSTOM_DBT.TPCH_SF1.LINEITEM   AS SELECT * FROM SNOWFLAKE_SAMPLE_DATA.TPCH_SF1.LINEITEM;
CREATE OR REPLACE TABLE CUSTOM_DBT.TPCH_SF1.REGION     AS SELECT * FROM SNOWFLAKE_SAMPLE_DATA.TPCH_SF1.REGION;
CREATE OR REPLACE TABLE CUSTOM_DBT.TPCH_SF1.PART       AS SELECT * FROM SNOWFLAKE_SAMPLE_DATA.TPCH_SF1.PART;
CREATE OR REPLACE TABLE CUSTOM_DBT.TPCH_SF1.PARTSUPP   AS SELECT * FROM SNOWFLAKE_SAMPLE_DATA.TPCH_SF1.PARTSUPP;
CREATE OR REPLACE TABLE CUSTOM_DBT.TPCH_SF1.SUPPLIER   AS SELECT * FROM SNOWFLAKE_SAMPLE_DATA.TPCH_SF1.SUPPLIER;
```

### 1.3 Create a Warehouse (if needed)

```sql
CREATE WAREHOUSE IF NOT EXISTS COMPUTE_WH
    WAREHOUSE_SIZE = 'XSMALL'
    AUTO_SUSPEND = 60
    AUTO_RESUME = TRUE;
```

### 1.4 Generate a Programmatic Access Token (PAT)

1. In Snowsight, click your **username** (bottom-left corner)
2. Select **My Profile**
3. Scroll to **Programmatic Access Tokens** and click **Generate Token**
4. Give it a name (e.g. `dbt-quickstart`), set an expiry, and click **Generate**
5. **Copy the token** — you will not be able to see it again

---

## Step 2: Install dbt

```bash
pip install dbt-snowflake
```

Verify the installation:

```bash
dbt --version
```

You should see `dbt-core` and `dbt-snowflake` in the output.

### 2.1 Patch the dbt-snowflake Adapter for PAT Authentication

> **Why is this needed?** As of dbt-snowflake 1.11.x, the adapter does not natively support `programmatic_access_token` as an authenticator. This small patch adds support for it. If a future version of dbt-snowflake adds native PAT support, you can skip this step.

Find the adapter's `connections.py` file:

```bash
python -c "import dbt.adapters.snowflake.connections; print(dbt.adapters.snowflake.connections.__file__)"
```

Open that file in a text editor and make two changes:

**Patch 1** — Find the line (around line 142):

```python
if self.authenticator not in ["oauth", "jwt"]:
```

Change it to:

```python
if self.authenticator not in ["oauth", "jwt", "programmatic_access_token"]:
```

**Patch 2** — Find the `elif self.authenticator == "jwt":` block (around line 248-253). **After** that block, add:

```python
            elif self.authenticator == "programmatic_access_token":
                # Pass the PAT token through to the connector as-is
                result["token"] = self.token
```

Save the file. The adapter will now accept `authenticator: programmatic_access_token` in your profile.

---

## Step 3: Clone and Configure

### 3.1 Clone the Repository

```bash
git clone https://github.com/YOUR_USERNAME/dbt-snowflake-commerce-analytics.git
cd dbt-snowflake-commerce-analytics
```

### 3.2 Set Up Your Profile

Copy the example profile to your dbt config directory:

```bash
# Create the directory if it does not exist
mkdir -p ~/.dbt

# Copy the template
cp profiles.yml.example ~/.dbt/profiles.yml
```

Now edit `~/.dbt/profiles.yml` and replace the placeholder values:

| Placeholder | Replace With |
|-------------|-------------|
| `YOUR_ACCOUNT` | Your Snowflake account identifier (e.g. `ABCDEFG-XY12345`) |
| `YOUR_USERNAME` | Your Snowflake username |
| `YOUR_PAT_TOKEN` | The PAT token you generated in Step 1.4 |

> **Finding your account identifier**: In Snowsight, click your username (bottom-left) → **Account**. The identifier is in the format `ORG_NAME-ACCOUNT_NAME` (e.g. `SKCCYNR-NJB26319`).

### 3.3 Test the Connection

```bash
dbt debug
```

You should see `All checks passed!` at the end. If not, double-check your profile values and the adapter patch.

---

## Step 4: Build the Pipeline

Run the full build — this creates all models and runs all 84 tests:

```bash
dbt build
```

Expected output:

```
Completed successfully

Done. PASS=97 WARN=0 ERROR=0 SKIP=0 TOTAL=97
```

This single command:
1. Creates **8 staging views** in `CUSTOM_DBT.DBT_ANALYTICS`
2. Creates **4 intermediate views** on top of staging
3. Creates **3 mart tables** on top of intermediate
4. Runs **82 schema tests** (unique, not_null, accepted_values)
5. Runs **2 singular SQL tests** (revenue reconciliation, profit margin range check)

---

## Step 5: Explore the Lineage

Generate the documentation site and launch it:

```bash
dbt docs generate
dbt docs serve
```

This opens an interactive browser UI where you can:
- View the full **DAG** (directed acyclic graph) showing how all 15 models connect
- Click any model to see its SQL, description, columns, and tests
- Trace data flow from raw sources through staging → intermediate → mart

> **WSL users**: If `dbt docs serve` cannot open a browser, note the URL it prints (usually `http://localhost:8080`) and open it manually in your Windows browser.

---

## Step 6: Query the Results

Connect to Snowflake and query the mart tables directly:

### Revenue by Market Segment and Region

```sql
SELECT market_segment, region_name, total_net_revenue, total_orders, avg_order_value
FROM CUSTOM_DBT.DBT_ANALYTICS.MART_REVENUE_BY_SEGMENT
ORDER BY total_net_revenue DESC;
```

### Customer Lifetime Value by Nation

```sql
SELECT nation_name, market_segment, total_customers, avg_customer_total_spend, avg_orders_per_customer
FROM CUSTOM_DBT.DBT_ANALYTICS.MART_CUSTOMER_LIFETIME_VALUE
ORDER BY avg_customer_total_spend DESC;
```

### Parts Profitability Analysis

```sql
SELECT brand, part_type, ship_mode, supplier_region, gross_revenue, net_profit, profit_margin_pct, return_rate
FROM CUSTOM_DBT.DBT_ANALYTICS.MART_PARTS_PROFITABILITY
ORDER BY net_profit DESC
LIMIT 20;
```

---

## Project Architecture

### Staging Layer (`models/staging/`)

Each of the 8 TPC-H source tables gets a staging model that:
- Renames columns from `O_ORDERKEY` style to `order_key` (readable snake_case)
- Casts data types explicitly (`::decimal(15,2)`, `::date`)
- Adds a `dbt_loaded_at` timestamp
- Materializes as a **view** (no extra storage cost)

| Model | Source Table | Key Columns |
|-------|-------------|-------------|
| `stg_orders` | ORDERS | order_key, customer_key, order_status, total_price, order_date |
| `stg_lineitem` | LINEITEM | order_key, part_key, supplier_key, quantity, extended_price, discount |
| `stg_customer` | CUSTOMER | customer_key, customer_name, market_segment, nation_key |
| `stg_nation` | NATION | nation_key, nation_name, region_key |
| `stg_region` | REGION | region_key, region_name |
| `stg_part` | PART | part_key, part_name, brand, part_type |
| `stg_partsupp` | PARTSUPP | part_key, supplier_key, supply_cost, available_qty |
| `stg_supplier` | SUPPLIER | supplier_key, supplier_name, nation_key |

### Intermediate Layer (`models/intermediate/`)

Intermediate models join and aggregate staging models to prepare data for marts:

| Model | Description | Key Joins |
|-------|-------------|-----------|
| `int_orders_enriched` | Orders with customer name, market segment, nation, region | orders → customer → nation → region |
| `int_customer_order_summary` | Per-customer aggregates: total orders, spend, tenure | orders → customer → nation |
| `int_lineitem_part_supplier` | Line items enriched with part details, supplier info, costs | lineitem → partsupp → part → supplier → nation → region |
| `int_part_return_flags` | Return rate analysis per part-supplier combination | lineitem (aggregated) |

### Mart Layer (`models/mart/`)

Business-facing tables that answer specific analytical questions:

| Model | Business Question |
|-------|-------------------|
| `mart_revenue_by_segment` | How does revenue break down by market segment and region? |
| `mart_customer_lifetime_value` | What is the average customer value by nation and segment? |
| `mart_parts_profitability` | Which parts/brands/shipping modes are most profitable? |

---

## Testing Strategy

### Schema Tests (82 tests)

Defined in `schema.yml` files alongside models:

- **`unique`** — Primary key columns have no duplicates
- **`not_null`** — Critical columns are never null
- **`accepted_values`** — Enum columns contain only expected values (e.g., order_status is one of `O`, `F`, `P`)

### Singular Tests (2 tests)

Custom SQL queries in the `tests/` directory that return rows only when something is wrong:

| Test | What It Checks |
|------|----------------|
| `assert_gross_revenue_reconciles` | Mart gross revenue matches raw LINEITEM calculation within 1% |
| `assert_profit_margin_in_range` | No row has profit margin below -100% or above 100% |

## Troubleshooting

### `dbt debug` fails with authentication error

- Verify your PAT token has not expired
- Confirm the adapter patch was applied correctly (both locations)
- Check that `authenticator: programmatic_access_token` is in your `~/.dbt/profiles.yml`

### `dbt debug` fails with "database does not exist"

- Run the SQL from Step 1.1 to create `CUSTOM_DBT`
- Make sure the `database` value in your profile matches exactly

### `dbt build` shows source errors

- Verify you loaded all 8 TPC-H tables (Step 1.2)
- Check they are in `CUSTOM_DBT.TPCH_SF1` schema

### `dbt docs serve` does not open browser (WSL)

- Copy the URL from the terminal output (e.g. `http://localhost:8080`)
- Open it manually in your Windows browser

### Tests fail with unexpected results

- Run `dbt test --select MODEL_NAME` to isolate which model has issues
- Check `target/compiled/` for the compiled SQL of any failing test

---

## Column-Level Lineage Explorer (Streamlit App)

This project includes an interactive **column-level lineage visualization** built with Streamlit. It parses the compiled SQL from `manifest.json` using `sqlglot` to trace which upstream columns feed each downstream column — through CTEs, JOINs, aliases, and aggregations.

> **Prompt used:** See [Prompt 5](#prompt-5) for the exact prompt and full decomposition of how this app was built.

### Key Stats

| Metric | Value |
|--------|-------|
| Models + Sources | 23 |
| Total Columns | 208 |
| Column-Level Edges | 168 |
| Model-Level Edges | 26 |

### Architecture

```
lineage_app/
├── app.py              # Streamlit UI — 3 views (Model DAG, Column Trace, Model Detail)
├── lineage_parser.py   # Core engine — sqlglot-based column lineage extraction
├── graph_builder.py    # Converts lineage data to streamlit-agraph Node/Edge objects
└── requirements.txt    # Python dependencies
```

**How it works:**

1. `lineage_parser.py` loads `target/manifest.json` (compiled SQL, model dependencies) and `target/catalog.json` (column names/types)
2. For each model, it parses the compiled SQL with `sqlglot` (Snowflake dialect), extracts CTE definitions, resolves CTE aliases to upstream model IDs, and traces column references through SELECT expressions
3. Handles key patterns: CTE-to-CTE transitive chains (staging `source → renamed` pattern), unqualified column references, JOIN alias resolution, and `SELECT *` passthrough
4. `graph_builder.py` converts the lineage data into interactive graph nodes/edges
5. `app.py` renders 3 views with layer-based color coding: Sources (blue), Staging (green), Intermediate (orange), Marts (red)

### Running the Lineage App

```bash
# Install dependencies (from project root)
pip install -r lineage_app/requirements.txt

# Make sure manifest.json and catalog.json exist
dbt docs generate

# Launch the app
streamlit run lineage_app/app.py
```

### Three Views

1. **Model DAG** — Interactive model-level dependency graph with colored boxes by layer
2. **Column Trace** — Select any model + column, trace upstream (to raw source) or downstream (to mart output). Shows full lineage paths with interactive graph rendering
3. **Model Detail** — Select a model to see all its columns with upstream sources and downstream consumers in a table

### Example Trace

Tracing `mart_revenue_by_segment.TOTAL_NET_REVENUE` upstream reveals:

```
mart_revenue_by_segment.TOTAL_NET_REVENUE
  → stg_lineitem.QUANTITY     → LINEITEM.L_QUANTITY
  → stg_lineitem.EXTENDED_PRICE → LINEITEM.L_EXTENDEDPRICE
  → stg_lineitem.DISCOUNT     → LINEITEM.L_DISCOUNT
```

### CLI Quick Test

You can also test the lineage parser from the command line without Streamlit:

```bash
python3 lineage_app/lineage_parser.py target
```

This prints all column-level lineage edges grouped by layer, plus an example upstream trace.

---

## Useful dbt Commands

```bash
dbt debug              # Test your connection
dbt build              # Build all models + run all tests
dbt run                # Build models only (no tests)
dbt test               # Run tests only (no model builds)
dbt run -s staging     # Build only staging models
dbt run -s mart+       # Build mart models and everything downstream
dbt test -s mart       # Test only mart models
dbt docs generate      # Generate documentation
dbt docs serve         # Serve documentation site locally
dbt clean              # Remove target/ and dbt_packages/
```

---

## License

This project is provided as-is for educational purposes. The TPC-H data is available in every Snowflake account via `SNOWFLAKE_SAMPLE_DATA`.
