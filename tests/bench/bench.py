#!/usr/bin/python3
"""Drive the test desktop: real pointer and key events, plus screenshots.

    bench.py shot out.png [x y w h] | click x y [right] | move x y | key Meta+E | type "text" | scroll x y n | wait s
Several commands can be chained with a lone comma:  bench.py click 10 10 , wait 1 , shot a.png
"""
import os, socket, struct, subprocess, sys, time

class Wayland:
    """The few lines of the Wayland wire protocol needed for a virtual mouse."""
    def __init__(self, w, h):
        self.s = socket.socket(socket.AF_UNIX); self.w, self.h = w, h
        self.s.connect(os.path.join(os.environ["XDG_RUNTIME_DIR"], os.environ["WAYLAND_DISPLAY"]))
        self.next = 2
        reg = self.new(); self.send(1, 1, struct.pack("<I", reg))
        cb = self.new(); self.send(1, 0, struct.pack("<I", cb))
        found, buf, done = {}, b"", False
        while not done:
            buf += self.s.recv(65536)
            while len(buf) >= 8:
                oid, so = struct.unpack("<II", buf[:8]); size, op = so >> 16, so & 0xffff
                if len(buf) < size: break
                body, buf = buf[8:size], buf[size:]
                if oid == reg and op == 0:
                    name, ln = struct.unpack("<II", body[:8]); found[body[8:8 + ln - 1].decode()] = name
                done |= oid == cb
        iface = "zwlr_virtual_pointer_manager_v1"
        mgr = self.new(); self.send(reg, 0, struct.pack("<I", found[iface]) + self.string(iface) + struct.pack("<II", 1, mgr))
        self.p = self.new(); self.send(mgr, 0, struct.pack("<II", 0, self.p)); time.sleep(.1)

    def new(self):
        self.next += 1; return self.next - 1

    @staticmethod
    def string(t):
        b = t.encode() + b"\0"; return struct.pack("<I", len(b)) + b + b"\0" * (-len(b) % 4)

    def send(self, oid, op, body=b""):
        self.s.sendall(struct.pack("<II", oid, (8 + len(body)) << 16 | op) + body)

    @staticmethod
    def now(): return int(time.monotonic() * 1000) & 0xffffffff

    def move(self, x, y):
        self.send(self.p, 1, struct.pack("<IIIII", self.now(), int(float(x)), int(float(y)), self.w, self.h)); self.send(self.p, 4)

    def button(self, b, st): self.send(self.p, 2, struct.pack("<III", self.now(), b, st)); self.send(self.p, 4)

    def axis(self, v): self.send(self.p, 3, struct.pack("<IIi", self.now(), 0, int(v * 256))); self.send(self.p, 4)

    def click(self, x, y, b=0x110):
        self.move(float(x) - 1, y); time.sleep(.05); self.move(x, y); time.sleep(.12)
        self.button(b, 1); time.sleep(.06); self.button(b, 0); time.sleep(.1)


MODS = {"meta": "logo", "ctrl": "ctrl", "alt": "alt", "shift": "shift"}
NAMES = {"esc": "Escape", "enter": "Return", "tab": "Tab", "backspace": "BackSpace", "space": "space", "delete": "Delete",
         "up": "Up", "down": "Down", "left": "Left", "right": "Right", "home": "Home", "end": "End"}


def key(combo):
    *mods, k = combo.split("+")
    args = [a for m in mods for a in ("-M", MODS[m.lower()])]
    args += ["-P", "Super_L", "-p", "Super_L"] if k.lower() == "meta" else ["-k", NAMES.get(k.lower(), k)]
    subprocess.run(["wtype", *args, *[a for m in mods for a in ("-m", MODS[m.lower()])]], check=True)


def shot(path, *crop):
    geo = ["-g", "{},{} {}x{}".format(*crop)] if crop else []
    subprocess.run(["grim", *geo, path], check=True, timeout=20); print(path)


def size():
    import re
    out = subprocess.run(["wlr-randr"], capture_output=True, text=True).stdout
    w, h = map(int, re.search(r"(\d+)x(\d+) px[^\n]*current", out).groups()); sc = float(re.search(r"Scale: ([\d.]+)", out)[1])
    return int(w / sc), int(h / sc)


wl, cmd = None, []
for a in sys.argv[1:] + [","]:
    if a != ",": cmd.append(a); continue
    if not cmd: continue
    op, args = cmd[0], cmd[1:]; cmd = []
    if op == "shot": shot(*args)
    elif op == "wait": time.sleep(float(args[0]))
    elif op == "key": key(args[0])
    elif op == "type": subprocess.run(["wtype", "-d", "12", args[0]], check=True)
    else:
        wl = wl or Wayland(*size())
        if op == "click": wl.click(args[0], args[1], 0x111 if "right" in args[2:] else 0x110)
        elif op == "double": wl.click(args[0], args[1]); wl.click(args[0], args[1])
        elif op == "move": wl.move(*args)
        elif op == "scroll": wl.move(args[0], args[1]); time.sleep(.05); wl.axis(float(args[2]))
        time.sleep(.05)
