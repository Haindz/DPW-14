
    
    select
      count(*) as failures,
      count(*) != 0 as should_warn,
      count(*) != 0 as should_error
    from (
      
    
  
    
    



select canteen_stall_id
from "warehouse_exp_db"."staging"."stg_transactions"
where canteen_stall_id is null



  
  
      
    ) dbt_internal_test