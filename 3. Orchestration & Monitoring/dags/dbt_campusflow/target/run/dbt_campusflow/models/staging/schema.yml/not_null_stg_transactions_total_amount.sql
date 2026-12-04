
    
    select
      count(*) as failures,
      count(*) != 0 as should_warn,
      count(*) != 0 as should_error
    from (
      
    
  
    
    



select total_amount
from "warehouse_exp_db"."staging"."stg_transactions"
where total_amount is null



  
  
      
    ) dbt_internal_test