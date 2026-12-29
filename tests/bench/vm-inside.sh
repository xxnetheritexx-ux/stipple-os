#!/usr/bin/bash
# Test bench only: the first program inside vm.sh's virtual PC.
export PATH=/usr/bin:/usr/sbin HOME=/root LC_ALL=C.UTF-8 PYTHONDONTWRITEBYTECODE=1
mkdir -p /run/lock /dev/shm; mount -t tmpfs tmpfs /dev/shm; /usr/lib/systemd/systemd-udevd --daemon 2>/dev/null; udevadm trigger --action=add --subsystem-match=block --settle; for d in /sys/class/block/vd*; do udevadm wait --timeout=20 --settle /dev/${d##*/}; done
echo "=== kernel $(uname -r)"; bash "$1"; echo "=== code $?"
sync; umount -a -r 2>/dev/null; echo b > /proc/sysrq-trigger
