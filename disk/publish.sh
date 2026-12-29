#!/usr/bin/bash
# publish.sh ISO NAME IMAGE TAG: puts the installer on the release TAG, in pieces, because GitHub takes no file above 2 GB.
# Next to them goes NAME.json with sizes and checksums, and the tag, so that nobody mixes pieces of two versions. Stipple Setup reads that. With TAG "-" everything only gets written into the current folder.
set -euo pipefail
iso=$1 name=$2 image=$3 tag=$4 piece=${PIECE:-1900000000}
size=$(stat -c %s "$iso"); parts=()
# a piece takes about a minute. Often a connection just hangs and never says so: then it gets a new one, and every time a little more patience
upload() { [[ $tag == - ]] || for try in 1 2 3 4 5; do timeout -k 10 $((${LIMIT:-240} * try)) gh release upload "$tag" "$1" --clobber && return; echo "again: $1"; sleep "${PAUSE:-15}"; [[ $try != 5 ]]; done; }
for ((i = 0; i * piece < size; i++)); do
    part=$(printf '%s.iso.%02d' "$name" "$i")
    dd if="$iso" of="$part" bs=4M iflag=skip_bytes,count_bytes skip=$((i * piece)) count="$piece" status=none
    parts+=("$(jq -n --arg name "$part" --argjson size "$(stat -c %s "$part")" --arg sha256 "$(sha256sum "$part" | cut -d' ' -f1)" '{$name, $size, $sha256}')")
    upload "$part"; [[ $tag == - ]] || rm "$part"
done
jq -s --arg image "$image" --arg tag "${tag#-}" --argjson size "$size" --arg sha256 "$(sha256sum "$iso" | cut -d' ' -f1)" '{$image, $tag, $size, $sha256, parts: .}' <<< "${parts[*]}" > "$name.json"
upload "$name.json"
