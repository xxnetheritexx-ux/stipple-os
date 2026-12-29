#!/usr/bin/bash
# Names, services, first login, boot screen. Our files are already in place.
set -euo pipefail
say() { echo; echo "== $*"; }
KERNEL=$(basename /usr/lib/modules/*)
[[ -d /usr/lib/modules/$KERNEL ]] || { echo "there has to be exactly one kernel, not: $KERNEL"; exit 1; }

say "Plasma's own files that we replace"
/ctx/overrides/apply.sh

say "Name"
# ID stays "bazzite": Bazzite's tools and the anti-cheat check go by it
sed -i -E 's/^NAME=.*/NAME="Stipple OS"/; s/^PRETTY_NAME=.*/PRETTY_NAME="Stipple OS"/; s/^LOGO=.*/LOGO=stipple-logo/; s/^DEFAULT_HOSTNAME=.*/DEFAULT_HOSTNAME="stipple"/; s/^(BOOTLOADER_NAME)="[A-Za-z]+/\1="Stipple/; s/^ANSI_COLOR=.*/ANSI_COLOR="0;38;2;224;27;36"/' /usr/lib/os-release
# and this one is what the computer's own boot list shows (F8, F11 or F12 at the start)
sed -i -E 's/^.* release /Stipple OS release /' /usr/lib/fedora-release
if [[ -n ${IMAGE_REF:-} ]]; then
    info=/usr/share/ublue-os/image-info.json
    jq --arg ref "ostree-unverified-registry:$IMAGE_REF" --arg who "$(cut -d/ -f2 <<< "$IMAGE_REF")" '."image-ref" = $ref | ."image-vendor" = $who' $info > /tmp/info && cat /tmp/info > $info
fi

say "Apps"
python3 /ctx/build/names.py
update-desktop-database -q
update-mime-database /usr/share/mime
for theme in Stipple YAMIS; do gtk-update-icon-cache -q -t -f "/usr/share/icons/$theme" || true; done
sed -i 's/^gtk-theme-name=.*/gtk-theme-name=Breeze\ngtk-application-prefer-dark-theme=true/' /etc/xdg/gtk-3.0/settings.ini
fc-cache --system-only --really-force
python3 -m compileall -q --invalidation-mode unchecked-hash /usr/lib/stipple

say "First login"
# our Welcome takes the place of Bazzite's portal, and Steam only comes up by itself once somebody has signed in to it
rm -f /etc/skel/.config/autostart/bazzite-portal.desktop
[[ -f /etc/skel/.config/autostart/steam.desktop ]] && mv /etc/skel/.config/autostart/steam.desktop /usr/share/stipple/steam-autostart.desktop

say "Services"
systemctl enable stipple-boot.service stipple-boot-update.service clamav-freshclam.service
systemctl --global enable stipple-proton.timer stipple-steam.service stipple-steam-check.path
sed -i --follow-symlinks 's/^DefaultZone=.*/DefaultZone=stipple/' /etc/firewalld/firewalld.conf

say "Boot screen"
sed -i 's/^Theme=.*/Theme=stipple/' /usr/share/plymouth/plymouthd.defaults
mkdir -p "$(realpath -m /root)"                         # dracut wants to copy it, and in the image it is only a link to nowhere
DRACUT_NO_XATTR=1 dracut --no-hostonly --kver "$KERNEL" --reproducible --add "fido2 stipple" --force "/usr/lib/modules/$KERNEL/initramfs.img" > /tmp/dracut.txt 2>&1 || { tail -40 /tmp/dracut.txt; exit 1; }
if grep -E "ERROR|FAILED" /tmp/dracut.txt; then echo "the start-up image is not complete"; exit 1; fi
chmod 0600 "/usr/lib/modules/$KERNEL/initramfs.img"

rm -rf /var/tmp/* /var/lib/dnf /var/roothome
