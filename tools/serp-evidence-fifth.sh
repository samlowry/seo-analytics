#!/bin/bash
# После четвёртой съёмки: сайты, у которых ссылка довела до казино, а кадр или запись не удались.
D="$1"; L="$D/evidence/run.log"
until [ "$(grep -c 'все страны сняты' "$L")" -ge 4 ]; do sleep 10; done
python3 tools/serp-evidence-plans.py "$D" judge/verdicts-1.json judge/verdicts-2.json || exit 1
python3 tools/serp-evidence-redo.py "$D" --only sites.google.com topuaecasinos.com jpost.kz gipsyteam.ru mostbetmirror.org metaratings.by bolavip.com__2 || exit 1
exec caffeinate -i python3 tools/serp-evidence-run.py "$D" --concurrency 3
