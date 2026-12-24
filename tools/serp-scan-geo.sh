#!/bin/bash
# Кандидаты из выдачи — тем же конвейером, что срезы 2026-09-28 / 2026-11-20, из страны гео, через второй выход
# Протона (geo2, http://127.0.0.1:7893). Инструменты сканера берутся из рабочей копии ветки, где они живут (TOOLS).
#   tools/serp-scan-geo.sh KZ PK AR
set -u
S=brand-protection/2026-12-24-serp-violators
TOOLS=${TOOLS:-$HOME/Developer/seo-analytics@takedown-2026-12-24/tools}
PORT=${PORT:-7893}; SW=${SW:-geo2}   # PORT=7892 SW=geo-browser — первый выход
P=socks5://127.0.0.1:$PORT
U="uv run -q --with aiohttp --with aiohttp-socks --with selectolax<1"
UB="uv run -q --with camoufox[geoip] --with aiohttp --with aiohttp-socks --with selectolax<1"
STEPS=${STEPS:-http browser mbpages report}
for cc in "$@"; do
  $SW "$cc" >/dev/null
  ip=""; for i in 1 2 3 4 5 6; do ip=$(curl -s -m 15 -x socks5h://127.0.0.1:$PORT 'http://ip-api.com/line?fields=countryCode,query' | tr '\n' ' '); case "$ip" in "$cc "*) break;; esac; sleep 3; done
  echo "=== $cc: $ip"; case "$ip" in "$cc "*) ;; *) echo "!!! выход не в $cc — пропуск"; continue;; esac
  R=$S/$cc; echo "$ip" > $R/exit-ip.txt
  [[ " $STEPS " == *" http "* ]] && $U python $TOOLS/brand-scan.py $R/queue.csv $R/brand-scan --mode http --save-html --proxy $P 2>&1 | tail -1
  [[ " $STEPS " == *" browser "* ]] && $UB python $TOOLS/brand-scan.py $R/queue.csv $R/brand-scan --mode browser --save-html --proxy $P --concurrency 3 2>&1 | tail -1
  [[ " $STEPS " == *" mbpages "* ]] && $UB python $TOOLS/brand-scan.py $R/brand-scan/mbpages-queue.csv $R/brand-scan --mode mbpages --save-html --proxy $P 2>&1 | tail -1
  $U python $TOOLS/brand-scan-report.py $R/brand-scan 2>&1 | tail -1
  uv run -q --with aiohttp --with 'selectolax<1' python $TOOLS/brand-site-features.py $R/brand-scan 2>&1 | tail -1
  uv run -q --with aiohttp --with 'selectolax<1' python $TOOLS/brand-classify.py $R 2>&1 | tail -3
done
