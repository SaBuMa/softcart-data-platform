#!/bin/bash
# datadump.sh: export every row of sales.sales_data to sales_data.sql
# Credentials come from ~/.my.cnf (created once, chmod 600), never from this file.
#   [client]
#   user=<user>
#   password=<password>

set -euo pipefail                    # stop on any error, unset variable, or failed pipe

OUTPUT="sales_data.sql"
TMP="${OUTPUT}.tmp"

mysqldump sales sales_data > "$TMP"  # no -u/-p: read from ~/.my.cnf
mv "$TMP" "$OUTPUT"                  # only replace the old file when the dump succeeded

echo "Exported sales.sales_data to $OUTPUT"
