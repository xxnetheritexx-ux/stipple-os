# Plasma reads this before the desktop starts. Only somebody's first time matters here.
(
    marks="${XDG_STATE_HOME:-$HOME/.local/state}/stipple"; desktop="${XDG_CONFIG_HOME:-$HOME/.config}/plasma-org.kde.plasma.desktop-appletsrc"
    if [ ! -e "$marks/moved-in-1" ]; then
        # Do they bring a desktop along from before Stipple? A moment later nobody could tell any more, because a new desktop writes the same file,
        # piece by piece. "stipple login" does the rest.
        if grep -qs '^\[Containments\]' "$desktop" && ! grep -qs 'os\.stipple\.' "$desktop"; then mkdir -p "$marks" && : > "$marks/old-desktop"; fi
        # What Bazzite changed before their first day is no news to them. Later news still shows up. Same names as in /usr/libexec/bazzite-announcement.
        for news in /usr/share/ublue-os/announcements/*.msg.json; do
            seen="$HOME/.local/share/bazzite/announcements_seen"
            if [ -f "$news" ] && mkdir -p "$seen"; then : > "$seen/$(tr -d '[:space:]' < "$news" | sha256sum | cut -d ' ' -f 1)"; fi
        done
    fi
)
