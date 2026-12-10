"""Stage 6 on real Spark: runs where PySpark and Java are installed (the CI spark job)."""
import pytest

pyspark = pytest.importorskip("pyspark")

import os  # noqa: E402

from pyspark.sql import SparkSession  # noqa: E402

import search_analytics as sa  # noqa: E402
from conftest import DATA  # noqa: E402

CSV = os.path.join(DATA, "stage6", "searchterms.csv")
MODEL = os.path.join(DATA, "stage6", "model.tar.gz")


@pytest.fixture(scope="module")
def spark():
    session = (SparkSession.builder.master("local[1]").appName("softcart-tests")
               .config("spark.sql.shuffle.partitions", "4").getOrCreate())
    yield session
    session.stop()


@pytest.fixture(scope="module")
def df(spark):
    return sa.load_searchterms(spark, CSV)


@pytest.fixture(scope="module")
def model(tmp_path_factory):
    folder, metadata = sa.extract_model(MODEL, str(tmp_path_factory.mktemp("model")))
    assert metadata["class"].endswith("LinearRegressionModel")
    return sa.load_model(folder)


def test_schema_and_bom(df):
    assert df.columns == ["day", "month", "year", "searchterm"]   # BOM removed from the first name
    assert sa.column_type(df, "searchterm") == "string"
    assert sa.column_type(df, "year") == "int"


def test_shape(df):
    assert sa.shape(df) == (10000, 4)


def test_gaming_laptop(df):
    assert sa.count_term(df, "gaming laptop") == 499


def test_top5(df):
    top = [(r["searchterm"], r["count"]) for r in sa.top_terms(df, 6)]
    assert top[:5] == [("mobile 6 inch", 2312), ("mobile 5g", 2301), ("mobile latest", 1327),
                       ("laptop", 935), ("tablet wifi", 896)]
    assert top[5] == ("tablet 10 inch", 715)                      # no tie at the cut


def test_model_shape(model):
    assert model.numFeatures == 1
    assert round(float(model.coefficients[0]), 4) == 6.5226      # what DenseVector displays
    assert model.intercept == pytest.approx(-13019.989140447298)


def test_prediction_2023(spark, model):
    prediction = sa.predict_year(spark, model, 2023)
    assert prediction == pytest.approx(175.16564294006457, abs=1e-6)
    by_hand = float(model.coefficients[0]) * 2023 + model.intercept
    assert prediction == pytest.approx(by_hand, abs=1e-9)          # the model is the straight line
    rounded = 6.5226 * 2023 + model.intercept
    assert abs(rounded - prediction) > 0.06                       # the displayed coefficient is too rounded to compute with
