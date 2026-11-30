{{ config(
    materialized='incremental',
    schema='gold',
    unique_key='transaction_id',
    incremental_strategy='merge',
    merge_exclude_columns=['transaction_key']
) }}

with stg as (
    select * from {{ ref('stg_transactions') }}
),
d_students as (
    select * from {{ ref('dim_students') }}
),
d_stalls as (
    select * from {{ ref('dim_canteen_stalls') }}
),
d_pm as (
    select * from {{ ref('dim_payment_methods') }}
),
d_date as (
    select * from {{ ref('dim_date') }}
)

{% if is_incremental() %}
, existing_fct as (
    select transaction_key, transaction_id
    from {{ this }}
),
max_key as (
    select coalesce(max(transaction_key), 0) as max_val from {{ this }}
),
new_txns as (
    select
        s.transaction_id,
        row_number() over (order by s.transaction_timestamp, s.transaction_id) as new_seq
    from stg s
    where s.transaction_id not in (select transaction_id from existing_fct)
)
select
    coalesce(e.transaction_key, (m.max_val + n.new_seq)::bigint) as transaction_key,
    stg.transaction_id,
    d_date.date_key,
    d_students.student_key,
    d_stalls.stall_key,
    d_pm.payment_method_key,
    stg.item_name,
    stg.item_category,
    stg.quantity,
    stg.unit_price,
    stg.total_amount,
    stg.payment_status,
    stg.source_channel,
    stg.transaction_timestamp
from stg
inner join d_date on d_date.date_key = stg.date_key
inner join d_students on d_students.student_id = stg.student_id
inner join d_stalls on d_stalls.canteen_stall_id = stg.canteen_stall_id
inner join d_pm on d_pm.payment_method_code = stg.payment_method_code
left join existing_fct e on stg.transaction_id = e.transaction_id
left join new_txns n on stg.transaction_id = n.transaction_id
cross join max_key m
{% else %}
select
    row_number() over (order by stg.transaction_timestamp, stg.transaction_id)::bigint as transaction_key,
    stg.transaction_id,
    d_date.date_key,
    d_students.student_key,
    d_stalls.stall_key,
    d_pm.payment_method_key,
    stg.item_name,
    stg.item_category,
    stg.quantity,
    stg.unit_price,
    stg.total_amount,
    stg.payment_status,
    stg.source_channel,
    stg.transaction_timestamp
from stg
inner join d_date on d_date.date_key = stg.date_key
inner join d_students on d_students.student_id = stg.student_id
inner join d_stalls on d_stalls.canteen_stall_id = stg.canteen_stall_id
inner join d_pm on d_pm.payment_method_code = stg.payment_method_code
{% endif %}
