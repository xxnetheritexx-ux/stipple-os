#!/bin/bash
# Test bench only: draw several app windows at the same time, without a desktop.
#   gallery.sh NAME…      pictures land in /shots/g-NAME.png
for n in "$@"; do
  (timeout "${LIMIT:-25}" docker exec -u tester -e HOME=/home/tester -e STIPPLE_AFTER="${STIPPLE_AFTER:-1600}" bench bash -c "export XDG_RUNTIME_DIR=/tmp/gal-$n; mkdir -p -m 700 \$XDG_RUNTIME_DIR; rm -f /shots/g-$n.png; timeout $((${LIMIT:-25} - 3)) python3 /src/tests/bench/gallery.py $n > /tmp/gal-$n.txt 2>&1; grep -vE 'kf.icon|propagat|^\$' /tmp/gal-$n.txt | sort | uniq -c | head -${LINES_MAX:-6} | sed 's/^/$n: /'; [[ -f /shots/g-$n.png ]] || echo '$n: NO PICTURE'") &
done
wait
