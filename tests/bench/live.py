#!/usr/bin/python3
"""Test bench only (in the bench): talks to the virtual PC that live.sh started.

    live.py shot NAME                a picture, /shots/NAME.png
    live.py run SECONDS COMMAND      as root, prints what it says
    live.py key KEYS…                like ret, meta_l, ctrl-alt-f2
    live.py type TEXT                on the English keyboard
    live.py click X Y [right|double], move X Y
Several can be put behind each other with a comma as a separate word: live.py click 100 200 , sleep 2 , shot a
"""
import json
import pathlib
import re
import socket
import sys
import time

sys.dont_write_bytecode = True
W = pathlib.Path("/var/bench/live"); WIDTH, HEIGHT = map(int, (W / "size").read_text().split())
PLAIN = {" ": "spc", "-": "minus", "=": "equal", "/": "slash", ".": "dot", ",": "comma", ";": "semicolon", "'": "apostrophe", "`": "grave_accent", "[": "bracket_left", "]": "bracket_right", "\\": "backslash", "\n": "ret"}
ABOVE = dict(zip('!@#$%^&*()_+{}|:"<>?~', "1 2 3 4 5 6 7 8 9 0 minus equal bracket_left bracket_right backslash semicolon apostrophe comma dot slash grave_accent".split()))


class PC:
    def __init__(self):
        self.s = socket.socket(socket.AF_UNIX); self.s.settimeout(60); self.s.connect(str(W / "q")); self.f = self.s.makefile("rw"); self.f.readline(); self.do("qmp_capabilities")
    def do(self, what, **args):
        self.f.write(json.dumps({"execute": what, "arguments": args}) + "\n"); self.f.flush()
        while True:
            answer = json.loads(self.f.readline() or '{"error": "gone"}')
            if "error" in answer: print(what, answer["error"])
            if "return" in answer or "error" in answer: return answer
    def key(self, name): self.do("send-key", keys=[{"type": "qcode", "data": k} for k in name.split("-")]); time.sleep(0.08)
    def type(self, text):
        for c in text: self.key(PLAIN.get(c) or ("shift-" + ABOVE[c] if c in ABOVE else "shift-" + c.lower() if c.isupper() else c))
    def move(self, x, y): self.do("input-send-event", events=[{"type": "abs", "data": {"axis": a, "value": int(v * 32767 / (n - 1))}} for a, v, n in (("x", int(x), WIDTH), ("y", int(y), HEIGHT))]); time.sleep(0.1)
    def click(self, x, y, how="left"):
        self.move(x, y); time.sleep(0.3)
        for _ in range(2 if how == "double" else 1):
            for down in (True, False): self.do("input-send-event", events=[{"type": "btn", "data": {"button": "right" if how == "right" else "left", "down": down}}]); time.sleep(0.08)
    def shot(self, name): self.do("screendump", filename=f"/var/bench/live/{name}.png", format="png"); pathlib.Path(f"/shots/{name}.png").write_bytes((W / f"{name}.png").read_bytes())


def run(seconds, command):
    s = socket.socket(socket.AF_UNIX); s.connect(str(W / "shell")); s.settimeout(1); mark = f"done{time.time_ns()}"; got = b""; end = time.time() + float(seconds)
    s.sendall(f" stty -echo cols 250; export PAGER= SYSTEMD_COLORS=0 TERM=dumb; echo; echo be''gin{mark}; {command}\n echo {mark[:4]}''{mark[4:]}\n".encode())
    while time.time() < end and f"\n{mark}".encode() not in got:
        try: got += s.recv(65536)
        except TimeoutError: pass
    text = re.sub(r"\x1b\[[0-9;?]*[a-zA-Z]|\x1b\][^\x07\x1b]*(\x07|\x1b\\)|\r", "", got.decode("utf-8", "replace")); text = text.split(f"begin{mark}\n", 1)[-1]
    print(text.split(f"\n{mark}")[0].removeprefix(mark) if mark in text else text + "\n(no end yet)")


def main(words):
    pc = None; step = []
    for w in [*words, ","]:
        if w != ",": step.append(w); continue
        if not step: continue
        what, *rest = step; step = []
        if what == "sleep": time.sleep(float(rest[0]))
        elif what == "run": run(rest[0], " ".join(rest[1:]))
        else:
            pc = pc or PC()
            if what == "key":
                for k in rest: pc.key(k)
            elif what == "type": pc.type(" ".join(rest))
            else: getattr(pc, what)(*rest)


if __name__ == "__main__": main(sys.argv[1:])
