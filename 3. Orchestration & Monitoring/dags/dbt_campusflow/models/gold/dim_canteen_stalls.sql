{{ config(
    materialized='incremental',
    schema='gold',
    unique_key='canteen_stall_id',
    incremental_strategy='merge',
    merge_exclude_columns=['stall_key', 'created_at']
) }}

with source as (
    select * from {{ ref('stg_transactions') }}
),

distinct_stalls as (
    select distinct on (canteen_stall_id)
        canteen_stall_id,
        canteen_stall_name,
        min(transaction_timestamp) over (partition by canteen_stall_id) as created_at
    from source
    order by canteen_stall_id, transaction_timestamp desc
)

{% if is_incremental() %}
, existing_stalls as (
    select stall_key, canteen_stall_id, created_at
    from {{ this }}
),
max_key as (
    select coalesce(max(stall_key), 0) as max_val from {{ this }}
),
new_stalls as (
    select
        s.canteen_stall_id,
        s.canteen_stall_name,
        s.created_at,
        row_number() over (order by s.canteen_stall_id) as new_seq
    from distinct_stalls s
    where s.canteen_stall_id not in (select canteen_stall_id from existing_stalls)
)
select
    e.stall_key,
    s.canteen_stall_id,
    s.canteen_stall_name,
    e.created_at
from distinct_stalls s
inner join existing_stalls e on s.canteen_stall_id = e.canteen_stall_id

union all

select
    (m.max_val + n.new_seq)::int as stall_key,
    n.canteen_stall_id,
    n.canteen_stall_name,
    n.created_at
from new_stalls n
cross join max_key m

{% else %}
select
    row_number() over (order by canteen_stall_id)::int as stall_key,
    canteen_stall_id,
    canteen_stall_name,
    created_at
from distinct_stalls
{% endif %}
