#!/usr/bin/bash
# Test only (as root, on the machine that runs docker): the finished system, as it comes out of the build, on a virtual PC with a screen.
# It needs no disk: it reads the image's files where they are, and what it writes stays in its memory. Different from a real PC: no SELinux, no ostree.
#   live.sh start IMAGE [WIDTH HEIGHT]     afterwards: docker exec bench python3 /src/tests/bench/live.py …
#   live.sh stop
set -eu
place() { echo "/var/lib/docker/rootfs/overlayfs/$(docker inspect -f '{{.Id}}' "$1")"; }
stop() { [[ -s /run/stipple-live.pid ]] && kill "$(cat /run/stipple-live.pid)" 2>/dev/null || true; rm -f /run/stipple-live.pid; docker rm -f stipple-live >/dev/null 2>&1; true; }
[[ $1 == stop ]] && { stop; exit; }
stop; IMAGE=$2; W=${3:-1600}; H=${4:-900}
docker run -d --name stipple-live --network none --entrypoint sleep "$IMAGE" infinity >/dev/null
docker exec -i bench bash -s "$W" "$H" <<'S'
set -eu
cd /var/bench; mkdir -p live; cd live; rm -f q shell shell.txt; [[ -d small ]] && rm -r small
mkdir -p small/{bin,lib64,proc,sys,dev,lower,rw,root,m}
K=$(ls /usr/lib/modules | head -1)
for b in bash mount switch_root insmod mkdir chroot cat sed; do cp -L "$(command -v $b)" small/bin/; ldd "$(command -v $b)" | grep -o '/[^ ]*' | while read -r l; do cp -Lu "$l" small/lib64/; done; done
for m in fs/netfs/netfs net/9p/9pnet net/9p/9pnet_virtio fs/9p/9p fs/overlayfs/overlay; do cp /usr/lib/modules/$K/kernel/$m.ko small/m/ 2>/dev/null || zstd -qdf /usr/lib/modules/$K/kernel/$m.ko.zst -o small/m/$(basename $m).ko 2>/dev/null || xz -dc /usr/lib/modules/$K/kernel/$m.ko.xz > small/m/$(basename $m).ko; done
cat > small/init <<'I'
#!/bin/bash
export PATH=/bin
mount -t proc proc /proc; mount -t sysfs sysfs /sys; mount -t devtmpfs dev /dev
for m in netfs 9pnet 9pnet_virtio 9p overlay; do insmod /m/$m.ko; done
mount -t 9p -o ro,trans=virtio,version=9p2000.L,msize=1048576,cache=loose root /lower || exec bash
mount -t tmpfs -o size=2g tmpfs /rw; mkdir /rw/u /rw/w
mount -t overlay -o lowerdir=/lower,upperdir=/rw/u,workdir=/rw/w overlay /root
mount --move /proc /root/proc; mount --move /sys /root/sys; mount --move /dev /root/dev
chroot /root /usr/bin/bash -c '
  : > /etc/machine-id; rm -f /.dockerenv /etc/hostname /etc/hosts /etc/resolv.conf
  systemd-tmpfiles --create --prefix=/var/home --prefix=/var/roothome >/dev/null 2>&1; mkdir -p /var/home
  useradd -m -G wheel -c Alex alex; usermod -p "$(openssl passwd -6 x)" alex; echo "LANG=en_US.UTF-8" > /etc/locale.conf'
mount -o bind /root/usr /root/usr; mount -o remount,ro,bind /root/usr
exec switch_root /root /usr/lib/systemd/systemd
I
chmod +x small/init; (cd small && find . | cpio -o -H newc --quiet) > small.img; ls -la small.img
echo "$1 $2" > size; cp /usr/lib/modules/$K/vmlinuz .; echo "$K"
S
LIVE=$(place stipple-live) BENCH=$(place bench) unshare -m --propagation private bash -c '
  mkdir -p $BENCH/var/bench/live/system; mount --bind $LIVE $BENCH/var/bench/live/system; mount --bind /dev $BENCH/dev; mount --bind /proc $BENCH/proc
  read -r W H < $BENCH/var/bench/live/size
  exec chroot $BENCH bash -c "cd /var/bench/live; echo \$\$ > pid; exec qemu-system-x86_64 -machine q35 -cpu max -accel tcg,thread=multi,tb-size=1024 -smp 4 -m ${MEMORY:-4096} -display none -no-reboot -nic none \
    -device VGA,edid=on,vgamem_mb=64,xres=$W,yres=$H -device qemu-xhci -device usb-kbd -device usb-tablet -audiodev none,id=a -device intel-hda -device hda-duplex,audiodev=a \
    -chardev socket,id=s,path=shell,server=on,wait=off,logfile=shell.txt -serial chardev:s -qmp unix:q,server=on,wait=off \
    -kernel vmlinuz -initrd small.img -append \"quiet rhgb rdinit=/init selinux=0 mitigations=off nowatchdog systemd.debug_shell=ttyS0 systemd.default_timeout_start_sec=900 systemd.default_device_timeout_sec=900 ${MORE:-}\" \
    -virtfs local,path=system,mount_tag=root,security_model=none,readonly=on,multidevs=remap"' > /tmp/stipple-live.txt 2>&1 &
echo $! > /run/stipple-live.pid; sleep 3; kill -0 "$(cat /run/stipple-live.pid)" || { cat /tmp/stipple-live.txt; exit 1; }
echo running
