
    
    select
      count(*) as failures,
      count(*) != 0 as should_warn,
      count(*) != 0 as should_error
    from (
      
    
  
    
    



select campus_major
from "warehouse_exp_db"."gold"."dim_students"
where campus_major is null



  
  
      
    ) dbt_internal_test