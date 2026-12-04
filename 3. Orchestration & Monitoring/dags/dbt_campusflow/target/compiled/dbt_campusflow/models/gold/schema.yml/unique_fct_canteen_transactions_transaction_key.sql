
    
    

select
    transaction_key as unique_field,
    count(*) as n_records

from "warehouse_exp_db"."gold"."fct_canteen_transactions"
where transaction_key is not null
group by transaction_key
having count(*) > 1


