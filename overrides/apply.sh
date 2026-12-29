#!/bin/bash
# Swap a few of Plasma's own files for ours, but only while Plasma's file is still the one ours was written for.
# When an update changes it, the stock file stays: that part then looks like plain KDE instead of breaking.
set -euo pipefail
cd "$(dirname "$(readlink -f "$0")")"
while read -r sum name dir; do
    [[ -n $sum ]] || continue
    if cmp -s "$name" "$dir/$name"; then continue; fi
    if [[ $(sha256sum "$dir/$name" | cut -d' ' -f1) != "$sum" ]]; then
        echo "::warning::$dir/$name has changed upstream, keeping KDE's version"
        continue
    fi
    install -m 0644 "$name" "$dir/$name"
    # Qt would otherwise read the copy built into the library
    sed -i '/^prefer /d' "$dir/qmldir"
    echo "replaced $dir/$name"
done < list
