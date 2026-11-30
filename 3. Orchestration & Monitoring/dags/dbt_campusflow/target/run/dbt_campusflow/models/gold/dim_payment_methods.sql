
      -- back compat for old kwarg name
  
  
        
            
            
            
            
        
    

    

    merge into "warehouse_db"."gold"."dim_payment_methods" as DBT_INTERNAL_DEST
        using "dim_payment_methods__dbt_tmp034643482410" as DBT_INTERNAL_SOURCE
        on ((DBT_INTERNAL_SOURCE.payment_method_code = DBT_INTERNAL_DEST.payment_method_code))

    
    when matched then update set
        "payment_method_code" = DBT_INTERNAL_SOURCE."payment_method_code","payment_method_name" = DBT_INTERNAL_SOURCE."payment_method_name"
    

    when not matched then insert
        ("payment_method_key", "payment_method_code", "payment_method_name")
    values
        ("payment_method_key", "payment_method_code", "payment_method_name")


  