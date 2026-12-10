#!/bin/bash
# Import catalog.json into catalog.electronics.
# --drop makes the import idempotent: a second run still gives 438, not 876.
# Host and user come from the environment; the password is prompted, never typed here.
set -euo pipefail

: "${MONGO_HOST:?set MONGO_HOST to the server IP shown by db.getMongo() in mongosh}"
MONGO_USER="${MONGO_USER:-root}"

mongoimport --host "$MONGO_HOST" --port 27017 \
  -u "$MONGO_USER" --authenticationDatabase admin \
  --db catalog --collection electronics --drop --file catalog.json
