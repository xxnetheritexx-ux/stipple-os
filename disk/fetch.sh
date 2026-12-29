#!/usr/bin/bash
# fetch.sh TAG NAME ISO: the other way round than publish.sh. Gets the pieces of an installer from the release TAG, also from one that is not published yet, and makes one file ISO out of them.
set -euo pipefail
tag=$1 name=$2 iso=$3 dir=$(mktemp -d)
# connections break, or hang and never say so: then it gets a new one, and every time a little more patience
get() { for try in 1 2 3 4 5; do timeout -k 10 $((${LIMIT:-240} * try)) gh release download "$tag" --pattern "$1" --dir "$dir" --clobber < /dev/null && return; echo "again: $1"; sleep "${PAUSE:-15}"; [[ $try != 5 ]]; done; }
get "$name.json"; : > "$iso"
while read -r part sum; do
    get "$part"; echo "$sum  $dir/$part" | sha256sum --check --quiet; cat "$dir/$part" >> "$iso"; rm "$dir/$part"
done < <(jq -r '.parts[] | "\(.name) \(.sha256)"' "$dir/$name.json")
echo "$(jq -r .sha256 "$dir/$name.json")  $iso" | sha256sum --check
