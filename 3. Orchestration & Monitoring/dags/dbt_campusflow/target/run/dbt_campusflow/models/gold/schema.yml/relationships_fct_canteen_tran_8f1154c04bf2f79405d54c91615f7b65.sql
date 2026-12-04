
    
    select
      count(*) as failures,
      count(*) != 0 as should_warn,
      count(*) != 0 as should_error
    from (
      
    
  
    
    

with child as (
    select student_key as from_field
    from "warehouse_exp_db"."gold"."fct_canteen_transactions"
    where student_key is not null
),

parent as (
    select student_key as to_field
    from "warehouse_exp_db"."gold"."dim_students"
)

select
    from_field

from child
left join parent
    on child.from_field = parent.to_field

where parent.to_field is null



  
  
      
    ) dbt_internal_test