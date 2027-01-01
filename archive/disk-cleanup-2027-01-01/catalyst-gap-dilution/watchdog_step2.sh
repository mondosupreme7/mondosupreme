#!/usr/bin/env bash
set -u
cd /workspace/catalyst-gap-dilution
set -a; . /home/box/secrets/alpaca.env; set +a
while true; do
  python3 -u /workspace/catalyst-gap-dilution/step2_dev_sip_quotes_and_screen.py >> /workspace/catalyst-gap-dilution/logs/step2.log 2>&1
  rc=$?
  if [ "$rc" -eq 0 ]; then
    echo "[$(date)] step2 exited 0, done." >> /workspace/catalyst-gap-dilution/logs/watchdog.log
    break
  fi
  echo "[$(date)] step2 exited $rc, restarting in 10s..." >> /workspace/catalyst-gap-dilution/logs/watchdog.log
  sleep 10
done
