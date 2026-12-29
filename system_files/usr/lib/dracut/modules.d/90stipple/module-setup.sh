#!/usr/bin/bash
# Puts /stipple-start into the start-up image. The start menu's line "Windows" uses it, see stipple-start.sh.
check() { return 0; }
depends() { return 0; }
install() {
    inst_multiple sh mount umount tr grep systemctl
    inst_simple "$moddir/stipple-start.sh" /stipple-start
}
