#!/bin/bash
# Download catalog.json and predict the answers from the raw file before importing.
set -euo pipefail

wget -O catalog.json -nc https://cf-courses-data.s3.us.cloud-object-storage.appdomain.cloud/IBM-DB0321EN-SkillsNetwork/nosql/catalog.json

wc -l catalog.json                                           # 437 → 438 documents (no newline after the last line)
grep -c '"type": "laptop"' catalog.json                      # 389
grep '"smart phone"' catalog.json | grep -c '"screen size": 6}'   # 8
