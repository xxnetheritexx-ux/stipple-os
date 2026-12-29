#!/bin/bash
# From the host: windows.sh [install box both msi]   each part runs by itself, side by side, with its own data folder
for p in ${@:-install box both msi}; do
  (timeout 58 docker exec bench bash /src/tests/bench/run.sh env XDG_DATA_HOME=/home/tester/data-$p XDG_RUNTIME_DIR=/tmp/run-$p HOME=/home/tester bash -c '
    mkdir -p -m 700 $XDG_RUNTIME_DIR; mkdir -p $XDG_DATA_HOME/Steam/compatibilitytools.d
    ln -sfn /var/bench/ge/GE-Proton11-20-x86_64 $XDG_DATA_HOME/Steam/compatibilitytools.d/; cp -a /home/tester/.local/share/umu $XDG_DATA_HOME/
    python3 /src/tests/bench/windows.py '$p'; echo "exit $?"; rm -rf $XDG_DATA_HOME' > /tmp/bench-$p.log 2>&1) &
done; wait
for p in ${@:-install box both msi}; do echo "=== $p"; cut -c1-600 /tmp/bench-$p.log | tail -25; done
