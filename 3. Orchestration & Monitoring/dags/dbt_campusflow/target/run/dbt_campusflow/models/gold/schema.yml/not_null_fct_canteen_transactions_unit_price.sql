
    
    select
      count(*) as failures,
      count(*) != 0 as should_warn,
      count(*) != 0 as should_error
    from (
      
    
  
    
    



select unit_price
from "warehouse_exp_db"."gold"."fct_canteen_transactions"
where unit_price is null



  
  
      
    ) dbt_internal_test