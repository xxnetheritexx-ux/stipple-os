#!/bin/bash
# From the host: b.sh <bench.py arguments>
timeout 45 docker exec bench /src/tests/bench/run.sh /src/tests/bench/bench.py "$@"
