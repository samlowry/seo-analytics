#!/bin/bash
# Прогон очереди «Проверка кросса» из страны каждой строки: выход Протона переключается
# (geo-browser <страна>, прокси mihomo 127.0.0.1:7892), проверяется IP, затем идут
# cross-check.mjs (осмотр, две личины) и cross-check-click.mjs (нажатие кнопок).
#   tools/cross-check-geo.sh PL:PL CZ:CZ Argentina:AR …   (метка GEO в файле : код страны Протона)
set -u
Q=brand-protection/2026-12-23-cross-check/queue.tsv
BASE=brand-protection/2026-12-23-cross-check/geo
export PROXY=http://127.0.0.1:7892
for pair in "$@"; do
  label=${pair%%:*}; cc=${pair##*:}
  geo-browser "$cc" >/dev/null 2>&1
  ip=""; for i in 1 2 3 4; do ip=$(curl -s -m 15 -x $PROXY 'http://ip-api.com/line?fields=countryCode,query' | tr '\n' ' '); [ -n "$ip" ] && break; sleep 3; done
  echo "=== $label через $cc: $ip"
  case "$ip" in "$cc "*) ;; *) echo "!!! выход не в $cc — пропуск"; continue;; esac
  out=$BASE/$cc; mkdir -p $out; echo "$ip" > $out/exit-ip.txt
  OUT=$out GEO="$label" node tools/cross-check.mjs $Q 2>&1 | grep -v '^→'
  urls=$(awk -F'\t' -v g="$label" 'tolower($1)==tolower(g) && $3 ~ /^https?:/ {print $3}' $Q | sort -u)
  [ "$cc" = AR ] && urls="$urls https://mostbetmx.casino/"
  OUT=$out node tools/cross-check-click.mjs $urls > $out/clicks.log 2>&1
done
