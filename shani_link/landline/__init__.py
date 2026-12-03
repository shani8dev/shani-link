"""Moved to chrono-services (phone/landline/): one engine for every desktop.
This package and its modules are aliases of that package's, so everything
here keeps working."""
import sys

from shani_link import _services

_pkg = _services.module("landline")
for _name in ("media", "provision", "sip", "ua", "video"):
    sys.modules[f"{__name__}.{_name}"] = _services.module(f"landline.{_name}")
sys.modules[__name__] = _pkg
