
    
    

select
    payment_method_code as unique_field,
    count(*) as n_records

from "warehouse_exp_db"."gold"."dim_payment_methods"
where payment_method_code is not null
group by payment_method_code
having count(*) > 1


