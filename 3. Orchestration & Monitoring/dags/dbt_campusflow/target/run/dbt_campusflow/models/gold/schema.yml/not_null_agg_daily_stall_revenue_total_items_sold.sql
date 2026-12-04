
    
    select
      count(*) as failures,
      count(*) != 0 as should_warn,
      count(*) != 0 as should_error
    from (
      
    
  
    
    



select total_items_sold
from "warehouse_exp_db"."gold"."agg_daily_stall_revenue"
where total_items_sold is null



  
  
      
    ) dbt_internal_test