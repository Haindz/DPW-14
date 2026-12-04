
    
    select
      count(*) as failures,
      count(*) != 0 as should_warn,
      count(*) != 0 as should_error
    from (
      
    
  
    
    



select transaction_id
from "warehouse_exp_db"."staging"."stg_canteen_transactions"
where transaction_id is null



  
  
      
    ) dbt_internal_test