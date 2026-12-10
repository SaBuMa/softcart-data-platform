#!/bin/bash
# verify_restore.sh: prove the backup is complete with a round trip.
# A backup is only proven by a restore.
set -euo pipefail

DUMP="${1:-sales_data.sql}"
EXPECTED="${2:-2605}"
SCRATCH="sales_restore_test"

mysql -e "CREATE DATABASE IF NOT EXISTS ${SCRATCH};"
mysql "${SCRATCH}" < "${DUMP}"
RESTORED=$(mysql -N -e "SELECT COUNT(*) FROM ${SCRATCH}.sales_data;")
mysql -e "DROP DATABASE ${SCRATCH};"        # clean up

# Count rows inside the dump without restoring: extended INSERTs pack many rows per line
INSIDE=$(( $(grep -o "),(" "${DUMP}" | wc -l) + 1 ))

echo "rows in dump: ${INSIDE} · rows restored: ${RESTORED} · expected: ${EXPECTED}"
[ "${RESTORED}" -eq "${EXPECTED}" ] || { echo "MISMATCH"; exit 1; }
echo "Round trip OK"
