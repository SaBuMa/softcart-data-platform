#!/bin/bash
# inspect_oltpdata.sh: look at the CSV before writing any SQL.
set -euo pipefail
F="${1:-oltpdata.csv}"

head -3 "$F"                                            # no header row
wc -l "$F"                                              # 2604: the last line has no trailing newline
tail -c 1 "$F" | od -c                                  # confirms the missing final \n
cut -d, -f2 "$F" | sort | uniq -d | wc -l               # 87 repeated customer_id values
