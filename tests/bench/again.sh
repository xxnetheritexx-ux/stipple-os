#!/bin/bash
# sync, restart the session fresh, take a picture: again.sh NAME [W H]
cd "$(dirname "$0")" || exit 1
./sync.sh; SETTLE=${SETTLE:-8} ./start.sh "${2:-1920}" "${3:-1080}" fresh; ./b.sh shot "/shots/$1.png"
docker exec bench bash -c 'grep -E "stipple|TypeError|ReferenceError|is not" /tmp/plasmashell.log | sort | uniq -c | sort -rn | head -30 | cut -c1-240'
