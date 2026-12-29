#!/bin/bash
# practise.sh WHAT NAME FOLDER: a complete installation on a virtual PC with Secure Boot, next to a pretend Windows, the way it goes on a real one:
# what Stipple Setup does, the installer, the blue screen, the first start up to the desktop. WHAT is an installer (.iso), or OWNER/REPO for the published one,
# NAME is stipple or stipple-gtx, and the pictures end up in FOLDER. It needs Docker, about 40 GB of room, and /dev/kvm if it should not take hours.
# Meant for GitHub's machines, which get thrown away afterwards.
set -euo pipefail
what=${1:?"usage: $0 WHAT NAME FOLDER"} name=${2:?} pictures=$(mkdir -p "${3:?}" && realpath "$3")
cd "$(dirname "$0")/../.."; work=$(mktemp -d "$PWD/practise.XXXXXX"); trap 'docker rm -f stipple-bench >/dev/null 2>&1 || true; sudo rm -rf -- "$work"' EXIT
files=(); if [[ -f $what ]]; then files=(-v "$(realpath "$what"):/stipple.iso:ro"); what=/stipple.iso; fi

echo "::group::What Stipple Setup does, on a pretend PC"
docker run --rm -v "$PWD:/src:ro" -v "$work:/work" "${files[@]}" mcr.microsoft.com/dotnet/sdk:10.0 bash -euc '
    mkdir /work/code && cp -r /src/windows /work/code/ && cd /work/code && dotnet build windows/test/Test.csproj -c Release -v quiet --nologo -o out && out/Test rehearse "$1" /work/pc "$2"' - "$what" "$name"
sudo rm -rf "$work/pc.download"; echo "::endgroup::"

echo "::group::The virtual PC"
docker build -q -t stipple-bench - <<'END'
FROM quay.io/fedora/fedora:45
RUN dnf -y -q install --setopt=install_weak_deps=False qemu-system-x86-core edk2-ovmf python3-virt-firmware python3-pillow ntfsprogs mtools 7zip dosfstools e2fsprogs btrfs-progs openssl procps-ng util-linux
END
docker run -d --name stipple-bench --privileged -v /dev:/dev -v "$PWD:/src:ro" -v "$work:/var/bench" -v "$pictures:/shots" stipple-bench sleep infinity
bench() { docker exec stipple-bench python3 -B /src/tests/bench/install.py "$@"; }
bench build /var/bench/pc; sudo rm -rf "$work/pc"; df -h "$work" | tail -1; echo "::endgroup::"

echo "::group::The installer at work"
bench run real 5400 console=tty0 console=ttyS0 inst.text; docker exec stipple-bench tail -c 3000 /var/bench/install/serial-real.txt | tr -d '\000\r' | sed -E 's/\x1b\[[0-9;?]*[a-zA-Z]//g' | grep -v '^\s*$' | tail -25; echo "::endgroup::"
wrong=0
echo "What is on the disk now:"; bench judge || wrong=1
if [[ $wrong == 0 ]]; then echo "The first start:"; bench first || wrong=1; fi
if [[ ${SHOW:-} == true ]]; then echo "::group::Pictures as text"; bench text; echo "::endgroup::"; fi
exit $wrong
