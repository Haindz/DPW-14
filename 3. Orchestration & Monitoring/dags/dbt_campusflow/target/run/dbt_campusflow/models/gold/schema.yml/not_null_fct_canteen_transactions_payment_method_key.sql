
    
    select
      count(*) as failures,
      count(*) != 0 as should_warn,
      count(*) != 0 as should_error
    from (
      
    
  
    
    



select payment_method_key
from "warehouse_exp_db"."gold"."fct_canteen_transactions"
where payment_method_key is null



  
  
      
    ) dbt_internal_test