#!/bin/bash
# Ждёт конца разведки по журналу (две страны KZ и IN), потом снимает ролики.  bash tools/serp-evidence-after-chain.sh <папка>
until tail -1 "$1/chain-run.log" | grep -q 'все страны пройдены'; do sleep 10; done
exec caffeinate -i python3 tools/serp-evidence-run.py "$1" --concurrency 6
