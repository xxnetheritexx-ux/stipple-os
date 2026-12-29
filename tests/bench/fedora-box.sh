#!/bin/bash
# Test bench only, inside the bench as tester: a Fedora box whose dnf uses the one download server that can be reached from here.
set -e
cd "$(mktemp -d)"
cp /etc/pki/agent-ca.crt ca.crt
cat > direct.sh <<'S'
set -e
. /etc/os-release
rm -f /etc/yum.repos.d/*.repo
for r in "fedora releases/$VERSION_ID/Everything/x86_64/os" "updates updates/$VERSION_ID/Everything/x86_64"; do set -- $r
printf '[%s]\nname=%s\nbaseurl=https://dl.fedoraproject.org/pub/fedora/linux/%s/\ngpgcheck=1\ngpgkey=file:///etc/pki/rpm-gpg/RPM-GPG-KEY-fedora-%s-x86_64\nproxy=%s\nsslcacert=/etc/pki/agent-ca.crt\n' "$1" "$1" "$2" "$VERSION_ID" "$PROXY" > /etc/yum.repos.d/$1.repo; done
S
podman rm -f fedora-prep 2>/dev/null || true
podman run --name fedora-prep --network host -e PROXY="$HTTPS_PROXY" -v "$PWD:/w:ro" ghcr.io/ublue-os/fedora-toolbox:latest bash -c 'cp /w/ca.crt /etc/pki/agent-ca.crt; bash /w/direct.sh; ls /etc/yum.repos.d'
podman commit -q fedora-prep localhost/fedora-bench; podman rm -f fedora-prep
distrobox rm --force stipple-fedora 2>/dev/null || true
distrobox create --yes --no-entry --name stipple-fedora --image localhost/fedora-bench
time distrobox enter --no-tty --name stipple-fedora -- true
