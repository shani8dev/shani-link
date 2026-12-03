"""Moved to chrono-services (phone/bluez_battery.py): one engine for every desktop.
This name is an alias of that module, so everything here keeps working."""
import sys

from shani_link import _services

sys.modules[__name__] = _services.module("bluez_battery")
