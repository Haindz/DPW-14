
    
    select
      count(*) as failures,
      count(*) != 0 as should_warn,
      count(*) != 0 as should_error
    from (
      
    
  
    
    



select student_name
from "warehouse_exp_db"."gold"."dim_students"
where student_name is null



  
  
      
    ) dbt_internal_test