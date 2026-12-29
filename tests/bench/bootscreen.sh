#!/bin/bash
# Our boot screen on a virtual PC (runs inside the bench): bootscreen.sh FOLDER SECONDS
# (no serial console on purpose: with one, Plymouth shows text instead of the picture)
# FOLDER holds vmlinuz and initramfs.img from a system build. There is no disk, so the start-up waits, and that is long enough for pictures.
cd "$1" || exit 1
rm -f boot-*.ppm serial.txt mon
qemu-system-x86_64 -machine q35 -accel tcg,thread=multi -cpu max -smp 2 -m 2600 -display none -vga std -global VGA.xres=1280 -global VGA.yres=800 -net none -no-reboot \
    -bios /usr/share/edk2/ovmf/OVMF_CODE.fd -kernel vmlinuz -initrd initramfs.img -append "quiet rhgb splash root=UUID=00000000-1111-2222-3333-444444444444 rw rd.timeout=600" \
    -serial file:serial.txt -monitor unix:mon,server,nowait >qemu.txt 2>&1 &
pc=$!
for ((i = 5; i <= $2; i += 5)); do sleep 5; kill -0 $pc 2>/dev/null || break; echo "screendump $PWD/boot-$(printf %03d $i).ppm" | timeout 2 socat - UNIX-CONNECT:mon >/dev/null 2>&1; done
kill $pc 2>/dev/null; ls boot-*.ppm | wc -l; tail -3 serial.txt | cut -c1-200; tail -2 qemu.txt
