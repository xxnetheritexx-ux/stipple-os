for n in a b; do d=/dev/vda; k=anaconda; [[ $n == b ]] && d=/dev/vdb
  size=$(blockdev --getsize64 $d); echo "== $d $size"; printf 'anaconda\n' | cryptsetup open --type bitlk --readonly $d t$n && { dmsetup table t$n | sed 's/[0-9a-f]\{32,\}/KEY/'; head -c $size /dev/mapper/t$n | sha256sum; dd if=/dev/mapper/t$n bs=512 count=1 status=none | xxd | head -6; blkid -p /dev/mapper/t$n
  mkdir -p /run/m$n; for f in ntfs3 ntfs; do modprobe $f; mount -t $f -o ro /dev/mapper/t$n /run/m$n && { echo "$f mounted"; ls /run/m$n; umount /run/m$n; } || echo "$f no"; done; }
done; dmesg | grep -i ntfs | tail -12
