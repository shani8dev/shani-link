"""Where the phone engines live: chrono-services' ``phone`` package.

The engines that were ``shani_link.<name>`` are chrono-services' now (one
implementation for every desktop, run by the ``chrono-phone`` service).
``shani_link.<name>`` stays an alias of ``phone.<name>`` - the same module
object - so the window's imports keep working. The package is found at
``$CHRONO_SERVICES_LIB``, ``/usr/lib/chrono-services``, or a checkout beside
this one (``../chrono-services``).
"""

from __future__ import annotations

import importlib
import os
import sys
from pathlib import Path


def _root() -> str:
    for candidate in (os.environ.get("CHRONO_SERVICES_LIB", ""), "/usr/lib/chrono-services",
                      str(Path(__file__).resolve().parents[2] / "chrono-services")):
        if candidate and os.path.isdir(os.path.join(candidate, "phone")):
            return candidate
    raise ImportError("the phone engines are not installed (package: chrono-services)")


def module(name: str):
    """``phone.<name>``, with chrono-services on sys.path."""
    root = _root()
    if root not in sys.path:
        sys.path.insert(0, root)
    return importlib.import_module("phone." + name)
