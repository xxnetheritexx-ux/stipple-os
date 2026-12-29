#!/bin/bash
# Real KWin window frames, on Ubuntu's Plasma under a virtual X screen (runs inside the lab:plasma image).
cp -rT /src/system_files /; fc-cache /usr/share/fonts/stipple
export HOME=/tmp/h XDG_RUNTIME_DIR=/tmp/r DISPLAY=:7 XDG_CURRENT_DESKTOP=KDE KDE_FULL_SESSION=true KDE_SESSION_VERSION=6 LANG=C.UTF-8 QT_FORCE_STDERR_LOGGING=1
export XDG_CONFIG_DIRS=/etc/xdg LIBGL_ALWAYS_SOFTWARE=1; mkdir -p $HOME/.config $XDG_RUNTIME_DIR; chmod 700 $XDG_RUNTIME_DIR
Xvfb :7 -screen 0 1600x900x24 >/dev/null 2>&1 & sleep 1.5
eval "$(dbus-launch --sh-syntax)"
xsetroot -solid '#3a3a40' 2>/dev/null
kwin_x11 >/tmp/kwin.log 2>&1 & sleep 3
APP=$(command -v dolphin || command -v kwrite || command -v konsole || command -v systemsettings); echo "app: $APP"
"$APP" >/dev/null 2>&1 & sleep 3; "$APP" >/dev/null 2>&1 & sleep 4
import -window root /shots/frames.png 2>/dev/null || xwd -root -silent | convert xwd:- /shots/frames.png
grep -iE "aurorae|decoration|stipple" /tmp/kwin.log | head
