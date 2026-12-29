#!/bin/bash
# Ждёт конца второй съёмки (второе «все страны сняты» в журнале), снимает промахи с учёта и гонит их заново.
# mostbetuztop.com: первый заход кончился на lkpt.ru под маркой Mostbet, нужен клик по кнопке.
L="$1/evidence/run.log"
until [ "$(grep -c 'все страны сняты' "$L")" -ge 2 ]; do sleep 10; done
python3 tools/serp-evidence-redo.py "$1" topuaecasinos.com strategya.com vprognoze.by mostbetuztop.com || exit 1
exec caffeinate -i python3 tools/serp-evidence-run.py "$1" --concurrency 5
