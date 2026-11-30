
      -- back compat for old kwarg name
  
  
        
            
            
            
            
        
    

    

    merge into "warehouse_db"."gold"."dim_canteen_stalls" as DBT_INTERNAL_DEST
        using "dim_canteen_stalls__dbt_tmp181217940865" as DBT_INTERNAL_SOURCE
        on ((DBT_INTERNAL_SOURCE.canteen_stall_id = DBT_INTERNAL_DEST.canteen_stall_id))

    
    when matched then update set
        "canteen_stall_id" = DBT_INTERNAL_SOURCE."canteen_stall_id","canteen_stall_name" = DBT_INTERNAL_SOURCE."canteen_stall_name"
    

    when not matched then insert
        ("stall_key", "canteen_stall_id", "canteen_stall_name", "created_at")
    values
        ("stall_key", "canteen_stall_id", "canteen_stall_name", "created_at")


  