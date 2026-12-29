#!/bin/bash
# Pretend network cards, Bluetooth and power profiles for the test desktop, made with python-dbusmock (unpacked in /var/bench/mock). Test bench only.
[[ -d /var/bench/mock/dbusmock ]] || exit 0
export PYTHONPATH=/var/bench/mock
pkill -f 'm dbusmock --system'
for what in networkmanager bluez5 upower_power_profiles_daemon; do setsid nohup python3 -m dbusmock --system --template $what >/tmp/mock-$what.log 2>&1 & done
timeout 15 python3 /src/tests/bench/services.py > /tmp/mock.log 2>&1
