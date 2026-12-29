#!/usr/bin/python3
"""Sits between Plasma and the bench's window manager and adds the KDE-only "screen order" message Plasma waits for.

Test bench only: the real OS runs KWin, which speaks this itself.
usage: wl-relay.py UPSTREAM_SOCKET NEW_SOCKET OUTPUT_NAME
"""
import array, os, select, socket, struct, sys, threading

RUN = os.environ["XDG_RUNTIME_DIR"]
UP, NEW, OUTPUT = sys.argv[1:4]
FAKE, HOST = b"kde_output_order_v1", b"wp_single_pixel_buffer_manager_v1"   # HOST: a harmless real object to borrow an id from
FAKE_NAME = 0xfff00001


def string(b):
    b += b"\0"; return struct.pack("<I", len(b)) + b + b"\0" * (-len(b) % 4)


def msg(oid, op, body=b""):
    return struct.pack("<II", oid, (8 + len(body)) << 16 | op) + body


def split(buf):
    """Whole messages from buf, and what is left over."""
    out = []
    while len(buf) >= 8:
        size = struct.unpack("<I", buf[4:8])[0] >> 16
        if size < 8 or len(buf) < size: break
        out.append(buf[:size]); buf = buf[size:]
    return out, buf


def recv(s):
    fds = array.array("i")
    data, anc, *_ = s.recvmsg(65536, socket.CMSG_LEN(28 * 4))
    for level, kind, body in anc:
        if level == socket.SOL_SOCKET and kind == socket.SCM_RIGHTS: fds.frombytes(body[:len(body) - len(body) % 4])
    return data, list(fds)


def send(s, data, fds):
    first = True
    while data:
        anc = [(socket.SOL_SOCKET, socket.SCM_RIGHTS, array.array("i", fds))] if fds and first else []
        n = s.sendmsg([data], anc); data = data[n:]; first = False
    for f in fds: os.close(f)


def serve(client):
    server = socket.socket(socket.AF_UNIX); server.connect(os.path.join(RUN, UP))
    registries, host_name, cbuf, sbuf = set(), None, b"", b""
    try:
        while True:
            for s in select.select([client, server], [], [])[0]:
                data, fds = recv(s)
                if not data: return
                if s is client:
                    msgs, cbuf = split(cbuf + data); out, back = b"", b""
                    for m in msgs:
                        oid, so = struct.unpack("<II", m[:8]); op = so & 0xffff
                        if oid == 1 and op == 1: registries.add(struct.unpack("<I", m[8:12])[0])
                        if oid in registries and op == 0 and struct.unpack("<I", m[8:12])[0] == FAKE_NAME:
                            new = struct.unpack("<I", m[-4:])[0]
                            m = msg(oid, 0, struct.pack("<I", host_name) + string(HOST) + struct.pack("<II", 1, new))
                            back += msg(new, 0, string(OUTPUT.encode())) + msg(new, 1)
                        out += m
                    if out or fds: send(server, out, fds)
                    if back: send(client, back, [])
                else:
                    msgs, sbuf = split(sbuf + data); out = b""
                    for m in msgs:
                        out += m
                        oid, so = struct.unpack("<II", m[:8])
                        if oid in registries and so & 0xffff == 0:
                            name, ln = struct.unpack("<II", m[8:16])
                            if m[16:16 + ln - 1] == HOST:
                                host_name = name; out += msg(oid, 0, struct.pack("<I", FAKE_NAME) + string(FAKE) + struct.pack("<I", 1))
                    if out or fds: send(client, out, fds)
    except (BrokenPipeError, ConnectionResetError):
        pass
    finally:
        client.close(); server.close()


path = os.path.join(RUN, NEW)
if os.path.exists(path): os.unlink(path)
l = socket.socket(socket.AF_UNIX); l.bind(path); l.listen(32)
while True:
    threading.Thread(target=serve, args=(l.accept()[0],), daemon=True).start()
