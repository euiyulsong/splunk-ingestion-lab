#!/bin/sh
# Real-time push via HTTP Event Collector (port 8088). Token is read from .env
cd "$(dirname "$0")/.."
. ./.env
for i in 1 2 3; do
  curl -sk https://localhost:8088/services/collector/event \
    -H "Authorization: Splunk $SPLUNK_HEC_TOKEN" \
    -d "{\"index\":\"lab\",\"sourcetype\":\"lab:hec\",\"event\":{\"msg\":\"hec test $i\",\"via\":\"HEC\"}}"
  echo
done
