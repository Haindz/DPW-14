

with stg as (
    select * from "warehouse_db"."staging"."stg_transactions"
),
d_students as (
    select * from "warehouse_db"."gold"."dim_students"
),
d_stalls as (
    select * from "warehouse_db"."gold"."dim_canteen_stalls"
),
d_pm as (
    select * from "warehouse_db"."gold"."dim_payment_methods"
),
d_date as (
    select * from "warehouse_db"."gold"."dim_date"
)


, existing_fct as (
    select transaction_key, transaction_id
    from "warehouse_db"."gold"."fct_canteen_transactions"
),
max_key as (
    select coalesce(max(transaction_key), 0) as max_val from "warehouse_db"."gold"."fct_canteen_transactions"
),
new_txns as (
    select
        s.transaction_id,
        row_number() over (order by s.transaction_timestamp, s.transaction_id) as new_seq
    from stg s
    where s.transaction_id not in (select transaction_id from existing_fct)
)
select
    coalesce(e.transaction_key, (m.max_val + n.new_seq)::bigint) as transaction_key,
    stg.transaction_id,
    d_date.date_key,
    d_students.student_key,
    d_stalls.stall_key,
    d_pm.payment_method_key,
    stg.item_name,
    stg.item_category,
    stg.quantity,
    stg.unit_price,
    stg.total_amount,
    stg.payment_status,
    stg.source_channel,
    stg.transaction_timestamp
from stg
inner join d_date on d_date.date_key = stg.date_key
inner join d_students on d_students.student_id = stg.student_id
inner join d_stalls on d_stalls.canteen_stall_id = stg.canteen_stall_id
inner join d_pm on d_pm.payment_method_code = stg.payment_method_code
left join existing_fct e on stg.transaction_id = e.transaction_id
left join new_txns n on stg.transaction_id = n.transaction_id
cross join max_key m
