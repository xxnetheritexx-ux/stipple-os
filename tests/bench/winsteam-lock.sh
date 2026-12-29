# Test bench only: puts a working file system into one of cryptsetup's BitLocker test drives. First disk: the drive, second: what goes in.
printf 'anaconda\n' | cryptsetup open --type bitlk /dev/vda x && dmsetup table x | sed 's/[0-9a-f]\{32,\}/KEY/' && dd if=/dev/vdb of=/dev/mapper/x bs=1M conv=fsync status=none; cmp <(cat /dev/vdb) <(head -c 104857600 /dev/mapper/x) | head -2
modprobe ntfs3; mkdir /run/w; mount -t ntfs3 -o ro /dev/mapper/x /run/w && find /run/w -type f | grep -v '\$' | xargs -d '\n' md5sum | head; umount /run/w; cryptsetup close x; blkid /dev/vda
