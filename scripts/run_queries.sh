#!/bin/sh
# Run every query in queries.spl through the Splunk REST API (port 8089).
# Each "# name" line starts a query; the next non-comment line is its SPL.
# Output: results/<name>.csv
cd "$(dirname "$0")/.."
. ./.env
NAME=""
while IFS= read -r line; do
  case "$line" in
    "# "*) NAME="${line#\# }" ;;
    ""|"#"*) ;;
    *) curl -sk -u "admin:$SPLUNK_PASSWORD" https://localhost:8089/services/search/jobs/export \
         --data-urlencode "search=$line" -d output_mode=csv \
         -d earliest_time="${EARLIEST:--30d}" -d latest_time=now > "results/$NAME.csv"
       echo "== $NAME ($(($(wc -l < "results/$NAME.csv") - 1)) rows)"
       head -6 "results/$NAME.csv" ;;
  esac
done < queries.spl
