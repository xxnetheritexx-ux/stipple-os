// Runs once for a new account: wallpaper, desktop cards, top bar and dock.

const wallpaper = "file:///usr/share/wallpapers/StippleOrbit/"

for (const desktop of desktopsForActivity(currentActivity())) {
    desktop.wallpaperPlugin = "org.kde.image"
    desktop.currentConfigGroup = ["Wallpaper", "org.kde.image", "General"]
    desktop.writeConfig("Image", wallpaper)
    // desktop icons fill up from the right, clear of the cards
    desktop.currentConfigGroup = ["General"]
    desktop.writeConfig("arrangement", 1)
    desktop.writeConfig("alignment", 1)

    const screen = screenGeometry(desktop.screen)
    if (desktop.screen !== 0 || screen.height < 700 || screen.width < 1200) continue
    const s = Math.max(0.8, Math.min(2, screen.height / 1080))
    const put = (name, x, y, w, h) => desktop.addWidget(name, Math.round(x), Math.round(y), Math.round(w * s), Math.round(h * s))
    const left = 108 * s                                         // measured below the top bar
    put("os.stipple.label", left + 4 * s, 36 * s, 200, 70)
    put("os.stipple.clock", left, 264 * s, 432, 210)
    put("os.stipple.stats", left, 492 * s, 432, 137)
    put("os.stipple.media", left, 648 * s, 432, 200)
    put("os.stipple.disc", screen.width - 520 * s, 286 * s, 300, 356)
}

const bar = new Panel
bar.location = "top"
bar.height = 30
bar.floating = false
bar.lengthMode = "fill"
bar.addWidget("os.stipple.topmedia")
bar.addWidget("org.kde.plasma.panelspacer")
bar.addWidget("os.stipple.controlcenter")
bar.addWidget("org.kde.plasma.panelspacer")
bar.addWidget("os.stipple.topstats")
bar.addWidget("org.kde.plasma.systemtray")

const dock = new Panel
dock.location = "bottom"
dock.height = 62
dock.floating = true
dock.lengthMode = "fit"
dock.alignment = "center"
const start = dock.addWidget("os.stipple.launcher")
start.currentGlobalShortcut = "Meta"
const tasks = dock.addWidget("org.kde.plasma.icontasks")
tasks.currentConfigGroup = ["General"]
tasks.writeConfig("launchers", [
    "preferred://filemanager",
    "preferred://browser",
    "applications:io.github.kolunmi.Bazaar.desktop",
    "applications:os.stipple.arcade.desktop",
    "applications:os.stipple.windows.desktop",
    "applications:org.kde.konsole.desktop",
    "applications:systemsettings.desktop"
])
tasks.writeConfig("iconSpacing", 1)
tasks.writeConfig("showOnlyCurrentDesktop", false)
tasks.writeConfig("middleClickAction", "NewInstance")
