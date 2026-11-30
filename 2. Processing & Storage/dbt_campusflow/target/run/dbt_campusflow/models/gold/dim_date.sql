
      -- back compat for old kwarg name
  
  
        
            
            
            
            
        
    

    

    merge into "warehouse_db"."gold"."dim_date" as DBT_INTERNAL_DEST
        using "dim_date__dbt_tmp181217928223" as DBT_INTERNAL_SOURCE
        on ((DBT_INTERNAL_SOURCE.date_key = DBT_INTERNAL_DEST.date_key))

    
    when matched then update set
        "date_key" = DBT_INTERNAL_SOURCE."date_key","full_date" = DBT_INTERNAL_SOURCE."full_date","day_of_week" = DBT_INTERNAL_SOURCE."day_of_week","month" = DBT_INTERNAL_SOURCE."month","year" = DBT_INTERNAL_SOURCE."year","is_weekend" = DBT_INTERNAL_SOURCE."is_weekend","day_name" = DBT_INTERNAL_SOURCE."day_name","month_name" = DBT_INTERNAL_SOURCE."month_name"
    

    when not matched then insert
        ("date_key", "full_date", "day_of_week", "month", "year", "is_weekend", "day_name", "month_name")
    values
        ("date_key", "full_date", "day_of_week", "month", "year", "is_weekend", "day_name", "month_name")


  