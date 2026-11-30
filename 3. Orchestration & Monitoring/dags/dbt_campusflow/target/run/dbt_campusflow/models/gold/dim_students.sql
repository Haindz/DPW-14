
      -- back compat for old kwarg name
  
  
        
            
            
            
            
        
    

    

    merge into "warehouse_db"."gold"."dim_students" as DBT_INTERNAL_DEST
        using "dim_students__dbt_tmp034643494396" as DBT_INTERNAL_SOURCE
        on ((DBT_INTERNAL_SOURCE.student_id = DBT_INTERNAL_DEST.student_id))

    
    when matched then update set
        "student_id" = DBT_INTERNAL_SOURCE."student_id","student_name" = DBT_INTERNAL_SOURCE."student_name","campus_major" = DBT_INTERNAL_SOURCE."campus_major","updated_at" = DBT_INTERNAL_SOURCE."updated_at"
    

    when not matched then insert
        ("student_key", "student_id", "student_name", "campus_major", "created_at", "updated_at")
    values
        ("student_key", "student_id", "student_name", "campus_major", "created_at", "updated_at")


  