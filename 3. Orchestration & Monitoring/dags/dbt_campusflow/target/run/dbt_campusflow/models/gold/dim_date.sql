
      
  
    

  create  table "warehouse_exp_db"."gold"."dim_date__dbt_tmp"
  
  
    as
  
  (
    

with source as (
    select distinct transaction_date from "warehouse_exp_db"."staging"."stg_transactions"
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

  );
  
  