{{ config(materialized='view') }}

with source as (
    select * from {{ source('tpch', 'SUPPLIER') }}
),

renamed as (
    select
        s_suppkey        as supplier_key,
        s_name           as supplier_name,
        s_address        as address,
        s_nationkey      as nation_key,
        s_phone          as phone,
        s_acctbal::decimal(15,2) as account_balance,
        s_comment        as comment,
        current_timestamp() as dbt_loaded_at
    from source
)

select * from renamed
