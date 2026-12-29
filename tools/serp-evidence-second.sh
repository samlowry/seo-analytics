#!/bin/bash
# Ждёт конца первой съёмки по её журналу и доснимает планы, добавленные позже.  bash tools/serp-evidence-second.sh <папка>
until tail -1 "$1/evidence/run.log" | grep -q 'все страны сняты'; do sleep 10; done
exec caffeinate -i python3 tools/serp-evidence-run.py "$1" --concurrency 6
