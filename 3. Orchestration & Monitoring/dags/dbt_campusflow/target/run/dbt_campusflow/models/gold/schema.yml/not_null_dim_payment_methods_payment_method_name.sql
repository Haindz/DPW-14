
    
    select
      count(*) as failures,
      count(*) != 0 as should_warn,
      count(*) != 0 as should_error
    from (
      
    
  
    
    



select payment_method_name
from "warehouse_exp_db"."gold"."dim_payment_methods"
where payment_method_name is null



  
  
      
    ) dbt_internal_test