
  create view "warehouse_exp_db"."staging"."stg_transactions__dbt_tmp"
    
    
  as (
    

with source as (
    select * from "warehouse_exp_db"."staging"."stg_canteen_transactions"
),

staged as (
    select
        transaction_id,
        timestamp as transaction_timestamp,
        date(timestamp) as transaction_date,
        to_char(timestamp, 'YYYYMMDD')::int as date_key,
        student_id,
        student_name,
        campus_major,
        canteen_stall_id,
        canteen_stall_name,
        item_name,
        item_category,
        quantity,
        unit_price,
        total_amount,
        payment_method as payment_method_code,
        case payment_method
            when 'QRIS' then 'QRIS Payment'
            when 'KTM_PAY' then 'KTM / Student Card RFID'
            when 'CASH' then 'Cash'
            when 'BANK_TRANSFER' then 'Bank Transfer'
            else payment_method
        end as payment_method_name,
        payment_status,
        source_channel,
        _ingested_at,
        _batch_id
    from source
)

select * from staged
  );