# What the installer does. disk/make.py puts this into the installer's settings, with the address of the system for IMAGE.
#
# There are two ways to get here:
#   a USB stick         nothing is answered yet. The installer asks for language, disk and name.
#   "Stipple Setup"     the Windows program put the installer on the disk, next to it stipple/answers.json. Then nobody has to answer anything,
#                       and only the room that this program made next to Windows gets used.
# disk/answers.py decides which one it is, and writes the matching lines.

%pre --interpreter=/usr/bin/python3 --log=/tmp/stipple-pre.log
ANSWERS
%end

%include /tmp/stipple.ks

# The look: Fedora's installer is blue and white, this one is Stipple's. disk/make.py packs the folder disk/look into this. If it ever fails, the installer just stays blue.
%pre --interpreter=/usr/bin/python3 --log=/tmp/stipple-look.log
import base64
import io
import os
import tarfile

tarfile.open(fileobj=io.BytesIO(base64.b64decode("""
LOOK
"""))).extractall(os.environ.get("STIPPLE_ROOT", "/"), filter="data")
%end

# Bazzite adds this at the very first start (game controllers with Bluetooth need it), and restarts the PC for it. Here it is there from the beginning.
bootloader --append="bluetooth.disable_ertm=1"

%pre-install --erroronfail --log=/tmp/stipple-room.log
# The partition that a PC starts from is shared: Windows' files are on it, maybe those of another Linux, and the menu that Stipple Setup starts us with.
# If any of them has a grub.cfg, ostree takes it for its own, wants to write a new one, can't, and the whole installation ends there. "none" stops that.
# The menu itself is written by bootupd later on. Bazzite makes the same setting at its first start, only that is too late for us.
ostree admin --sysroot=/mnt/sysimage init-fs /mnt/sysimage
ostree config --repo=/mnt/sysimage/ostree/repo set sysroot.bootloader none
%end

%post --erroronfail --log=/var/log/stipple-install.log
set -u
# When the installer's own pictures don't start on a PC, it goes on with text, and then it makes a system that only shows text too.
# Without its link the system does what it was made for: it starts with the desktop.
rm -f /etc/systemd/system/default.target
echo "starts with $(systemctl get-default)"

# from now on updates come from here
bootc switch --mutate-in-place --transport registry IMAGE

# The kernel is signed with Universal Blue's key. With Secure Boot on, the computer has to get to know it once: a blue screen asks at the first start.
key=/etc/pki/akmods/certs/akmods-ublue.der
if [ -d /sys/firmware/efi ] && [ -f "$key" ]; then
    mountpoint -q /sys/firmware/efi/efivars || mount -t efivarfs efivarfs /sys/firmware/efi/efivars || true
    if mokutil --test-key "$key" 2>/dev/null | grep -q "is already enrolled"; then echo "the key is known already"
    else mokutil --timeout -1 || true; printf 'universalblue\nuniversalblue\n' | mokutil --import "$key" || true
    fi
fi
%end

%post --nochroot --log=/tmp/stipple-post.log
# the answers contain a scrambled password: they are not needed any more
if [ -f /run/install/repo/stipple/answers.json ]; then
    mount -o remount,rw /run/install/repo && rm -f /run/install/repo/stipple/answers.json && touch /run/install/repo/stipple/done
    mount -o remount,ro /run/install/repo || true
fi
cp /tmp/stipple-pre.log /mnt/sysroot/var/log/stipple-pre.log 2>/dev/null || true
%end
