#!/bin/bash
# После третьей съёмки: сайты из другой страны (RU) и через промежуточный сайт.
L="$1/evidence/run.log"
until [ "$(grep -c 'все страны сняты' "$L")" -ge 3 ]; do sleep 10; done
python3 tools/serp-evidence-redo.py "$1" --only itp-forum.ru xn--80aakddprjetwc0akm.xn--p1ai szabadpecs.hu possible11.com passalacte.com betonmobile.ru bettingsitebangladesh.com influencesbeauty.fr || exit 1
exec caffeinate -i python3 tools/serp-evidence-run.py "$1" --concurrency 5
