"""Moved to chrono-services (phone/landline/media.py); an alias of that module."""
import sys

from shani_link import _services

sys.modules[__name__] = _services.module("landline.media")
