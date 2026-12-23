#!/bin/bash
# Адреса — каждый из своей страны: выход Протона переключается (geo-browser), IP проверяется,
# затем внешние ссылки страницы (curl через прокси) и нажатие кнопок (cross-check-click.mjs).
#   tools/cross-check-urls-geo.sh <папка> "PT https://a/ https://b/" "IN https://c/" …
set -u
BASE=$1; shift
export PROXY=http://127.0.0.1:7892
UA='Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/142.0.0.0 Safari/537.36'
for spec in "$@"; do
  cc=${spec%% *}; urls=${spec#* }
  geo-browser "$cc" >/dev/null 2>&1
  ip=""; for i in 1 2 3 4 5; do ip=$(curl -s -m 15 -x $PROXY 'http://ip-api.com/line?fields=countryCode,query' | tr '\n' ' '); case "$ip" in "$cc "*) break;; esac; sleep 3; done
  echo "=== $cc: $ip"
  case "$ip" in "$cc "*) ;; *) echo "!!! выход не в $cc — пропуск"; continue;; esac
  out=$BASE/$cc; mkdir -p $out; echo "$ip" > $out/exit-ip.txt
  for u in $urls; do
    curl -sL -m 30 -x $PROXY -A "$UA" -e https://www.google.com/ -o $out/page.tmp -w "$u → %{http_code} %{url_effective}\n" "$u"
    h=$(sed -n 's/.* \(https\?:\/\/[^/]*\).*/\1/p' <<<"$(tail -0 /dev/null)")
    grep -oE 'href="https?://[^"/]+' $out/page.tmp | sed -E 's#href="https?://##' | sort | uniq -c | sort -rn | head -12 | sed 's/^/    /'
    echo "    mostbet: $(grep -oiE 'm[o0]st[ _-]?bet' $out/page.tmp | wc -l | tr -d ' ')"
  done > $out/links.txt 2>&1
  cat $out/links.txt
  OUT=$out node tools/cross-check-click.mjs $urls > $out/clicks.log 2>&1
  python3 -c "
import json,sys
for r in json.load(open('$out/clicks.json')):
  print(' ',r['url'],'→',r['landed'])
  for c in r['clicks']: print('     [%s] → %s'%(c['text'][:30], (c['popup'] or [c['finalSame']])[-1][:110]))
"
  rm -f $out/page.tmp
done
