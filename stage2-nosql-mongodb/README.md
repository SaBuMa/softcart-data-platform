# Stage 2 · Product catalog in MongoDB

SoftCart's catalog loaded into MongoDB (database `catalog`, collection `electronics`), indexed, queried and exported to CSV. The catalog suits a document store: a laptop has `ram` and `hard disk`, while phones and televisions do not, and each document carries only the fields it needs.

| Check | Result |
|---|---|
| Documents in `catalog.json` | 438 (`wc -l` says 437: no newline after the last line) |
| Imported (tool and `countDocuments`) | 438 and 438 |
| Re-import with `--drop` | 438 again (idempotent) |
| Counts by type | laptop 389 + television 25 + smart phone 24 = 438 |
| Smart phones with a 6-inch screen | 8 |
| Average smart phone screen size | 6 |
| Documents examined for televisions with index `type_1` | 25 instead of 438 |
| `electronics.csv` | 438 records, 439 lines (header + 438) |

Every count was predicted from the raw file with `grep` first, then confirmed in MongoDB.

**Files:** [`scripts/01_download_and_inspect.sh`](scripts/01_download_and_inspect.sh) · [`02_import.sh`](scripts/02_import.sh) · [`03_queries.js`](scripts/03_queries.js) · [`04_export.sh`](scripts/04_export.sh)

## Import

```bash
mongoimport --host "$MONGO_HOST" --port 27017 -u root --authenticationDatabase admin \
  --db catalog --collection electronics --drop --file catalog.json
```

- **`connection refused` means a wrong address, not a wrong password.** Without `--host` the tools try `localhost`. `db.getMongo()` in `mongosh` shows the real one.
- **Leave out `-p` to be prompted:** the password never appears in a command or a script.
- **`--drop` makes the import idempotent**, like `WRITE_TRUNCATE` for a full snapshot.
- **`--mode upsert --upsertFields type` would destroy the data:** with only 3 types, the 389 laptops would collapse into 1. An upsert key must be unique per document.

## Index: read the work done, not the milliseconds

| Query | Plan | Docs examined | Returned | Saved |
|---|---|---|---|---|
| `type: "laptop"` | IXSCAN → FETCH | 389 | 389 | 11% |
| `type: "television"` | IXSCAN → FETCH | 25 | 25 | 94% |
| `type: "smart phone", "screen size": 6` | IXSCAN → FETCH + filter | 24 | 8 | 94% |

**Selectivity decides the payoff:** laptops are 89% of the collection, so the index barely helps; televisions are 6%.

## Queries

```javascript
db.electronics.countDocuments({ type: "laptop" })                              // 389
db.electronics.countDocuments({ type: "smart phone", "screen size": 6 })       // 8 (two fields = implicit AND)
db.electronics.aggregate([
  { $match: { type: "smart phone" } },
  { $group: { _id: "$type", average_size: { $avg: "$screen size" } } }
])                                                                              // 6
```

- **`"screen size"` has a space:** unquoted, it is a JavaScript syntax error from the `mongosh` parser.
- **`countDocuments` takes one filter; `aggregate` takes a list of stages.**
- **Silent no-ops hide bugs:** a leftover `$sort` on a field that did not exist raised no error.

## Export

```bash
mongoexport ... --type=csv --fields _id,type,model --out electronics.csv     # no spaces inside --fields
cut -d, -f2 electronics.csv | sort | uniq -c                                 # 389 · 24 · 25 = MongoDB
```

- **Bash splits arguments at spaces:** `--fields _id, type, model` gave `--fields` only `_id,`.
- **An `ObjectId` has a timestamp inside:** the first 4 bytes of the exported `_id`s decode to the second import's time, proving `--drop` replaced every document.
- **An editor's autosave added a line to the CSV** (390 laptops): verify exports with read-only tools (`head`, `wc`, `cut`).

## What I'd improve

Rename fields at ingestion (`screen_size`), store units as numbers, a real unique key for upserts, a `$jsonSchema` validator, and a least-privilege user. Details: [docs/improvements.md](../docs/improvements.md#stage-2--nosql-mongodb).
