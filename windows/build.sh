#!/bin/bash
# windows/build.sh OWNER/REPO: makes windows/out/StippleSetup.exe, which downloads the installer from that project on GitHub.
# Needs the .NET SDK (8 or newer). It runs on Linux, too: that is how GitHub builds it.
set -euo pipefail
project=${1:?"usage: $0 OWNER/REPO"}
[[ $project =~ ^[A-Za-z0-9-]+/[A-Za-z0-9._-]+$ ]] || { echo "This is not a project on GitHub: $project" >&2; exit 2; }
cd "$(dirname "$0")"
work=$(mktemp -d); trap 'rm -rf -- "$work"' EXIT
dotnet build StippleSetup.csproj -c Release --nologo -v quiet -p:Project="$project" -p:BaseIntermediateOutputPath="$work/obj/" -o "$work/out"
mkdir -p out && install -m 755 "$work/out/StippleSetup.exe" out/StippleSetup.exe
ls -l out/StippleSetup.exe
