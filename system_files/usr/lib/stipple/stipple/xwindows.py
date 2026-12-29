"""Notice when a program shows its first window. Windows programs always talk to X11, also under Wayland."""
from __future__ import annotations

import time


def _windows(screen, listed: int) -> dict[int, object]:
    from Xlib import X
    found = screen.root.get_full_property(listed, X.AnyPropertyType)
    if found and found.value: return {int(i): None for i in found.value}
    out = {}
    for child in screen.root.query_tree().children:
        look = child.get_attributes()
        if look.map_state == X.IsViewable and not look.override_redirect: out[child.id] = None
    return out


def wait_for_new(stop, limit: float = 900) -> str:
    """Wait for a window that was not there before. Returns its class, or "" when there is none in time or stop() says so."""
    try:
        from Xlib import display
        screen_of = display.Display()
    except Exception:                                       # no X11 here at all
        return ""
    try:
        screen, listed = screen_of.screen(), screen_of.intern_atom("_NET_CLIENT_LIST")
        before, end = set(_windows(screen, listed)), time.monotonic() + limit
        while time.monotonic() < end and not stop():
            time.sleep(0.35)
            for ident in set(_windows(screen, listed)) - before:
                window = screen_of.create_resource_object("window", ident)
                try: kind, size = window.get_wm_class(), window.get_geometry()
                except Exception: continue                  # gone again
                if kind and size.width > 40 and size.height > 40: return kind[1] or kind[0]
        return ""
    except Exception:
        return ""
    finally:
        try: screen_of.close()
        except Exception: pass
