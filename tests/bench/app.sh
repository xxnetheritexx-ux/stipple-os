#!/bin/bash
# From the host: app.sh PICTURE COMMAND...   copies the project over, starts one of our apps in the running session, takes a picture, shows its errors
cd "$(dirname "$0")" || exit 1
name=$1; shift
docker exec bench bash -c 'cp -rT /src/system_files / && find /usr/lib/stipple -name __pycache__ -prune -exec rm -rf {} +; rm -rf /home/tester/.cache/{qmlcache,os.stipple*}'
[[ -n $CLOSE ]] && docker exec bench bash -c 'pkill -u tester -f "^/usr/bin/python3 -I /usr/s?bin/stipple" ; true'
printf '%q ' "$@" > /tmp/cmd; docker cp -q /tmp/cmd bench:/tmp/cmd
docker exec -d bench bash -c 'bash /src/tests/bench/run.sh bash /tmp/cmd > /tmp/app.log 2>&1'
sleep "${WAIT:-3}"; ./b.sh shot "/shots/$name.png"; docker exec bench bash -c 'grep -vE "^$|propagat|Vulkan|libEGL|MESA" /tmp/app.log | sort | uniq -c | head -20 | cut -c1-300'
