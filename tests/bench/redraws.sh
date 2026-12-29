#!/bin/bash
# How often does the desktop redraw itself while nobody does anything? Runs inside the bench, as root, with a session running: redraws.sh [SECONDS TO SETTLE]
# A clock that ticks and a cursor that blinks make about 2 or 3 in a second. Sixty means that some animation never stops.
at() { setpriv --reuid=1000 --regid=1000 --init-groups env HOME=/home/tester $(tr '\n' ' ' < /tmp/session.env) "$@"; }
pkill -x plasmashell; sleep 2
at bash -c 'WAYLAND_DISPLAY=wayland-kde WAYLAND_DEBUG=client nohup plasmashell --no-respawn >/tmp/redraws.log 2>&1 &'
sleep "${1:-40}"; before=$(stat -c %s /tmp/redraws.log); used=$(awk '{print $14 + $15}' "/proc/$(pgrep -x plasmashell)/stat"); sleep 10
tail -c +"$before" /tmp/redraws.log | grep -oE 'wl_surface[#@][0-9]+\.commit' | sort | uniq -c | awk '{printf "%s: %.1f redraws a second\n", $2, $1 / 10}'
echo "processor: $(( ($(awk '{print $14 + $15}' "/proc/$(pgrep -x plasmashell)/stat") - used) / 10 )) % of one core"
