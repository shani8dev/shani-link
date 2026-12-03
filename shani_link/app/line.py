"""The JioFiber landline, as the app reaches it: a client of the service.

The line itself - provisioning, SIP, the call's audio and video - runs in
shani-link's service (dev.shani.Phone on the session bus, /dev/shani/Phone/Landline)
so it rings with every window closed. The Phone page talks to it through this
module and never through the engine, so closing the app never hangs up a call.

A failure the service reports comes back as a RuntimeError (or ProvisionError
for setting up) carrying the service's own sentence.
"""
from __future__ import annotations

import json
import logging
import socket
import struct
import threading
from typing import Callable

logger = logging.getLogger(__name__)

BUS_NAME = "dev.shani.Phone"
PATH = "/dev/shani/Phone/Landline"
IFACE = "dev.shani.Phone.Landline"


class ProvisionError(RuntimeError):
    """Setting the line up failed (the router or the code said no)."""


def _bus():
    from gi.repository import Gio
    return Gio.bus_get_sync(Gio.BusType.SESSION, None)


def _call(method: str, args=None, sig: str = "", timeout_ms: int = 5000, error=RuntimeError):
    """One call to the line; the service's own sentence on failure."""
    from gi.repository import Gio, GLib
    params = GLib.Variant(f"({sig})", tuple(args)) if sig else None
    try:
        reply = _bus().call_sync(BUS_NAME, PATH, IFACE, method, params, None,
                                 Gio.DBusCallFlags.NONE, timeout_ms, None)
    except GLib.Error as exc:
        msg = exc.message.split(": ", 1)[-1] if "dev.shani.Phone.Error" in exc.message else \
            "The phone line service (shani-link) is not running."
        raise error(msg) from None
    out = reply.unpack() if reply is not None else ()
    return out[0] if out else None


def _quiet(method: str, default, *a, **kw):
    try:
        return _call(method, *a, **kw)
    except RuntimeError:
        return default


# --- setting up, once ----------------------------------------------------------

def is_set_up() -> bool:
    return bool(_quiet("IsSetUp", False))


def setup_start(host: str = "") -> str:
    return _call("SetupStart", [host], "s", timeout_ms=60000, error=ProvisionError)


def setup_finish(code: str) -> str:
    return _call("SetupFinish", [code], "s", timeout_ms=60000, error=ProvisionError)


def forget() -> None:
    _call("Forget")


def enabled() -> bool:
    return bool(_quiet("Enabled", False))


def set_enabled(on: bool) -> None:
    _call("SetEnabled", [bool(on)], "b")


# --- the line's life: the service's, not the app's ---------------------------

def ready() -> bool:
    return bool(_quiet("Ready", False))


def status() -> str:
    return _quiet("Status", "The phone line service (shani-link) is not running.")


# --- calls ---------------------------------------------------------------------

def dial_user(number: str) -> str:
    """The user part to dial: Indian numbers in +91 form, as the line expects."""
    digits = "".join(ch for ch in number if ch.isdigit() or ch in "+*#")
    if len(digits) == 11 and digits.startswith("0"):
        return "+91" + digits[1:]
    if len(digits) == 10 and digits[0] in "6789":
        return "+91" + digits
    return digits


def dial(number: str) -> str:
    return _call("Dial", [number], "s")


def answer() -> None:
    _call("Answer")


def hangup() -> None:
    _call("Hangup")


def dtmf(digit: str) -> bool:
    return bool(_call("Dtmf", [digit], "s"))


def set_muted(on: bool) -> bool:
    return bool(_quiet("SetMuted", False, [bool(on)], "b"))


def muted() -> bool:
    return bool(_quiet("Muted", False))


def in_call() -> bool:
    return bool(_quiet("InCall", False))


def hold() -> bool:
    return bool(_call("Hold"))


def swap() -> bool:
    return bool(_call("Swap"))


def merge() -> bool:
    return bool(_call("Merge"))


def calls() -> list:
    """Every live call as an object with `number`, `name`, `state`, `held` and
    `outgoing` - the shape the Phone page reads (`c.state`, `c.held`)."""
    from types import SimpleNamespace
    out = []
    for item in json.loads(_quiet("Calls", "[]") or "[]"):
        if isinstance(item, dict):
            out.append(SimpleNamespace(number=item.get("number", ""), name=item.get("name", ""),
                                       state=item.get("state", ""), held=bool(item.get("held")),
                                       outgoing=bool(item.get("outgoing"))))
    return out


def history() -> "list[dict]":
    return json.loads(_quiet("History", "[]") or "[]")


def resolve_name(name: str) -> str:
    return _quiet("ResolveName", "", [name], "s")


def cache_contacts(book: list) -> None:
    _quiet("CacheContacts", None, [json.dumps(book, default=str)], "s")


def video_available() -> bool:
    return bool(_quiet("VideoAvailable", False))


# --- what happens on the line, and its picture ---------------------------------

def listen(callback: Callable[..., None]) -> Callable[[], None]:
    """`callback(kind, **info)` for every event on the line (the service's
    Event signal). Returns the unsubscribe."""
    from gi.repository import Gio
    bus = _bus()

    def on_signal(_conn, _sender, _path, _iface, _signal, params):
        kind, info = params.unpack()
        try:
            callback(kind, **json.loads(info or "{}"))
        except Exception:  # noqa: BLE001
            logger.debug("landline listener failed", exc_info=True)
    sid = bus.signal_subscribe(BUS_NAME, IFACE, "Event", PATH, None, Gio.DBusSignalFlags.NONE, on_signal)
    return lambda: bus.signal_unsubscribe(sid)


def video_sink(sink: Callable[[bytes, int, int], None]) -> Callable[[], None]:
    """`sink(rgb24, width, height)` for every picture the line decodes, read
    from shani-link's video socket on a thread of its own (the same rule as
    before: anything GTK-shaped marshals onto the main loop itself)."""
    stop = threading.Event()

    def read_all(conn: socket.socket, n: int) -> bytes:
        buf = b""
        while len(buf) < n and not stop.is_set():
            chunk = conn.recv(n - len(buf))
            if not chunk:
                raise ConnectionError
            buf += chunk
        return buf

    def run():
        try:
            path = _call("VideoSocket")
            with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as conn:
                conn.connect(path)
                while not stop.is_set():
                    w, h, n = struct.unpack(">III", read_all(conn, 12))
                    sink(read_all(conn, n), w, h)
        except (OSError, ConnectionError, RuntimeError, struct.error):
            logger.debug("landline: no picture from shani-link", exc_info=True)
    threading.Thread(target=run, daemon=True, name="landline-video").start()
    return stop.set
