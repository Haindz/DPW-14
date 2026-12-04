
    
    select
      count(*) as failures,
      count(*) != 0 as should_warn,
      count(*) != 0 as should_error
    from (
      
    
  
    
    



select gross_revenue
from "warehouse_exp_db"."gold"."agg_daily_stall_revenue"
where gross_revenue is null



  
  
      
    ) dbt_internal_test