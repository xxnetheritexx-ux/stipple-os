#!/usr/bin/python3
"""Fills the pretend services: a PC with a network cable and Wi-Fi, two Bluetooth devices, three power profiles. BENCH_NET=cable|none leaves things out."""
import os, time
import dbus

bus = dbus.SystemBus()
MOCK = "org.freedesktop.DBus.Mock"

def wait(name):
    for _ in range(80):
        if bus.name_has_owner(name): return
        time.sleep(0.1)
    raise SystemExit(name + " did not come up")

def network():
    wait("org.freedesktop.NetworkManager")
    root = bus.get_object("org.freedesktop.NetworkManager", "/org/freedesktop/NetworkManager")
    call = lambda name, *args: root.get_dbus_method(name, MOCK)(*args)
    which = os.environ.get("BENCH_NET", "wifi")
    if which == "none": return
    if which == "cable":
        call("AddEthernetDevice", "eth0", "enp6s0", 30); return
    card = call("AddWiFiDevice", "wifi0", "wlp5s0", 100)
    WPA2, WPA3, OPEN = 0x100, 0x500, 0             # 0x100: a password. The tool below only knows that one
    spots = [("home", "Skylab", 5240, 82, WPA2), ("next", "FRITZ!Box 7590", 2437, 61, WPA2), ("new", "Upstairs 5G", 5500, 44, WPA3), ("cafe", "Corner Cafe", 2412, 28, OPEN)]
    paths = {n: call("AddAccessPoint", card, n, ssid, f"00:23:F8:7E:12:{i:02X}", 2, dbus.UInt32(freq), dbus.UInt32(540000), dbus.Byte(signal), dbus.UInt32(sec & 0x100)) for i, (n, ssid, freq, signal, sec) in enumerate(spots)}
    saved = call("AddWiFiConnection", card, "home", "Skylab", "wpa-psk")
    for (n, _, _, _, sec) in spots:
        if sec: dbus.Interface(bus.get_object("org.freedesktop.NetworkManager", paths[n]), MOCK).UpdateProperties("org.freedesktop.NetworkManager.AccessPoint", {"WpaFlags": dbus.UInt32(0), "RsnFlags": dbus.UInt32(0x488 if sec == WPA3 else 0x188)})
    active = call("AddActiveConnection", [card], saved, paths["home"], "home", dbus.UInt32(2))
    call("SetDeviceActive", card, active); call("SetGlobalConnectionState", dbus.UInt32(70)); call("SetConnectivity", dbus.UInt32(4))

def bluetooth():
    wait("org.bluez")
    root = bus.get_object("org.bluez", "/"); call = lambda name, *args: root.get_dbus_method(name, "org.bluez.Mock")(*args)
    dbus.Interface(bus.get_object("org.bluez", "/org/bluez"), MOCK).AddProperties("org.bluez.ProfileManager1", {"There": True})      # Plasma wants to see it
    call("AddAdapter", "hci0", "stipple")
    for address, name, icon, join in (("11:22:33:44:55:66", "Xbox Wireless Controller", "input-gaming", True), ("AA:BB:CC:DD:EE:01", "Ear (2)", "audio-headset", False)):
        path = call("AddDevice", "hci0", address, name); call("PairDevice", "hci0", address)
        dbus.Interface(bus.get_object("org.bluez", path), MOCK).UpdateProperties("org.bluez.Device1", {"Icon": icon, "Trusted": True})
        if join: call("ConnectDevice", "hci0", address)

for part in (network, bluetooth):
    try: part(); print(part.__name__, "good")
    except Exception as e: print(part.__name__, "BAD", e)
wait("org.freedesktop.UPower.PowerProfiles"); print("profiles good")
