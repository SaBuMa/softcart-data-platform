#!/bin/bash
# Export _id, type and model to electronics.csv, then verify with read-only tools.
set -euo pipefail

: "${MONGO_HOST:?set MONGO_HOST to the server IP}"
MONGO_USER="${MONGO_USER:-root}"

mongoexport --host "$MONGO_HOST" --port 27017 \
  -u "$MONGO_USER" --authenticationDatabase admin \
  --db catalog --collection electronics \
  --type=csv --fields _id,type,model --out electronics.csv   # no spaces inside --fields

head -3 electronics.csv
wc -l electronics.csv                                 # 439 = header + 438
cut -d, -f2 electronics.csv | sort | uniq -c          # 389 laptop · 24 smart phone · 25 television
