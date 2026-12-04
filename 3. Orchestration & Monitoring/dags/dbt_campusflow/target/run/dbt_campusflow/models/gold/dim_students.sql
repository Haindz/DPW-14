
      
  
    

  create  table "warehouse_exp_db"."gold"."dim_students__dbt_tmp"
  
  
    as
  
  (
    

with source as (
    select * from "warehouse_exp_db"."staging"."stg_transactions"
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


select
    row_number() over (order by student_id)::int as student_key,
    student_id,
    student_name,
    campus_major,
    first_seen as created_at,
    last_seen as updated_at
from distinct_students

  );
  
  