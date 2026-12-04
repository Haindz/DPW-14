
    
    select
      count(*) as failures,
      count(*) != 0 as should_warn,
      count(*) != 0 as should_error
    from (
      
    
  
    
    



select stall_key
from "warehouse_exp_db"."gold"."fct_canteen_transactions"
where stall_key is null



  
  
      
    ) dbt_internal_test