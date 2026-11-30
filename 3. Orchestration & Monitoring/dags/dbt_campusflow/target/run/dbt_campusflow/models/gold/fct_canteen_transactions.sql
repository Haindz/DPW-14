
      -- back compat for old kwarg name
  
  
        
            
            
            
            
        
    

    

    merge into "warehouse_db"."gold"."fct_canteen_transactions" as DBT_INTERNAL_DEST
        using "fct_canteen_transactions__dbt_tmp034648687403" as DBT_INTERNAL_SOURCE
        on ((DBT_INTERNAL_SOURCE.transaction_id = DBT_INTERNAL_DEST.transaction_id))

    
    when matched then update set
        "transaction_id" = DBT_INTERNAL_SOURCE."transaction_id","date_key" = DBT_INTERNAL_SOURCE."date_key","student_key" = DBT_INTERNAL_SOURCE."student_key","stall_key" = DBT_INTERNAL_SOURCE."stall_key","payment_method_key" = DBT_INTERNAL_SOURCE."payment_method_key","item_name" = DBT_INTERNAL_SOURCE."item_name","item_category" = DBT_INTERNAL_SOURCE."item_category","quantity" = DBT_INTERNAL_SOURCE."quantity","unit_price" = DBT_INTERNAL_SOURCE."unit_price","total_amount" = DBT_INTERNAL_SOURCE."total_amount","payment_status" = DBT_INTERNAL_SOURCE."payment_status","source_channel" = DBT_INTERNAL_SOURCE."source_channel","transaction_timestamp" = DBT_INTERNAL_SOURCE."transaction_timestamp"
    

    when not matched then insert
        ("transaction_key", "transaction_id", "date_key", "student_key", "stall_key", "payment_method_key", "item_name", "item_category", "quantity", "unit_price", "total_amount", "payment_status", "source_channel", "transaction_timestamp")
    values
        ("transaction_key", "transaction_id", "date_key", "student_key", "stall_key", "payment_method_key", "item_name", "item_category", "quantity", "unit_price", "total_amount", "payment_status", "source_channel", "transaction_timestamp")


  