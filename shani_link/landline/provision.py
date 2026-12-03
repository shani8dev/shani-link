"""Moved to chrono-services (phone/landline/provision.py); an alias of that module."""
import sys

from shani_link import _services

sys.modules[__name__] = _services.module("landline.provision")
