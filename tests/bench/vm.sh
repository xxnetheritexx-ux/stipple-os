#!/usr/bin/bash
# Test bench only (as root, in the bench): runs a script on Bazzite's real kernel, in a virtual PC that sees the bench's files read-only.
#   vm.sh SCRIPT [disk images…]     SCRIPT runs as root; /home, /run, /tmp and /var/tmp are empty and writable. LIMIT=seconds
set -u
script=$1; shift
K=$(ls /usr/lib/modules | head -1); W=/var/bench/vm; mkdir -p $W
if [[ ! -s $W/initramfs.img || $0 -nt $W/initramfs.img ]]; then
  mkdir -p $W/files; cat > $W/files/start <<'S'
#!/bin/sh
mount -t proc proc /proc; mount -t sysfs sysfs /sys; mount -t devtmpfs dev /dev; mkdir -p /dev/pts /sysroot
modprobe 9pnet_virtio; modprobe 9p; modprobe virtio_blk 2>/dev/null
mount -t 9p -o ro,trans=virtio,version=9p2000.L,msize=512000,cache=loose root /sysroot || { echo "no root"; poweroff -f; }
for d in run tmp var/tmp home var/home mnt; do [ -d /sysroot/$d ] && mount -t tmpfs tmpfs /sysroot/$d; done
mount -t 9p -o ro,trans=virtio,version=9p2000.L,msize=512000 src /sysroot/src
mount --move /proc /sysroot/proc; mount --move /sys /sysroot/sys; mount --move /dev /sysroot/dev
exec switch_root /sysroot /usr/bin/bash /src/tests/bench/vm-inside.sh "$(sed 's/.*stipple.script=\([^ ]*\).*/\1/' /sysroot/proc/cmdline)"
S
  chmod +x $W/files/start
  # the modules it needs before it can see the real files
  dracut --force --no-hostonly --kver "$K" --no-compress -m "bash base" --drivers "9p 9pnet 9pnet_virtio netfs" --install "mount modprobe switch_root poweroff sed mkdir ls cat" --include $W/files/start /start $W/initramfs.img > $W/dracut.txt 2>&1
fi
disks=(); for d in "$@"; do disks+=(-drive "file=$d,format=raw,if=virtio,cache=unsafe,snapshot=${SNAPSHOT:-off}"); done
timeout "${LIMIT:-110}" qemu-system-x86_64 -machine q35 -cpu max -accel tcg,thread=multi -smp ${SMP:-2} -m 3072 -display none -no-reboot -nic none -serial stdio -monitor none \
  -kernel /usr/lib/modules/$K/vmlinuz -initrd $W/initramfs.img -append "console=ttyS0 rdinit=/start quiet loglevel=3 selinux=0 mitigations=off panic=-1 stipple.script=$script ${MORE:-}" \
  -virtfs local,path=/,mount_tag=root,security_model=none,readonly=on,multidevs=remap -virtfs local,path=/src,mount_tag=src,security_model=none,readonly=on,multidevs=remap "${disks[@]}" </dev/null 2>&1 | sed -u 's/\x1b\[[0-9;?]*[a-zA-Z]//g; s/\r//g'
