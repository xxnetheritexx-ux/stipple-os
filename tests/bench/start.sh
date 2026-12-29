#!/bin/bash
# From the host: start.sh W H [fresh]  -- returns as soon as the desktop is up
docker exec -d -e BENCH_SCALE bench bash -c "bash /src/tests/bench/session.sh $* >/tmp/s.out 2>&1"
for _ in $(seq 40); do sleep 0.5; docker exec bench pgrep -x plasmashell >/dev/null && break; done; sleep "${SETTLE:-6}"
