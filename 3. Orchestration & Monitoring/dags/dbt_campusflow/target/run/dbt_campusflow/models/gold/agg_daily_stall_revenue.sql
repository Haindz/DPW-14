
      
  
    

  create  table "warehouse_exp_db"."gold"."agg_daily_stall_revenue__dbt_tmp"
  
  
    as
  
  (
    

with fct as (
    select * from "warehouse_exp_db"."gold"."fct_canteen_transactions"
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
  );
  
  