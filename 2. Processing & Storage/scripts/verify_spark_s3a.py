from pyspark.sql import SparkSession
import sys

def main():
    spark = SparkSession.builder \
        .appName("Phase2_3_S3A_Verification") \
        .master("spark://spark-master:7077") \
        .getOrCreate()

    print("=== SPARK SQL CONFIGURATIONS ===")
    print("spark.sql.extensions:", spark.conf.get("spark.sql.extensions", "NOT_SET"))
    print("spark.sql.catalog.spark_catalog:", spark.conf.get("spark.sql.catalog.spark_catalog", "NOT_SET"))

    print("\n=== HADOOP S3A CONFIGURATIONS ===")
    hadoop_conf = spark.sparkContext._jsc.hadoopConfiguration()
    print("fs.s3a.endpoint:", hadoop_conf.get("fs.s3a.endpoint"))
    print("fs.s3a.access.key:", hadoop_conf.get("fs.s3a.access.key"))
    print("fs.s3a.path.style.access:", hadoop_conf.get("fs.s3a.path.style.access"))
    print("fs.s3a.impl:", hadoop_conf.get("fs.s3a.impl"))

    print("\n=== MINIO S3A DIRECTORY PROBE ===")
    path = spark._jvm.org.apache.hadoop.fs.Path("s3a://campusflow/")
    fs = path.getFileSystem(hadoop_conf)
    exists = fs.exists(path)
    print("s3a://campusflow/ exists:", exists)
    assert exists, "Bucket path s3a://campusflow/ does not exist!"

    file_statuses = fs.listStatus(path)
    print(f"Prefixes found in s3a://campusflow/ ({len(file_statuses)} items):")
    for s in file_statuses:
        print(f"  - {s.getPath().getName()}")

    spark.stop()
    print("\nVERIFICATION_COMPLETE_SUCCESS")

if __name__ == "__main__":
    main()
