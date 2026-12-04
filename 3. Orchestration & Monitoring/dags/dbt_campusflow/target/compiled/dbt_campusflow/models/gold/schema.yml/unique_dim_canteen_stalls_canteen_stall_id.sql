
    
    

select
    canteen_stall_id as unique_field,
    count(*) as n_records

from "warehouse_exp_db"."gold"."dim_canteen_stalls"
where canteen_stall_id is not null
group by canteen_stall_id
having count(*) > 1


