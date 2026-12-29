#!/usr/bin/sh
# The first program that runs when "Windows" is chosen in the start menu (rdinit=/stipple-start stipple.start=windows:0003).
# It tells the computer that Windows comes next and restarts it. That takes a moment, and no disk is touched.
# If Windows is not there any more, Stipple starts as usual.
PATH=/usr/bin:/usr/sbin; export PATH
vars=${STIPPLE_EFIVARS:-/sys/firmware/efi/efivars} id=8be4df61-93ca-11d2-aa0d-00e098032b8c

next_is_windows() {
    # the entry we were told, or any other one that starts Windows
    for file in "$vars/Boot$1-$id" "$vars"/Boot[0-9A-F][0-9A-F][0-9A-F][0-9A-F]-$id; do
        [ -f "$file" ] || continue
        tr -d '\000' < "$file" | grep -qi 'bootmgfw\.efi' || continue
        number=${file##*/Boot}; number=${number%%-*}
        # four bytes that say "keep this", then the number, low byte first
        printf "\\007\\000\\000\\000\\$(printf %03o "0x${number#??}")\\$(printf %03o "0x${number%??}")" > "$vars/BootNext-$id" && return 0
    done
    return 1
}

if [ -n "$STIPPLE_EFIVARS" ]; then next_is_windows "$1"; exit; fi       # a test
mount -t proc proc /proc; mount -t sysfs sysfs /sys; mount -t efivarfs efivarfs "$vars"
read -r line < /proc/cmdline
case " $line " in
    *" stipple.start=windows:"*)
        number=${line##*stipple.start=windows:}
        if next_is_windows "${number%% *}"; then
            systemctl --force --force reboot; echo b > /proc/sysrq-trigger; sleep 30
        fi ;;
esac
umount "$vars" /sys /proc
exec /init "$@"
