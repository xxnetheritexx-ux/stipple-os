#!/bin/bash
# Test bench only: linux.sh [appimage gui archive deb rpm], or TOOL=commands linux.sh quick ubuntu.   The parts run side by side. Containers need cgroup2 in the bench.
docker exec bench bash -c 'stat -fc %T /sys/fs/cgroup | grep -q cgroup2 || mount -t cgroup2 none /sys/fs/cgroup; chmod 666 /dev/fuse; mkdir -p /etc/containers/containers.conf.d; printf "[containers]\nlog_driver=\"k8s-file\"\n[engine]\nevents_logger=\"file\"\n" > /etc/containers/containers.conf.d/bench.conf; mkdir -p /run/user/1000; chown tester: /run/user/1000; [[ -f /etc/sudoers.d/tester ]] || echo "tester ALL=(ALL) NOPASSWD: ALL" > /etc/sudoers.d/tester'
for part in ${@:-appimage gui archive deb}; do
  (timeout "${LIMIT:-110}" docker exec -e HTTPS_PROXY -e NO_PROXY bench setpriv --reuid=1000 --regid=1000 --init-groups env HOME=/home/tester USER=tester XDG_RUNTIME_DIR=/run/user/1000 DBUS_SESSION_BUS_ADDRESS=disabled: python3 /src/tests/bench/${TOOL:-linux}.py $part 2>&1 | sed "s/^/$part: /") &
done; wait
