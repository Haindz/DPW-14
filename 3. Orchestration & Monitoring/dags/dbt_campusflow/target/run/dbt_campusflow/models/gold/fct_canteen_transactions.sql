
      
  
    

  create  table "warehouse_exp_db"."gold"."fct_canteen_transactions__dbt_tmp"
  
  
    as
  
  (
    

with stg as (
    select * from "warehouse_exp_db"."staging"."stg_transactions"
),
d_students as (
    select * from "warehouse_exp_db"."gold"."dim_students"
),
d_stalls as (
    select * from "warehouse_exp_db"."gold"."dim_canteen_stalls"
),
d_pm as (
    select * from "warehouse_exp_db"."gold"."dim_payment_methods"
),
d_date as (
    select * from "warehouse_exp_db"."gold"."dim_date"
)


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

  );
  
  