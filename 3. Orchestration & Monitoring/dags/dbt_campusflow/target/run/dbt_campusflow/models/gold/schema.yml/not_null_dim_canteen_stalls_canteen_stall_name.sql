
    
    select
      count(*) as failures,
      count(*) != 0 as should_warn,
      count(*) != 0 as should_error
    from (
      
    
  
    
    



select canteen_stall_name
from "warehouse_exp_db"."gold"."dim_canteen_stalls"
where canteen_stall_name is null



  
  
      
    ) dbt_internal_test