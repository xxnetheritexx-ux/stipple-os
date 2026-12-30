#!/bin/bash
# smaller.sh FOLDER: a disk that Windows made (windows/test/shrink.ps1), and the same step that the installer does to it on a real PC. As root, on GitHub's machines.
set -euo pipefail
folder=$(realpath "$1"); disk=$folder/drive.vhd; mkdir -p "$folder/stipple"; cp "$folder/answers.json" "$folder/stipple/answers.json"
# the file is the disk, and 512 bytes behind it that say how large it is
loop=$(losetup --find --show --partscan --sizelimit $(($(stat -c %s "$disk") - 512)) "$disk"); trap 'losetup -d "$loop"' EXIT; sleep 2; sfdisk -l "$loop"
STIPPLE_MEDIUM=$folder STIPPLE_WAIT=0 python3 -B "$(dirname "$0")/../../system_files/usr/lib/stipple/stipple/shrink.py" | tee "$folder/said.txt"
grep -q '^done after' "$folder/said.txt"; sync
