
    
    select
      count(*) as failures,
      count(*) != 0 as should_warn,
      count(*) != 0 as should_error
    from (
      
    
  
    
    

select
    transaction_key as unique_field,
    count(*) as n_records

from "warehouse_exp_db"."gold"."fct_canteen_transactions"
where transaction_key is not null
group by transaction_key
having count(*) > 1



  
  
      
    ) dbt_internal_test