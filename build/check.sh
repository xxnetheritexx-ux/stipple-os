#!/usr/bin/bash
# Runs inside the finished image. Everything here has to be true, or the build fails and nobody gets this version.
set -uo pipefail
bad=0
good() { echo "ok    $*"; }
fail() { echo "FAIL  $*"; bad=$((bad + 1)); }
want() { local what=$1; shift; if "$@" > /tmp/said 2>&1; then good "$what"; else fail "$what"; head -c 1500 /tmp/said; echo; fi; }

echo "== kernel: untouched, one, signed"
want "Bazzite's own kernel" sha256sum --quiet --check /usr/share/stipple-kernel.sum
want "one kernel" test "$(ls -d /usr/lib/modules/*/ | wc -l)" = 1
want "its signature" bash -c 'sbverify --list /usr/lib/modules/*/vmlinuz | grep -q "ublue kernel"'
lsinitrd /usr/lib/modules/*/initramfs.img 2> /dev/null > /tmp/initrd
for part in stipple-start themes/stipple/ ostree-prepare-root nvidia.ko; do want "start-up image has $part" grep -q "$part" /tmp/initrd; done

echo "== names and settings"
want "ID is still bazzite" grep -qx 'ID=bazzite' /usr/lib/os-release
want "our name" grep -qx 'PRETTY_NAME="Stipple OS"' /usr/lib/os-release
want "our name in the computer's boot list" grep -q '^Stipple OS release [0-9]' /etc/system-release
want "firewall zone" bash -c 'grep -qx DefaultZone=stipple /etc/firewalld/firewalld.conf && firewall-offline-cmd --zone=stipple --list-services | grep -q kdeconnect'
want "the look is the default" grep -q 'LookAndFeelPackage=os.stipple.desktop' /etc/xdg/kdeglobals
want "App Store" grep -qx 'Name=App Store' /usr/share/applications/io.github.kolunmi.Bazaar.desktop
want "updates are accepted" bash -c 'jq -e ".transports.docker[\"\"][0].type == \"insecureAcceptAnything\"" /etc/containers/policy.json'
want "nothing starts Bazzite's portal" test ! -e /etc/skel/.config/autostart/bazzite-portal.desktop
want "Steam's start entry" test -s /usr/share/stipple/steam-autostart.desktop
for unit in stipple-boot.service stipple-boot-update.service clamav-freshclam.service; do want "$unit" systemctl is-enabled --quiet $unit; done
for unit in stipple-proton.timer stipple-steam.service stipple-steam-check.path; do want "$unit" systemctl --global is-enabled --quiet $unit; done
want "system services" systemd-analyze verify --man=no /usr/lib/systemd/system/stipple-boot.service /usr/lib/systemd/system/stipple-boot-update.service
for f in /usr/share/applications/os.stipple.*.desktop /etc/xdg/autostart/os.stipple.*.desktop; do want "${f##*/}" bash -c "! desktop-file-validate '$f' | grep -v hint: | grep ."; done
want "rights questions" bash -c 'python3 -c "import xml.dom.minidom as m; m.parse(\"/usr/share/polkit-1/actions/os.stipple.policy\")"'

echo "== programs we call"
for tool in clamscan freshclam osslsigncode msiinfo umu-run bwrap distrobox podman flatpak bazaar pkexec secret-tool notify-send udisksctl lsblk cryptsetup efibootmgr mokutil gtk-launch bazzite-steam konsole \
    plasma-apply-lookandfeel plasma-apply-wallpaperimage nmcli timedatectl uupd ujust rpm-ostree 7z cpio unsquashfs; do want "$tool" command -v $tool; done

echo "== our windows"
want "windows and parts" python3 /ctx/build/check.py

echo; if ((bad)); then echo "$bad things are wrong"; exit 1; fi; echo "everything is fine"
