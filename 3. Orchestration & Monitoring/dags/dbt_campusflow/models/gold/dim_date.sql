{{ config(
    materialized='incremental',
    schema='gold',
    unique_key='date_key',
    incremental_strategy='merge'
) }}

with source as (
    select distinct transaction_date from {{ ref('stg_transactions') }}
)

select
    to_char(transaction_date, 'YYYYMMDD')::int as date_key,
    transaction_date as full_date,
    extract(isodow from transaction_date)::int as day_of_week,
    trim(to_char(transaction_date, 'Day')) as day_name,
    extract(month from transaction_date)::int as month,
    trim(to_char(transaction_date, 'Month')) as month_name,
    extract(year from transaction_date)::int as year,
    case when extract(isodow from transaction_date) in (6, 7) then true else false end as is_weekend
from source
{% if is_incremental() %}
where to_char(transaction_date, 'YYYYMMDD')::int not in (select date_key from {{ this }})
{% endif %}
