"""Independent validation for the SoftCart capstone: plain Python, no Spark, no databases.

Every number quoted in the READMEs is recomputed here straight from the raw files,
the same "second witness" idea used during the project (grep vs Spark, awk vs SQL).

    python validation/validate.py                    # stages with committed data; downloads Stage 1-2 if online
    python validation/validate.py --require-network  # CI: a failed download is a failure, not a skip

Exit code 0 = every check passed (skips allowed), 1 = at least one check failed.
"""
import argparse
import collections
import csv
import datetime
import gzip
import io
import json
import os
import re
import sys
import tarfile
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")
CACHE = os.path.join(ROOT, ".cache")

SOURCES = {
    "oltpdata.csv": "https://cf-courses-data.s3.us.cloud-object-storage.appdomain.cloud/"
                    "IBM-DB0321EN-SkillsNetwork/oltp/oltpdata.csv",
    "catalog.json": "https://cf-courses-data.s3.us.cloud-object-storage.appdomain.cloud/"
                    "IBM-DB0321EN-SkillsNetwork/nosql/catalog.json",
}

# The numbers the READMEs state. Each check compares one of these with a recomputation.
EXPECTED = {
    "stage1": {"rows": 2605, "newlines": 2604, "repeated_customer_ids": 87,
               "distinct_timestamps": 2605, "quantity_range": (1, 5)},
    "stage2": {"documents": 438, "newlines": 437, "laptop": 389, "smart phone": 24,
               "television": 25, "phones_6_inch": 8, "avg_phone_screen": 6},
    "stage3": {"dim_rows": {"DimDate": 1096, "DimCategory": 5, "DimCountry": 56}, "fact_rows": 300000,
               "dimcountry_newlines": 57, "total_amount": 1201006258,
               "yearly": {2019: 399729036, 2020: 400441641, 2021: 400835581},
               "yearly_avg": {2019: 3999.69, 2020: 3995.23, 2021: 4015.18}, "overall_avg": 4003.35,
               "swapped_dates": 264, "wrong_quarters": 12,
               "grouping_sets_rows": 342, "rollup_rows": 172, "cube_rows": 228,
               "mqt_rows": 56, "italy": 21844913},
    "stage4": {"rows": 68003, "total_sales": 23323669, "distinct_rows": 44838,
               "years": [2020], "feb_days_present": 27, "feb_missing_days": [1, 2],
               "monthly_sales": [2143579, 1673807, 1988763, 1866881, 1937700, 1992023,
                                 1975697, 1961923, 1931054, 1974957, 1950553, 1926732],
               "category_sales": {"Electronics": 22456250, "Ebooks": 594863, "Music": 272556},
               "mobile_quarters": [1905903, 1953107, 1865315, 1837005],
               "mobile_total": 7561330, "january_per_day": 69148},
    "stage5a": {"oltp_rows": 13836, "oltp_rowids": (104, 13939),
                "warehouse_rows": 12186, "warehouse_rowids": (104, 12289),
                "new_rows": 1650, "new_quantity_sum": 4955, "price_range": (51, 4999)},
    "stage5b": {"log_lines": 10000, "distinct_ips": 1753, "excluded_ip_lines": 82,
                "extracted_bytes": 139874, "transformed_lines": 9918, "transformed_bytes": 138644,
                "unclosed_quote_line": 8899},
    "stage6": {"rows": 10000, "columns": ["day", "month", "year", "searchterm"],
               "distinct_terms": 10, "gaming_laptop": 499,
               "top5": [("mobile 6 inch", 2312), ("mobile 5g", 2301), ("mobile latest", 1327),
                        ("laptop", 935), ("tablet wifi", 896)],
               "sixth": ("tablet 10 inch", 715),
               "model_class": "org.apache.spark.ml.regression.LinearRegressionModel",
               "model_spark_version": "2.4.3"},
}
EXCLUDED_IP = "198.46.149.143"


# --------------------------------------------------------------------------- facts
def stage1_facts(path):
    raw = open(path, "rb").read()
    rows = list(csv.reader(io.StringIO(raw.decode("utf-8"))))
    customers = collections.Counter(r[1] for r in rows)
    quantities = [int(r[3]) for r in rows]
    return {
        "rows": len(rows),
        "newlines": raw.count(b"\n"),
        "has_header": not rows[0][0].isdigit(),
        "repeated_customer_ids": sum(1 for c in customers.values() if c > 1),
        "distinct_timestamps": len({r[4] for r in rows}),
        "quantity_range": (min(quantities), max(quantities)),
    }


def stage2_facts(path):
    raw = open(path, "rb").read()
    docs = [json.loads(line) for line in raw.decode("utf-8").splitlines() if line.strip()]
    types = collections.Counter(d["type"] for d in docs)
    phones = [d for d in docs if d["type"] == "smart phone"]
    return {
        "documents": len(docs),
        "newlines": raw.count(b"\n"),
        "types": dict(types),
        "phones_6_inch": sum(1 for d in phones if d["screen size"] == 6),
        "avg_phone_screen": sum(d["screen size"] for d in phones) / len(phones),
    }


def stage3_facts(folder):
    def read(name):
        opener = gzip.open if name.endswith(".gz") else open
        with opener(os.path.join(folder, name), "rt", newline="", encoding="utf-8-sig") as f:
            return list(csv.DictReader(f))
    dates, categories = read("DimDate.csv"), read("DimCategory.csv")
    countries, facts = read("DimCountry.csv"), read("FactSales.csv.gz")
    country_raw = open(os.path.join(folder, "DimCountry.csv"), "rb").read()
    year_of = {r["dateid"]: int(r["Year"]) for r in dates}
    name_of = {r["countryid"]: r["country"] for r in countries}
    keys = {"dateid": set(year_of), "categoryid": {r["categoryid"] for r in categories},
            "countryid": set(name_of)}
    yearly, count, by_country = collections.Counter(), collections.Counter(), collections.Counter()
    pairs, year_country = set(), set()
    for r in facts:
        amount, year = int(r["amount"]), year_of[r["dateid"]]
        yearly[year] += amount
        count[year] += 1
        by_country[name_of[r["countryid"]]] += amount
        pairs.add((r["countryid"], r["categoryid"]))
        year_country.add((year, r["countryid"]))
    n_countries = len({c for c, _ in pairs})
    n_categories = len({g for _, g in pairs})
    return {
        "dim_rows": {"DimDate": len(dates), "DimCategory": len(categories), "DimCountry": len(countries)},
        "fact_rows": len(facts),
        "dimcountry_bom": country_raw.startswith(b"\xef\xbb\xbf"),
        "dimcountry_newlines": country_raw.count(b"\n"),
        "orphan_keys": sum(1 for r in facts if any(r[k] not in keys[k] for k in keys)),
        "empty_keys": sum(1 for r in facts if any(r[k] == "" for k in keys)),
        "total_amount": sum(yearly.values()),
        "yearly": dict(yearly),
        "yearly_avg": {y: round(yearly[y] / count[y], 2) for y in yearly},
        "overall_avg": round(sum(yearly.values()) / len(facts), 2),
        # month and day swapped in "date", and quarter-end days in the next quarter
        "swapped_dates": sum(1 for r in dates if r["date"] != datetime.date(
            int(r["Year"]), int(r["Month"]), int(r["Day"])).isoformat()),
        "wrong_quarters": sum(1 for r in dates if int(r["Quarter"]) != (int(r["Month"]) - 1) // 3 + 1),
        # rows each OLAP query returns: one per group present, plus subtotals and the grand total
        "grouping_sets_rows": len(pairs) + n_countries + n_categories + 1,
        "rollup_rows": len(year_country) + len(yearly) + 1,
        "cube_rows": len(year_country) + len(yearly) + n_countries + 1,
        "mqt_rows": len(by_country),
        "mqt_total": sum(by_country.values()),
        "italy": by_country["Italy"],
    }


def stage4_facts(path):
    with open(path, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    monthly = collections.Counter()
    days = collections.defaultdict(set)
    category = collections.Counter()
    mobile = collections.Counter()
    quarter_mismatch = 0
    for r in rows:
        m, price = int(r["month"]), int(r["price"])
        monthly[m] += price
        days[m].add(int(r["day"]))
        category[r["category"]] += price
        if r["item"] == "Mobile":
            mobile[int(r["quarter"])] += price
        if (m - 1) // 3 + 1 != int(r["quarter"]):
            quarter_mismatch += 1
    return {
        "rows": len(rows),
        "total_sales": sum(int(r["price"]) for r in rows),
        "distinct_rows": len({tuple(r.values()) for r in rows}),
        "years": sorted({int(r["year"]) for r in rows}),
        "monthly_sales": [monthly[m] for m in range(1, 13)],
        "days_per_month": {m: len(days[m]) for m in range(1, 13)},
        "feb_missing_days": sorted(set(range(1, 30)) - days[2]),
        "per_day": {m: round(monthly[m] / len(days[m])) for m in range(1, 13)},
        "category_sales": dict(category),
        "mobile_quarters": [mobile[q] for q in range(1, 5)],
        "quarter_mismatch": quarter_mismatch,
    }


def stage5a_facts(sql_path, csv_path):
    sql = open(sql_path, encoding="utf-8").read()
    oltp = [tuple(map(int, m)) for m in re.findall(r"\((\d+),\s*(\d+),\s*(\d+),\s*(\d+)\)", sql)]
    raw = open(csv_path, "rb").read()
    with open(csv_path, newline="", encoding="utf-8") as f:
        wh = list(csv.DictReader(f))
    oltp_ids = [r[0] for r in oltp]
    wh_ids = [int(r["rowid"]) for r in wh]
    by_id = {r[0]: r for r in oltp}
    mismatches = sum(
        1 for r in wh
        if (int(r["product_id"]), int(r["customer_id"]), int(r["quantity"])) != by_id[int(r["rowid"])][1:]
    )
    last = max(wh_ids)
    new = [r for r in oltp if r[0] > last]
    return {
        "oltp_rows": len(oltp),
        "oltp_rowids": (min(oltp_ids), max(oltp_ids)),
        "oltp_contiguous": max(oltp_ids) - min(oltp_ids) + 1 == len(set(oltp_ids)),
        "warehouse_rows": len(wh),
        "warehouse_rowids": (min(wh_ids), last),
        "overlap_mismatches": mismatches,
        "new_rows": len(new),
        "new_quantity_sum": sum(r[3] for r in new),
        "crlf_line_endings": raw.count(b"\r\n") == raw.count(b"\n"),
        "timestamps_with_leading_space": sum(1 for r in wh if r["timestamp"].startswith(" ")),
        "price_range": (min(int(r["price"]) for r in wh), max(int(r["price"]) for r in wh)),
    }


def stage5b_facts(path):
    raw = open(path, "rb").read()
    lines = raw.decode("utf-8").split("\n")
    if lines[-1] == "":
        lines.pop()
    ips = [line.split(maxsplit=1)[0] for line in lines]
    extracted = "".join(f"{ip}\n" for ip in ips).encode()
    transformed_ips = [ip for ip in ips if ip != EXCLUDED_IP]
    transformed = "".join(f"{ip}\n" for ip in transformed_ips).encode()
    ip_re = re.compile(r"^\d{1,3}(\.\d{1,3}){3}$")
    unclosed = [i + 1 for i, line in enumerate(lines) if line.count('"') % 2 == 1]
    return {
        "log_lines": len(lines),
        "ends_with_newline": raw.endswith(b"\n"),
        "crlf": b"\r\n" in raw,
        "all_first_fields_are_ips": all(ip_re.match(ip) for ip in ips),
        "distinct_ips": len(set(ips)),
        "excluded_ip_lines": ips.count(EXCLUDED_IP),
        "extracted_bytes": len(extracted),
        "transformed_lines": len(transformed_ips),
        "transformed_bytes": len(transformed),
        "unclosed_quote_lines": unclosed,
    }


def stage6_facts(csv_path, model_path):
    raw = open(csv_path, "rb").read()
    text = raw.decode("utf-8-sig")
    rows = list(csv.reader(io.StringIO(text)))
    header, data = rows[0], rows[1:]
    terms = collections.Counter(r[3] for r in data)
    ranked = sorted(terms.items(), key=lambda kv: (-kv[1], kv[0]))
    with tarfile.open(model_path, "r:gz") as tar:
        names = tar.getnames()
        meta = json.loads(tar.extractfile("sales_prediction.model/metadata/part-00000").readline())
    return {
        "bom": raw.startswith(b"\xef\xbb\xbf"),
        "ends_with_newline": raw.endswith(b"\n"),
        "newlines": raw.count(b"\n"),
        "rows": len(data),
        "columns": header,
        "distinct_terms": len(terms),
        "gaming_laptop": terms["gaming laptop"],
        "ranked": ranked,
        "model_class": meta["class"],
        "model_spark_version": meta["sparkVersion"],
        "model_features_col": meta["paramMap"].get("featuresCol"),
        "model_label_col": meta["paramMap"].get("labelCol"),
        "model_has_data": any(n.endswith(".parquet") for n in names),
    }


# --------------------------------------------------------------------------- runner
class Report:
    def __init__(self):
        self.rows = []

    def check(self, stage, name, expected, actual):
        self.rows.append((stage, name, "PASS" if expected == actual else "FAIL", expected, actual))

    def skip(self, stage, reason):
        self.rows.append((stage, reason, "SKIP", "", ""))

    def print(self):
        width = max(len(r[1]) for r in self.rows)
        for stage, name, status, expected, actual in self.rows:
            detail = "" if status != "FAIL" else f"  expected {expected!r}, got {actual!r}"
            print(f"[{status}] {stage:<8} {name:<{width}}{detail}")
        counts = collections.Counter(r[2] for r in self.rows)
        print(f"\n{counts['PASS']} passed · {counts['FAIL']} failed · {counts['SKIP']} skipped")
        return counts["FAIL"] == 0


def fetch(name, require_network):
    """Return a local path for a source file, downloading it into .cache/ once."""
    os.makedirs(CACHE, exist_ok=True)
    path = os.path.join(CACHE, name)
    if not os.path.exists(path):
        try:
            urllib.request.urlretrieve(SOURCES[name], path)
        except Exception as exc:   # offline or blocked
            if require_network:
                raise
            print(f"note: could not download {name} ({exc.__class__.__name__}); skipping")
            return None
    return path


def run(require_network=False):
    rep = Report()

    p = fetch("oltpdata.csv", require_network)
    if p:
        f, e = stage1_facts(p), EXPECTED["stage1"]
        rep.check("stage1", "rows in oltpdata.csv", e["rows"], f["rows"])
        rep.check("stage1", "wc -l counts one fewer (no final newline)", e["newlines"], f["newlines"])
        rep.check("stage1", "no header row", False, f["has_header"])
        rep.check("stage1", "repeated customer_id values", e["repeated_customer_ids"], f["repeated_customer_ids"])
        rep.check("stage1", "distinct timestamps", e["distinct_timestamps"], f["distinct_timestamps"])
        rep.check("stage1", "quantity range", e["quantity_range"], f["quantity_range"])
    else:
        rep.skip("stage1", "oltpdata.csv not available offline")

    p = fetch("catalog.json", require_network)
    if p:
        f, e = stage2_facts(p), EXPECTED["stage2"]
        rep.check("stage2", "documents in catalog.json", e["documents"], f["documents"])
        rep.check("stage2", "wc -l counts one fewer (no final newline)", e["newlines"], f["newlines"])
        for t in ("laptop", "smart phone", "television"):
            rep.check("stage2", f"documents of type {t}", e[t], f["types"].get(t))
        rep.check("stage2", "types add up to the total", e["documents"], sum(f["types"].values()))
        rep.check("stage2", "smart phones with a 6-inch screen", e["phones_6_inch"], f["phones_6_inch"])
        rep.check("stage2", "average smart phone screen", e["avg_phone_screen"], f["avg_phone_screen"])
    else:
        rep.skip("stage2", "catalog.json not available offline")

    f, e = stage3_facts(os.path.join(DATA, "stage3")), EXPECTED["stage3"]
    rep.check("stage3", "dimension rows (date, category, country)", e["dim_rows"], f["dim_rows"])
    rep.check("stage3", "FactSales rows", e["fact_rows"], f["fact_rows"])
    rep.check("stage3", "DimCountry starts with a BOM", True, f["dimcountry_bom"])
    rep.check("stage3", "DimCountry wc -l (ends with a newline)", e["dimcountry_newlines"], f["dimcountry_newlines"])
    rep.check("stage3", "fact keys with no dimension row (orphans)", 0, f["orphan_keys"])
    rep.check("stage3", "fact rows with an empty key", 0, f["empty_keys"])
    rep.check("stage3", "SUM(amount)", e["total_amount"], f["total_amount"])
    rep.check("stage3", "yearly totals (ROLLUP subtotals)", e["yearly"], f["yearly"])
    rep.check("stage3", "yearly averages (CUBE subtotals)", e["yearly_avg"], f["yearly_avg"])
    rep.check("stage3", "overall average (CUBE grand total)", e["overall_avg"], f["overall_avg"])
    rep.check("stage3", "GROUPING SETS rows", e["grouping_sets_rows"], f["grouping_sets_rows"])
    rep.check("stage3", "ROLLUP rows", e["rollup_rows"], f["rollup_rows"])
    rep.check("stage3", "CUBE rows", e["cube_rows"], f["cube_rows"])
    rep.check("stage3", "materialized view rows (countries)", e["mqt_rows"], f["mqt_rows"])
    rep.check("stage3", "materialized view total = SUM(amount)", e["total_amount"], f["mqt_total"])
    rep.check("stage3", "Italy in the materialized view", e["italy"], f["italy"])
    rep.check("stage3", "DimDate: month and day swapped in date", e["swapped_dates"], f["swapped_dates"])
    rep.check("stage3", "DimDate: quarter-end days in the next quarter", e["wrong_quarters"], f["wrong_quarters"])

    f, e = stage4_facts(os.path.join(DATA, "stage4", "ecommerce.csv")), EXPECTED["stage4"]
    rep.check("stage4", "data rows", e["rows"], f["rows"])
    rep.check("stage4", "grand total of price", e["total_sales"], f["total_sales"])
    rep.check("stage4", "distinct rows (Looker table rows)", e["distinct_rows"], f["distinct_rows"])
    rep.check("stage4", "years in the file", e["years"], f["years"])
    rep.check("stage4", "monthly sales (line chart)", e["monthly_sales"], f["monthly_sales"])
    rep.check("stage4", "monthly sales add up", e["total_sales"], sum(f["monthly_sales"]))
    rep.check("stage4", "February days present", e["feb_days_present"], f["days_per_month"][2])
    rep.check("stage4", "February days missing", e["feb_missing_days"], f["feb_missing_days"])
    rep.check("stage4", "January sales per day", e["january_per_day"], f["per_day"][1])
    rep.check("stage4", "January is the per-day outlier", 1, max(f["per_day"], key=f["per_day"].get))
    rep.check("stage4", "category sales (pie chart)", e["category_sales"], f["category_sales"])
    rep.check("stage4", "mobile sales per quarter (bar chart)", e["mobile_quarters"], f["mobile_quarters"])
    rep.check("stage4", "mobile total", e["mobile_total"], sum(f["mobile_quarters"]))
    rep.check("stage4", "quarter consistent with month", 0, f["quarter_mismatch"])

    f = stage5a_facts(os.path.join(DATA, "stage5", "sales.sql"), os.path.join(DATA, "stage5", "sales.csv"))
    e = EXPECTED["stage5a"]
    rep.check("stage5a", "rows in the MySQL dump", e["oltp_rows"], f["oltp_rows"])
    rep.check("stage5a", "MySQL rowid range", e["oltp_rowids"], f["oltp_rowids"])
    rep.check("stage5a", "MySQL rowids have no gaps", True, f["oltp_contiguous"])
    rep.check("stage5a", "rows in the warehouse CSV", e["warehouse_rows"], f["warehouse_rows"])
    rep.check("stage5a", "warehouse rowid range", e["warehouse_rowids"], f["warehouse_rowids"])
    rep.check("stage5a", "shared rows identical in both", 0, f["overlap_mismatches"])
    rep.check("stage5a", "new rows to sync", e["new_rows"], f["new_rows"])
    rep.check("stage5a", "new rows = count difference", e["oltp_rows"] - e["warehouse_rows"], f["new_rows"])
    rep.check("stage5a", "SUM(quantity) of the new rows", e["new_quantity_sum"], f["new_quantity_sum"])
    rep.check("stage5a", "warehouse CSV uses \\r\\n line endings", True, f["crlf_line_endings"])
    rep.check("stage5a", "timestamps with a leading space", e["warehouse_rows"], f["timestamps_with_leading_space"])
    rep.check("stage5a", "price range in the CSV", e["price_range"], f["price_range"])

    f, e = stage5b_facts(os.path.join(DATA, "stage5", "accesslog.txt")), EXPECTED["stage5b"]
    rep.check("stage5b", "log lines", e["log_lines"], f["log_lines"])
    rep.check("stage5b", "log ends with \\n (wc -l is true)", True, f["ends_with_newline"])
    rep.check("stage5b", "log uses \\n, not \\r\\n", False, f["crlf"])
    rep.check("stage5b", "every first field is an IP", True, f["all_first_fields_are_ips"])
    rep.check("stage5b", "distinct IPs", e["distinct_ips"], f["distinct_ips"])
    rep.check("stage5b", "lines with 198.46.149.143", e["excluded_ip_lines"], f["excluded_ip_lines"])
    rep.check("stage5b", "extracted_data.txt bytes", e["extracted_bytes"], f["extracted_bytes"])
    rep.check("stage5b", "transformed_data.txt lines", e["transformed_lines"], f["transformed_lines"])
    rep.check("stage5b", "transformed_data.txt bytes", e["transformed_bytes"], f["transformed_bytes"])
    rep.check("stage5b", "bytes removed = 82 × 15", e["extracted_bytes"] - 82 * 15, f["transformed_bytes"])
    rep.check("stage5b", "the truncated line (unclosed quote)", [e["unclosed_quote_line"]], f["unclosed_quote_lines"])

    f = stage6_facts(os.path.join(DATA, "stage6", "searchterms.csv"), os.path.join(DATA, "stage6", "model.tar.gz"))
    e = EXPECTED["stage6"]
    rep.check("stage6", "file starts with a UTF-8 BOM", True, f["bom"])
    rep.check("stage6", "no final newline", False, f["ends_with_newline"])
    rep.check("stage6", "wc -l equals the row count (by coincidence)", e["rows"], f["newlines"])
    rep.check("stage6", "rows", e["rows"], f["rows"])
    rep.check("stage6", "columns (BOM removed)", e["columns"], f["columns"])
    rep.check("stage6", "distinct search terms", e["distinct_terms"], f["distinct_terms"])
    rep.check("stage6", "gaming laptop searches", e["gaming_laptop"], f["gaming_laptop"])
    rep.check("stage6", "top 5 search terms", e["top5"], f["ranked"][:5])
    rep.check("stage6", "6th term (no tie at the cut)", e["sixth"], f["ranked"][5])
    rep.check("stage6", "model class (the loader to use)", e["model_class"], f["model_class"])
    rep.check("stage6", "model saved with Spark", e["model_spark_version"], f["model_spark_version"])
    rep.check("stage6", "model featuresCol", "features", f["model_features_col"])
    rep.check("stage6", "model labelCol", "sales", f["model_label_col"])
    rep.check("stage6", "model archive holds its Parquet data", True, f["model_has_data"])
    return rep


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--require-network", action="store_true",
                        help="fail instead of skipping when a source cannot be downloaded")
    args = parser.parse_args()
    ok = run(args.require_network).print()
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
