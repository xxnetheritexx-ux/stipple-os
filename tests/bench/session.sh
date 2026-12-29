#!/bin/bash
# Start a throwaway Plasma session on a virtual screen. Test bench only: nothing here ships in the OS.
# usage: session.sh WIDTH HEIGHT [fresh]
W=${1:-1920}; H=${2:-1080}
if [[ $(id -u) == 0 ]]; then
    pkill -9 -u tester; pkill -f 'dbus-daemon --system'; sleep 0.3
    rm -rf /run/user/1000 /tmp/*.log; install -d -o tester -g tester -m 700 /run/user/1000
    [[ -s /etc/machine-id ]] || dbus-uuidgen > /etc/machine-id
    mkdir -p /run/dbus /tmp/.X11-unix; chmod 1777 /tmp/.X11-unix; rm -f /run/dbus/pid /tmp/.X11-unix/X[0-9] /tmp/.X[0-9]-lock
    dbus-daemon --system --fork 2>/dev/null
    if [[ $3 == fresh ]]; then rm -rf /home/tester; cp -rT /etc/skel /home/tester; rm -rf /home/tester/.config/autostart; chown -R tester:tester /home/tester
        # a real Proton for the Windows tests, if there is one in /var/bench/ge
        if [[ -d /var/bench/ge ]]; then setpriv --reuid=1000 --regid=1000 --init-groups env HOME=/home/tester bash -c 'cd; mkdir -p .local/share/Steam/compatibilitytools.d; ln -s /var/bench/ge/* .local/share/Steam/compatibilitytools.d/; bash /src/tests/bench/fake-runtime.sh'; fi; fi
    [[ -x /src/tests/bench/system-services.sh ]] && /src/tests/bench/system-services.sh
    exec setpriv --reuid=1000 --regid=1000 --init-groups env HOME=/home/tester USER=tester LOGNAME=tester \
        XDG_RUNTIME_DIR=/run/user/1000 BENCH_SCALE="$BENCH_SCALE" bash "$0" "$W" "$H"
fi
cd ~ || exit 1
export XDG_CURRENT_DESKTOP=KDE KDE_FULL_SESSION=true KDE_SESSION_VERSION=6 XDG_SESSION_TYPE=wayland DESKTOP_SESSION=plasma
export XDG_CONFIG_DIRS=$HOME/.config/kdedefaults:/etc/xdg:/usr/share/kde-settings/kde-profile/default/xdg
export XDG_DATA_DIRS=/usr/share/kde-settings/kde-profile/default/share:/usr/local/share:/usr/share XDG_MENU_PREFIX=plasma-
export LIBGL_ALWAYS_SOFTWARE=1 __EGL_VENDOR_LIBRARY_FILENAMES=/usr/share/glvnd/egl_vendor.d/50_mesa.json
export QT_FORCE_STDERR_LOGGING=1 LANG=C.UTF-8
eval "$(dbus-launch --sh-syntax)"

# This machine has no graphics device, which Plasma 6.8's own window manager insists on, so labwc stands in for it.
mkdir -p ~/.config/labwc; cat > ~/.config/labwc/rc.xml <<X
<labwc_config><core><decoration>server</decoration><gap>0</gap></core><keyboard/><placement><policy>center</policy></placement></labwc_config>
X
export WLR_BACKENDS=headless WLR_LIBINPUT_NO_DEVICES=1 WLR_RENDERER=pixman
nohup labwc >/tmp/wm.log 2>&1 &
for _ in $(seq 100); do S=$(ls "$XDG_RUNTIME_DIR" | grep -m1 -E '^wayland-[0-9]+$'); [[ -n $S ]] && break; sleep 0.1; done
export WAYLAND_DISPLAY=$S; sleep 0.5
wlr-randr --output HEADLESS-1 --custom-mode "${W}x${H}" --scale "${BENCH_SCALE:-1}"
XW=$(ls /tmp/.X11-unix | grep -v X99 | sed 's/X/:/' | head -1); export DISPLAY=${XW:-:99}        # labwc's own, so Windows programs show up in the pictures
nohup python3 -c 'import time; from Xlib import display; d = display.Display(); time.sleep(10**6)' >/dev/null 2>&1 &        # labwc loses windows when its X server restarts
nohup /src/tests/bench/wl-relay.py "$S" wayland-kde HEADLESS-1 >/tmp/relay.log 2>&1 &
nohup /src/tests/bench/fake-kwin.py >/tmp/fake-kwin.log 2>&1 &
sleep 0.6
env | grep -E '^(DBUS|XDG|KDE|QT_|DISPLAY|LANG|LIBGL|WAYLAND|__EGL|DESKTOP)' > /tmp/session.env
dbus-update-activation-environment --all >/dev/null 2>&1
[[ $STOCK ]] || /src/tests/bench/pre-session.sh >/tmp/pre.log 2>&1
nohup /usr/libexec/kactivitymanagerd >/tmp/kamd.log 2>&1 &
nohup kded6 >/tmp/kded.log 2>&1 &
nohup /usr/bin/ksystemstats >/tmp/ksystemstats.log 2>&1 &
/src/tests/bench/sound.sh >/tmp/sound.log 2>&1
[[ -d /var/bench/mock/dbusmock ]] && { nohup /usr/libexec/org_kde_powerdevil >/tmp/powerdevil.log 2>&1 & }
WAYLAND_DISPLAY=wayland-kde nohup plasmashell --no-respawn >/tmp/plasmashell.log 2>&1 &
echo started
