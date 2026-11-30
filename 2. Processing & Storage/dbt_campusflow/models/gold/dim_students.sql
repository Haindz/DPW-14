{{ config(
    materialized='incremental',
    schema='gold',
    unique_key='student_id',
    incremental_strategy='merge',
    merge_exclude_columns=['student_key', 'created_at']
) }}

with source as (
    select * from {{ ref('stg_transactions') }}
),

distinct_students as (
    select distinct on (student_id)
        student_id,
        student_name,
        campus_major,
        min(transaction_timestamp) over (partition by student_id) as first_seen,
        max(transaction_timestamp) over (partition by student_id) as last_seen
    from source
    order by student_id, transaction_timestamp desc
)

{% if is_incremental() %}
, existing_students as (
    select student_key, student_id, created_at
    from {{ this }}
),
max_key as (
    select coalesce(max(student_key), 0) as max_val from {{ this }}
),
new_students as (
    select
        s.student_id,
        s.student_name,
        s.campus_major,
        s.first_seen,
        s.last_seen,
        row_number() over (order by s.student_id) as new_seq
    from distinct_students s
    where s.student_id not in (select student_id from existing_students)
)
select
    e.student_key,
    s.student_id,
    s.student_name,
    s.campus_major,
    e.created_at,
    s.last_seen as updated_at
from distinct_students s
inner join existing_students e on s.student_id = e.student_id

union all

select
    (m.max_val + n.new_seq)::int as student_key,
    n.student_id,
    n.student_name,
    n.campus_major,
    n.first_seen as created_at,
    n.last_seen as updated_at
from new_students n
cross join max_key m

{% else %}
select
    row_number() over (order by student_id)::int as student_key,
    student_id,
    student_name,
    campus_major,
    first_seen as created_at,
    last_seen as updated_at
from distinct_students
{% endif %}
