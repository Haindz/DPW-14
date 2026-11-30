{{ config(
    materialized='incremental',
    schema='gold',
    unique_key='payment_method_code',
    incremental_strategy='merge',
    merge_exclude_columns=['payment_method_key']
) }}

with source as (
    select distinct
        payment_method_code,
        payment_method_name
    from {{ ref('stg_transactions') }}
)

{% if is_incremental() %}
, existing_pm as (
    select payment_method_key, payment_method_code
    from {{ this }}
),
max_key as (
    select coalesce(max(payment_method_key), 0) as max_val from {{ this }}
),
new_pm as (
    select
        s.payment_method_code,
        s.payment_method_name,
        row_number() over (order by s.payment_method_code) as new_seq
    from source s
    where s.payment_method_code not in (select payment_method_code from existing_pm)
)
select
    e.payment_method_key,
    s.payment_method_code,
    s.payment_method_name
from source s
inner join existing_pm e on s.payment_method_code = e.payment_method_code

union all

select
    (m.max_val + n.new_seq)::int as payment_method_key,
    n.payment_method_code,
    n.payment_method_name
from new_pm n
cross join max_key m

{% else %}
select
    row_number() over (order by payment_method_code)::int as payment_method_key,
    payment_method_code,
    payment_method_name
from source
{% endif %}
