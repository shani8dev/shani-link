"""Moved to chrono-services (phone/landline/video.py); an alias of that module."""
import sys

from shani_link import _services

sys.modules[__name__] = _services.module("landline.video")
