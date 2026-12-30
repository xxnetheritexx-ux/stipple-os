#!/bin/bash
# A complete installation on a virtual PC next to a pretend Windows, the way it goes on a real one. One step after the other:
#   practise.sh make WHAT NAME [off] [stuck|little]      what Stipple Setup does on a PC. WHAT is an installer (.iso), or OWNER/REPO for the published one. NAME is stipple or stipple-gtx.
#                                 "off": Secure Boot is off. "stuck": Windows can't give everything, so the installer has to make the rest of the room. "little": and without that there is too little
#   practise.sh starts COUNT [WORDS…]         does the installer always get going? Only its beginning, again and again. WORDS go into its start line, or out of it with a "-" in front
#   practise.sh install [HOW] [WORDS…]        the installer at work, as on a real PC. "text": without pictures, the way it goes on when they don't start. "simple": the line for a screen that stays black
#   practise.sh judge             what is on the disk now
#   practise.sh first             the blue screen, the start menu, the password, the desktop
#   practise.sh text              the pictures of all that, as text for the log
# It needs Docker, about 40 GB of room in the folder "practise" next to it, and /dev/kvm if it should not take hours. Meant for GitHub's machines, which get thrown away afterwards.
set -euo pipefail
cd "$(dirname "$0")/../.."; work=$PWD/tests/bench/practise
bench() { docker exec stipple-bench python3 -B /src/tests/bench/install.py "$@"; }

case ${1:-} in
    make)
        what=${2:?} name=${3:?} secure='' room=''; for word in "${@:4}"; do case $word in off) secure=off ;; stuck | little) room=$word ;; esac; done; files=(); mkdir -p "$work/shots"
        if [[ -f $what ]]; then files=(-v "$(realpath "$what"):/stipple.iso:ro"); what=/stipple.iso; fi
        docker run --rm -v "$PWD:/src:ro" -v "$work:/work" "${files[@]}" mcr.microsoft.com/dotnet/sdk:10.0 bash -euc '
            mkdir -p /work/code/system_files/usr/lib/stipple && cp -r /src/windows /work/code/ && cp -r /src/system_files/usr/lib/stipple/stipple /work/code/system_files/usr/lib/stipple/ && cd /work/code
            dotnet build windows/test/Test.csproj -c Release -v quiet --nologo -o out && out/Test rehearse "$1" /work/pc "$2" "$3"' - "$what" "$name" "$room"
        sudo rm -rf "$work/pc.download"
        docker build -q -t stipple-bench - <<'END'
FROM quay.io/fedora/fedora:45
RUN dnf -y -q install --setopt=install_weak_deps=False qemu-system-x86-core edk2-ovmf python3-virt-firmware python3-pillow ntfsprogs ntfs-3g mtools 7zip dosfstools e2fsprogs btrfs-progs openssl procps-ng util-linux
END
        docker run -d --name stipple-bench --privileged -v /dev:/dev -v "$PWD:/src:ro" -v "$work:/var/bench" -v "$work/shots:/shots" stipple-bench sleep infinity
        bench build /var/bench/pc $secure; sudo rm -rf "$work/pc"; df -h "$work" | tail -1 ;;
    starts) bench "$@" ;;
    install)
        words=("${@:3}"); case ${2:-} in text) words+=(console=tty0 console=ttyS0 inst.text) ;; simple) words+=(simple) ;; esac
        bench run real 3600 "${words[@]}"
        docker exec stipple-bench tail -c 3000 /var/bench/install/serial-real.txt | tr -d '\000\r' | sed -E 's/\x1b\[[0-9;?]*[a-zA-Z]//g' | grep -v '^\s*$' | tail -25 || true ;;
    judge | first | text) bench "$1" ;;
    *) sed -n '2,/^set/{/^#/p}' "$0"; exit 2 ;;
esac
