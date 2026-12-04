
      
  
    

  create  table "warehouse_exp_db"."gold"."dim_canteen_stalls__dbt_tmp"
  
  
    as
  
  (
    

with source as (
    select * from "warehouse_exp_db"."staging"."stg_transactions"
),

distinct_stalls as (
    select distinct on (canteen_stall_id)
        canteen_stall_id,
        canteen_stall_name,
        min(transaction_timestamp) over (partition by canteen_stall_id) as created_at
    from source
    order by canteen_stall_id, transaction_timestamp desc
)


select
    row_number() over (order by canteen_stall_id)::int as stall_key,
    canteen_stall_id,
    canteen_stall_name,
    created_at
from distinct_stalls

  );
  
  