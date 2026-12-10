"""The independent validation must pass, and its parsers must read each source format correctly."""
import json

import validate


def test_every_check_passes():
    report = validate.run(require_network=False)
    failed = [r for r in report.rows if r[2] == "FAIL"]
    assert not failed, failed
    assert sum(1 for r in report.rows if r[2] == "PASS") >= 45


def test_stage1_parser_on_a_sample(tmp_path):
    # oltpdata.csv format: no header, no newline after the last line
    sample = "6739,76305,30,1,2020-09-05 13:23:15\n2510,32116,10,5,2020-09-05 13:23:16\n6739,76305,30,2,2020-09-05 13:23:17"
    path = tmp_path / "oltpdata.csv"
    path.write_text(sample)
    facts = validate.stage1_facts(str(path))
    assert facts["rows"] == 3
    assert facts["newlines"] == 2              # wc -l would say 2 for 3 rows
    assert facts["has_header"] is False
    assert facts["repeated_customer_ids"] == 1
    assert facts["quantity_range"] == (1, 5)


def test_stage2_parser_on_a_sample(tmp_path):
    docs = [
        {"type": "laptop", "model": "a1", "ram": "8GB", "screen size": 15.6},
        {"type": "smart phone", "model": "p1", "screen size": 6},
        {"type": "smart phone", "model": "p2", "screen size": 5.5},
        {"type": "smart phone", "model": "p3", "screen size": 6.5},
    ]
    path = tmp_path / "catalog.json"
    path.write_text("\n".join(json.dumps(d) for d in docs))
    facts = validate.stage2_facts(str(path))
    assert facts["documents"] == 4
    assert facts["newlines"] == 3
    assert facts["types"] == {"laptop": 1, "smart phone": 3}
    assert facts["phones_6_inch"] == 1
    assert facts["avg_phone_screen"] == 6        # 6 and 6.0 compare equal, as in MongoDB


def test_expected_numbers_are_internally_consistent():
    e = validate.EXPECTED
    assert sum(e["stage3"]["yearly"].values()) == e["stage3"]["total_amount"]
    assert e["stage3"]["grouping_sets_rows"] == 56 * 5 + 56 + 5 + 1
    assert e["stage3"]["cube_rows"] == e["stage3"]["rollup_rows"] + 56
    assert sum(e["stage4"]["monthly_sales"]) == e["stage4"]["total_sales"]
    assert sum(e["stage4"]["category_sales"].values()) == e["stage4"]["total_sales"]
    assert sum(e["stage4"]["mobile_quarters"]) == e["stage4"]["mobile_total"]
    assert e["stage5a"]["oltp_rows"] - e["stage5a"]["warehouse_rows"] == e["stage5a"]["new_rows"]
    lo, hi = e["stage5a"]["oltp_rowids"]
    assert hi - lo + 1 == e["stage5a"]["oltp_rows"]          # the key has no gaps
    assert e["stage5b"]["log_lines"] - e["stage5b"]["excluded_ip_lines"] == e["stage5b"]["transformed_lines"]
    assert e["stage5b"]["extracted_bytes"] - 82 * len("198.46.149.143\n") == e["stage5b"]["transformed_bytes"]
