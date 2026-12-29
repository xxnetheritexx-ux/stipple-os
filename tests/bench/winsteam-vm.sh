# Test bench only: runs inside vm.sh. The first disk is the Windows PC, the second is /home.
what=$(sed 's/.*stipple.what=\([a-z]*\).*/\1/' /proc/cmdline)
mount -o noatime,compress=zstd:1 /dev/vdb /home || exit 1
mkdir -p /home/tester /home/other /run/standin /run/user/1000; chown 1000:1000 /home/tester /run/user/1000; chmod 700 /home/tester
{ cat /etc/passwd; echo 'other:x:1001:1001::/home/other:/bin/bash'; } > /run/passwd; mount --bind /run/passwd /etc/passwd
sed 's/^wheel:.*/wheel:x:10:tester/' /etc/group > /run/group; echo 'other:x:1001:' >> /run/group; mount --bind /run/group /etc/group
cp /src/tests/bench/pkexec-stand-in /run/standin/pkexec; chmod 755 /run/standin/pkexec; /run/standin/pkexec serve & sleep 2
mkdir -p /run/media; blockdev --getro /dev/vda1
if [[ $what == dirty ]]; then   # Windows (well, somebody) crashes while writing: the disk stays open
  modprobe ntfs3; mkdir /run/w; mount -t ntfs3 -o rw /dev/vda1 /run/w || exit 1; for i in $(seq 400); do head -c 20000 /dev/urandom > /run/w/file$i; done; sync -f /run/w; for i in $(seq 200); do head -c 20000 /dev/urandom > /run/w/more$i; rm /run/w/file$i; done & sleep 4; echo "=== code 0"; sleep 1; echo b > /proc/sysrq-trigger; sleep 20
fi
setpriv --reuid=1000 --regid=1000 --init-groups env KEY="235818-357951-253979-013365-241120-245575-342914-591910" WHAT="$what" HOME=/home/tester USER=tester PATH=/run/standin:/usr/bin:/usr/sbin XDG_RUNTIME_DIR=/run/user/1000 python3 /src/tests/bench/winsteam-inside.py; code=$?
if [[ $what == second ]]; then
  chown 1001:1001 /home/other; chmod 700 /home/other; mkdir -p /run/user/1001; chown 1001:1001 /run/user/1001
  setpriv --reuid=1001 --regid=1001 --clear-groups env WHAT=other HOME=/home/other USER=other PATH=/run/standin:/usr/bin:/usr/sbin XDG_RUNTIME_DIR=/run/user/1001 python3 /src/tests/bench/winsteam-inside.py; code=$((code + $?))
  setpriv --reuid=1000 --regid=1000 --init-groups env WHAT=gone HOME=/home/tester USER=tester PATH=/run/standin:/usr/bin:/usr/sbin XDG_RUNTIME_DIR=/run/user/1000 python3 /src/tests/bench/winsteam-inside.py; code=$((code + $?)); ls /home/other/.local/share/stipple/windows-games/*/steamapps/common | tr '\n' ' '
fi
grep -E "ntfs|overlay|stipple" /proc/self/mountinfo | cut -c1-200; dmesg | grep -iE "ntfs3|overlayfs|BUG|WARNING|Oops" | tail -5
exit $code
