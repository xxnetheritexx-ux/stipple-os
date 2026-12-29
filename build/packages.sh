#!/usr/bin/bash
# The few programs Bazzite does not have: PyQt6 for our windows, ClamAV for the virus check, two tools that read Windows files.
set -euo pipefail
sha256sum /usr/lib/modules/*/vmlinuz > /usr/share/stipple-kernel.sum
# Never another kernel, driver or desktop. If a package can't live with the ones that are here, the build stops, which is right.
dnf5 install -y --setopt=install_weak_deps=False --exclude='kernel*,kmod*,akmod*,nvidia*,mesa*,qt6-qtbase*,qt6-qtdeclarative*,plasma*,kwin*' \
    python3-pyqt6 clamav clamav-freshclam osslsigncode msitools
rm -rf /var/lib/dnf /var/lib/clamav /var/spool/quarantine /run/dnf          # tmpfiles.d/stipple.conf makes the one for the virus list again
