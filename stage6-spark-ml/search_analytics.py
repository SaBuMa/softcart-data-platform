"""Stage 6 · search-term analytics and the 2023 sales forecast, one function per task.

The notebook calls these step by step; tests/ run them on the committed data.
"""
import json
import os
import tarfile

from pyspark.ml.feature import VectorAssembler
from pyspark.ml.regression import LinearRegressionModel
import pyspark.sql.functions as F


def load_searchterms(spark, path):
    """Task 3: header=True names the columns; inferSchema=True types them (one extra scan).

    The file starts with a UTF-8 BOM. Spark 2.4.3 stripped it in the lab, but that is
    version behaviour, not a promise: remove it explicitly so the first column is "day".
    """
    df = spark.read.csv(path, header=True, inferSchema=True)
    return df.toDF(*[c.lstrip("\ufeff") for c in df.columns])


def shape(df):
    """Task 4: Spark has no .shape; count() scans, columns come from the schema."""
    return df.count(), len(df.columns)


def column_type(df, column):
    """Task 6: ask by name, not position."""
    return dict(df.dtypes)[column]


def count_term(df, term):
    """Task 7: exact match on the whole value."""
    return df.filter(F.col("searchterm") == term).count()


def top_terms(df, n=5):
    """Task 8: most frequent terms, biggest first; ties broken by name so the order is deterministic."""
    return (
        df.groupBy("searchterm").count()
        .orderBy(F.desc("count"), F.asc("searchterm"))
        .limit(n)
        .collect()
    )


def extract_model(archive, dest):
    """Task 9: open the box. Returns the model folder and its metadata label."""
    with tarfile.open(archive, "r:gz") as tar:
        try:
            tar.extractall(dest, filter="data")   # refuses unsafe paths (Python 3.11.4+)
        except TypeError:
            tar.extractall(dest)
    folder = os.path.join(dest, "sales_prediction.model")
    with open(os.path.join(folder, "metadata", "part-00000"), encoding="utf-8") as f:
        metadata = json.loads(f.readline())
    return folder, metadata


def load_model(folder):
    """Task 9: the label says LinearRegressionModel, so that is the loader (not PipelineModel)."""
    return LinearRegressionModel.load(folder)


def predict_year(spark, model, year):
    """Task 10: the model reads a vector column named "features" built from the year."""
    year_df = spark.createDataFrame([(year,)], ["year"])          # (year,) is a one-item tuple
    assembler = VectorAssembler(inputCols=["year"], outputCol="features")
    return model.transform(assembler.transform(year_df)).collect()[0]["prediction"]
