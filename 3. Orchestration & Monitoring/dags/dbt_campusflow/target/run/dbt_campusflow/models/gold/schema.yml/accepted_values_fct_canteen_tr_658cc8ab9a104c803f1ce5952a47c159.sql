
    
    select
      count(*) as failures,
      count(*) != 0 as should_warn,
      count(*) != 0 as should_error
    from (
      
    
  
    
    

with all_values as (

    select
        item_category as value_field,
        count(*) as n_records

    from "warehouse_exp_db"."gold"."fct_canteen_transactions"
    group by item_category

)

select *
from all_values
where value_field not in (
    'FOOD','BEVERAGE','SNACK'
)



  
  
      
    ) dbt_internal_test