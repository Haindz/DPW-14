
    
    

select
    student_key as unique_field,
    count(*) as n_records

from "warehouse_exp_db"."gold"."dim_students"
where student_key is not null
group by student_key
having count(*) > 1


