# Build from the repository root. Named targets keep each image independent.
# docker build --target airflow -t pipeline-airflow .
# docker build --target spark -t pipeline-spark .
# docker build --target kafka-producer -t pipeline-kafka-producer .
# docker build --target pipeline-runtime -t e2e-rice-runtime:local .

FROM apache/airflow:2.10.5-python3.10 AS airflow

USER root
RUN apt-get update && apt-get install -y --no-install-recommends openjdk-17-jre-headless \
    && ln -s /usr/lib/jvm/java-17-openjdk-$(dpkg --print-architecture) /opt/java \
    && apt-get clean && rm -rf /var/lib/apt/lists/*
ENV JAVA_HOME=/opt/java

USER airflow
COPY requirements.txt /tmp/requirements.txt
RUN pip install --no-cache-dir apache-airflow==2.10.5 -r /tmp/requirements.txt

# Kafka Structured Streaming dependencies, downloaded at build time rather than
# requiring Maven access each time a job starts.
RUN python - <<'PY'
import pathlib, urllib.request, pyspark
base = 'https://repo.maven.apache.org/maven2/'
jars = pathlib.Path(pyspark.__file__).parent / 'jars'
artifacts = [
    ('org/apache/spark', 'spark-sql-kafka-0-10_2.12', '3.5.3'),
    ('org/apache/spark', 'spark-token-provider-kafka-0-10_2.12', '3.5.3'),
    ('org/apache/kafka', 'kafka-clients', '3.4.1'),
    ('org/apache/commons', 'commons-pool2', '2.11.1'),
]
for group, artifact, version in artifacts:
    name = f'{artifact}-{version}.jar'
    urllib.request.urlretrieve(f'{base}{group}/{artifact}/{version}/{name}', jars / name)
PY

WORKDIR /opt/pipeline

FROM apache/spark:3.5.3 AS spark

USER root

# Install curl and Python packages
RUN apt-get update && \
    apt-get install -y --no-install-recommends curl && \
    apt-get clean && \
    rm -rf /var/lib/apt/lists/*

# Install GE without notebook dependency (incompatible with Python 3.9)
RUN pip install --no-cache-dir \
    boto3==1.34.0 \
    pandas==2.0.3 \
    psycopg2-binary==2.9.9 \
    kafka-python==2.0.2 && \
    pip install --no-cache-dir --no-deps great-expectations==0.17.23 && \
    pip install --no-cache-dir \
    altair jsonschema marshmallow pyparsing ruamel.yaml typing-extensions \
    tzlocal requests tqdm colorama mistune

# Download required JARs for S3A, Kafka, and PostgreSQL connectivity
ENV SPARK_JARS_DIR=/opt/spark/jars
RUN curl -fSL https://repo1.maven.org/maven2/org/apache/spark/spark-sql-kafka-0-10_2.12/3.5.3/spark-sql-kafka-0-10_2.12-3.5.3.jar \
    -o ${SPARK_JARS_DIR}/spark-sql-kafka-0-10_2.12-3.5.3.jar && \
    curl -fSL https://repo1.maven.org/maven2/org/apache/kafka/kafka-clients/3.5.1/kafka-clients-3.5.1.jar \
    -o ${SPARK_JARS_DIR}/kafka-clients-3.5.1.jar && \
    curl -fSL https://repo1.maven.org/maven2/org/apache/hadoop/hadoop-aws/3.3.4/hadoop-aws-3.3.4.jar \
    -o ${SPARK_JARS_DIR}/hadoop-aws-3.3.4.jar && \
    curl -fSL https://repo1.maven.org/maven2/com/amazonaws/aws-java-sdk-bundle/1.12.262/aws-java-sdk-bundle-1.12.262.jar \
    -o ${SPARK_JARS_DIR}/aws-java-sdk-bundle-1.12.262.jar && \
    curl -fSL https://repo1.maven.org/maven2/org/postgresql/postgresql/42.6.0/postgresql-42.6.0.jar \
    -o ${SPARK_JARS_DIR}/postgresql-42.6.0.jar && \
    curl -fSL https://repo1.maven.org/maven2/org/apache/spark/spark-token-provider-kafka-0-10_2.12/3.5.3/spark-token-provider-kafka-0-10_2.12-3.5.3.jar \
    -o ${SPARK_JARS_DIR}/spark-token-provider-kafka-0-10_2.12-3.5.3.jar && \
    curl -fSL https://repo1.maven.org/maven2/org/apache/commons/commons-pool2/2.11.1/commons-pool2-2.11.1.jar \
    -o ${SPARK_JARS_DIR}/commons-pool2-2.11.1.jar

WORKDIR /opt/spark_jobs

COPY src/spark/spark_batch_job.py src/spark/spark_streaming_job.py ./

FROM python:3.10-slim AS kafka-producer

WORKDIR /app
RUN pip install --no-cache-dir kafka-python==2.0.2
COPY src/kafka/producer.py ./producer.py
CMD ["python", "producer.py"]

# Default target for the modular rice deployment.
FROM airflow AS pipeline-runtime

# Match the Hadoop client shipped in PySpark 3.5.3 on both driver and executors.
RUN python - <<'PY'
import pathlib, urllib.request, pyspark
jars = pathlib.Path(pyspark.__file__).parent / 'jars'
for group, name, version in [
    ('org/apache/hadoop', 'hadoop-aws', '3.3.4'),
    ('com/amazonaws', 'aws-java-sdk-bundle', '1.12.262'),
]:
    jar = f'{name}-{version}.jar'
    urllib.request.urlretrieve(f'https://repo.maven.apache.org/maven2/{group}/{name}/{version}/{jar}', jars / jar)
PY
