"""Create a Spark session with a reachable driver endpoint."""
import os


def spark_session(name, *, local=False):
    from pyspark.sql import SparkSession

    builder = (
        SparkSession.builder.appName(name)
        .master("local[2]" if local else os.getenv("SPARK_MASTER_URL", "local[2]"))
        .config("spark.driver.host", os.getenv("SPARK_DRIVER_HOST", "127.0.0.1"))
        .config("spark.driver.bindAddress", "0.0.0.0")
        .config("spark.executor.memory", "512m")
        .config("spark.cores.max", "1")
        .config("spark.sql.shuffle.partitions", "2")
        .config("spark.ui.enabled", "false")
    )
    if "MINIO_ENDPOINT" in os.environ:
        for key, value in {
            "endpoint": os.environ["MINIO_ENDPOINT"],
            "access.key": os.environ["MINIO_ROOT_USER"],
            "secret.key": os.environ["MINIO_ROOT_PASSWORD"],
            "path.style.access": "true",
            "connection.ssl.enabled": str(os.environ["MINIO_ENDPOINT"].startswith("https:")).lower(),
            "aws.credentials.provider": "org.apache.hadoop.fs.s3a.SimpleAWSCredentialsProvider",
        }.items():
            builder.config("spark.hadoop.fs.s3a." + key, value)
    return builder.getOrCreate()
