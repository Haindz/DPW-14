
      
  
    

  create  table "warehouse_exp_db"."gold"."dim_payment_methods__dbt_tmp"
  
  
    as
  
  (
    

with source as (
    select distinct
        payment_method_code,
        payment_method_name
    from "warehouse_exp_db"."staging"."stg_transactions"
)


select
    row_number() over (order by payment_method_code)::int as payment_method_key,
    payment_method_code,
    payment_method_name
from source

  );
  
  