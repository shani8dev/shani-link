"""Moved to chrono-services (phone/incoming_call.py): one engine for every desktop.
This name is an alias of that module, so everything here keeps working."""
import sys

from shani_link import _services

sys.modules[__name__] = _services.module("incoming_call")
