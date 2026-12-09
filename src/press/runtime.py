"""Accesso a Spark. Su Databricks restituisce la sessione già pronta."""
from pyspark.sql import SparkSession


def get_spark() -> SparkSession:
    return SparkSession.builder.getOrCreate()
