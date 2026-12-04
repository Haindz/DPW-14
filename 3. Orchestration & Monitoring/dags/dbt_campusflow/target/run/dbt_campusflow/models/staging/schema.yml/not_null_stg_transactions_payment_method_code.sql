
    
    select
      count(*) as failures,
      count(*) != 0 as should_warn,
      count(*) != 0 as should_error
    from (
      
    
  
    
    



select payment_method_code
from "warehouse_exp_db"."staging"."stg_transactions"
where payment_method_code is null



  
  
      
    ) dbt_internal_test