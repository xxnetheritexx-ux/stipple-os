#!/bin/bash
# Test bench only. Valve's runtime cannot be downloaded where the tests run, so this puts a stand-in in its place. Like the real one it
# starts the program in a bubblewrap container of its own, which is what matters: that has to work inside our sandbox too.
R=${1:-$HOME/.local/share/umu/steamrt4}
mkdir -p "$R/pressure-vessel/bin"
printf '"manifest"\n{\n  "version" "2"\n  "commandline" "/_v2-entry-point --verb=%%verb%% --"\n  "compatmanager_layer_name" "container-runtime"\n  "use_sessions" "1"\n}\n' > "$R/toolmanifest.vdf"
cat > "$R/_v2-entry-point" <<'S'
#!/bin/bash
while [ "$1" != -- ] && [ $# -gt 0 ]; do shift; done; shift
more=(); IFS=: read -ra shown <<< "$PRESSURE_VESSEL_FILESYSTEMS_RW"; for d in "${shown[@]}"; do more+=(--bind-try "$d" "$d"); done
exec bwrap --tmpfs / --ro-bind /usr /usr --symlink usr/bin /bin --symlink usr/bin /sbin --symlink usr/lib /lib --symlink usr/lib64 /lib64 --ro-bind /etc /etc --dev-bind /dev /dev --proc /proc \
 --ro-bind /sys /sys --bind /tmp /tmp --tmpfs /run --bind "$XDG_RUNTIME_DIR" "$XDG_RUNTIME_DIR" --ro-bind / /run/host --bind-try /home /home --bind-try /var/home /var/home --bind-try /var /var \
 "${more[@]}" --setenv PRESSURE_VESSEL_RUNTIME stand-in -- "$@"
S
chmod +x "$R/_v2-entry-point"; touch "$R/.installed.ok"; echo "stand-in" > "$R/VERSIONS.txt"
