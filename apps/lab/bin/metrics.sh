#!/bin/sh
# Emits one key=value line per run. Splunk runs this on the cron schedule in inputs.conf.
TS=$(date -u +%Y-%m-%dT%H:%M:%S.000)
LOAD=$(cut -d' ' -f1 /proc/loadavg)
MEMFREE_KB=$(awk '/MemAvailable/{print $2}' /proc/meminfo)
DISK_PCT=$(df -P /opt/splunk/var | awk 'NR==2{gsub("%","",$5); print $5}')
echo "ts=$TS host=$(hostname) source=cron_script load1=$LOAD mem_available_kb=$MEMFREE_KB disk_used_pct=$DISK_PCT"
