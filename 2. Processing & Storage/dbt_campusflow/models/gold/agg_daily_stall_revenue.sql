{{ config(
    materialized='incremental',
    schema='gold',
    unique_key=['date_key', 'stall_key'],
    incremental_strategy='merge'
) }}

with fct as (
    select * from {{ ref('fct_canteen_transactions') }}
)

select
    date_key,
    stall_key,
    count(distinct transaction_id)::int as total_orders,
    sum(quantity)::int as total_items_sold,
    sum(total_amount)::numeric(15, 2) as gross_revenue,
    coalesce(sum(case when payment_status = 'SUCCESS' then total_amount else 0 end), 0)::numeric(15, 2) as successful_revenue
from fct
group by date_key, stall_key
