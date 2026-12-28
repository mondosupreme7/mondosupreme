#!/bin/bash
cd /workspace/strategy-scout-research/screens/vq
mkdir -p sa
UA='Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36'
t="$1"; s=$(echo "$t" | tr 'A-Z-' 'a-z.')
fetch() { if [ -s "sa/${t}_$2.html" ] && [ $(stat -c %s "sa/${t}_$2.html") -gt 20000 ]; then return; fi; curl -sL -A "$UA" -o "sa/${t}_$2.html" "https://stockanalysis.com/stocks/$s/$1"; sleep 0.3; }
fetch "financials/?p=quarterly" incq
fetch "financials/cash-flow-statement/?p=quarterly" cfq
fetch "statistics/" stats
fetch "" ov
