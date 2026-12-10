# Stage 6 · Search analytics and a sales forecast with Spark ML

SoftCart's search terms analyzed with Spark DataFrames, then a pre-trained Spark ML model loaded to forecast 2023 sales: **175.17**. Every count was predicted from the raw file with shell tools before Spark produced it, and all of them matched.

| Check | Result |
|---|---|
| Spark running | 2.4.3 (the lab's pre-installed Spark, found by `findspark`) |
| [`searchterms.csv`](../data/stage6/searchterms.csv) | 10,000 rows × 4 columns; starts with a UTF-8 BOM; no final newline |
| Schema | `day`, `month`, `year` integer; `searchterm` string |
| Partitions | 1 (a 228 KB file is far below the 128 MB split size) |
| `gaming laptop` searches | 499 (Spark) = 499 (`grep`) |
| Distinct search terms | 10 |
| Model | `LinearRegressionModel`, saved with Spark 2.4.3, 1 feature (year) |
| Model line | sales = 6.522567861… × year − 13,019.989… |
| **Sales forecast for 2023** | **175.16564294006457** (unit not stated in the data) |

**Files:** [`spark_ml_ops.ipynb`](spark_ml_ops.ipynb) (the 10 tasks, step by step) · [`search_analytics.py`](search_analytics.py) (one function per task, used by the tests)

## Tasks 1–3 · Session, download, load

```python
spark = SparkSession.builder.appName("Final Project").getOrCreate()   # idempotent
df = spark.read.csv("searchterms.csv", header=True, inferSchema=True)
```

- **Two Spark installations:** `pip install pyspark` installed a recent version, but `findspark.init()` put the lab's 2.4.3 first; `pyspark.__file__` shows which one was imported.
- **The file's first 3 bytes are a BOM** (`357 273 277`). Spark 2.4.3 stripped it from the first column's name; [`search_analytics.py`](search_analytics.py) removes it explicitly, because that is version behaviour, not a promise.
- **`wc -l` = 10,000 is right for two wrong reasons:** header + 10,000 rows, minus one because the last line has no `\n`.

![BOM and line count](screenshots/task2-bom-and-line-count.png)

## Tasks 4–8 · Search-term analytics

| Task | Code | Result | Witness |
|---|---|---|---|
| 4 · rows and columns | `df.count()`, `len(df.columns)` | (10000, 4) | `wc -l` + header |
| 5 · top 5 rows | `df.show(5)` | file order | `head -6` |
| 6 · type of `searchterm` | `df.schema["searchterm"].dataType` | `StringType` | `printSchema()` |
| 7 · `gaming laptop` | `df.filter(df.searchterm == "gaming laptop").count()` | 499 | `grep -c ',gaming laptop$'` |
| 8 · top 5 terms | `groupBy("searchterm").count().sort(F.desc("count"))` | below | `cut \| sort \| uniq -c \| sort -rn` |

**Top 5:** mobile 6 inch 2,312 · mobile 5g 2,301 · mobile latest 1,327 · laptop 935 · tablet wifi 896. The 6th (tablet 10 inch, 715) is far below the 5th, so the cut is unambiguous.

![Top 5 vs shell pipeline](screenshots/task8-top5-vs-shell.png)

- **`show(5)` adds no `ORDER BY`:** it matched the file because there is 1 partition, so one reader reads top to bottom.
- **Ask for a column's type by name** (`dict(df.dtypes)["searchterm"]`), never by position (`df.dtypes[3]`).
- **Lazy evaluation:** `df.select(...).distinct()` alone prints a plan; nothing runs until `.show()`.
- **`F.desc("count")` names the column;** `df.count` is the method.
- **The progress bar showed 200 tasks for 10 groups:** `groupBy` shuffles into `spark.sql.shuffle.partitions` pieces, 200 by default.

## Task 9 · Load the sales forecast model

The model arrives as a sealed box: open it, read the label, then load it with the loader the label names.

```python
# sales_prediction.model/metadata/part-00000:
# "class":"org.apache.spark.ml.regression.LinearRegressionModel", "sparkVersion":"2.4.3"
model = LinearRegressionModel.load("./sales_prediction.model")
model.coefficients, model.intercept, model.numFeatures   # (DenseVector([6.5226]), -13019.989140447298, 1)
```

`PipelineModel.load(...)` failed first: *Expected class name org.apache.spark.ml.PipelineModel but found class name org.apache.spark.ml.regression.LinearRegressionModel*. The class path gives both the import and the loader.

![Wrong loader](screenshots/task9-wrong-loader-error.png)

## Task 10 · Predict the sales for 2023

```python
year_df = spark.createDataFrame([(2023,)], ["year"])
assembler = VectorAssembler(inputCols=["year"], outputCol="features")
prediction = model.transform(assembler.transform(year_df))      # 175.16564294006457
```

![Prediction](screenshots/task10-prediction-2023.png)

**The hand check disagreed by 0.065, and the display was the cause.** `DenseVector` rounds what it shows to 4 decimals:

```
displayed coefficient   6.5226        × 2023 − 13019.989... = 175.2307
real coefficient        6.52256786... × 2023 − 13019.989... = 175.1656  = the model
gap                     0.0000321 × 2023 ≈ 0.065
```

Rounding is a display choice until you compute with the rounded value. `model.coefficients[0]` gives the full value. 2023 may also be an extrapolation: the training years are not in the model folder, and the data does not state the unit of `sales`.

## Tested on real Spark

[`tests/test_stage6_spark.py`](../tests/test_stage6_spark.py) runs in CI's Spark job: schema, shape, counts, top 5, and the saved model loaded to reproduce the 2023 forecast and the hand check.

## What I'd improve

An explicit schema, right-sized shuffle partitions, normalized search terms, a saved `PipelineModel` (assembler + regression), and the training range and unit documented with the model. Details: [docs/improvements.md](../docs/improvements.md#stage-6--spark-ml).
