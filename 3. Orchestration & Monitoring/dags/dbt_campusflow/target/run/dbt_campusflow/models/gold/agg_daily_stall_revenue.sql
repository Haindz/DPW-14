
      -- back compat for old kwarg name
  
  
        
            
                
                
            
                
                
            
        
    

    

    merge into "warehouse_db"."gold"."agg_daily_stall_revenue" as DBT_INTERNAL_DEST
        using "agg_daily_stall_revenue__dbt_tmp034649981863" as DBT_INTERNAL_SOURCE
        on (
                    DBT_INTERNAL_SOURCE.date_key = DBT_INTERNAL_DEST.date_key
                ) and (
                    DBT_INTERNAL_SOURCE.stall_key = DBT_INTERNAL_DEST.stall_key
                )

    
    when matched then update set
        "date_key" = DBT_INTERNAL_SOURCE."date_key","stall_key" = DBT_INTERNAL_SOURCE."stall_key","total_orders" = DBT_INTERNAL_SOURCE."total_orders","total_items_sold" = DBT_INTERNAL_SOURCE."total_items_sold","gross_revenue" = DBT_INTERNAL_SOURCE."gross_revenue","successful_revenue" = DBT_INTERNAL_SOURCE."successful_revenue"
    

    when not matched then insert
        ("date_key", "stall_key", "total_orders", "total_items_sold", "gross_revenue", "successful_revenue")
    values
        ("date_key", "stall_key", "total_orders", "total_items_sold", "gross_revenue", "successful_revenue")


  