
    
    

select
    stall_key as unique_field,
    count(*) as n_records

from "warehouse_exp_db"."gold"."dim_canteen_stalls"
where stall_key is not null
group by stall_key
having count(*) > 1


