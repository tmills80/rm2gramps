"""Shared stub types for the fake PyGObject namespace.

Gramps' GUI widget modules subclass real GTK types at import time and
read a handful of enum members off them.  These placeholders let those
modules import in a headless environment without pretending to be GTK:
any attribute resolves to a permissive placeholder class.
"""

from __future__ import annotations

import os
from pathlib import Path


class _StubMeta(type):
    """Metaclass so stub classes answer any attribute (Gtk.IconSize.MENU)."""

    def __getattr__(cls, attr):
        if attr.startswith("__"):
            raise AttributeError(attr)
        return _StubBase()


class _StubBase(metaclass=_StubMeta):
    """Permissive placeholder standing in for a GObject type."""

    def __init__(self, *args, **kwargs):
        pass

    def __getattr__(self, name):
        return _StubBase()

    def __call__(self, *args, **kwargs):
        return _StubBase()


class _StubNamespace:
    """Stands in for a whole typelib namespace (Gtk, Gdk, ...)."""

    def __init__(self, name):
        self.__name__ = name

    def __getattr__(self, attr):
        if attr.startswith("__"):
            raise AttributeError(attr)
        return _StubMeta(attr, (_StubBase,), {})


class _UserDirectory:
    DIRECTORY_PICTURES = 0
    DIRECTORY_DOWNLOAD = 1
    DIRECTORY_DOCUMENTS = 2


def _appdata(*parts):
    root = os.environ.get("APPDATA") or os.path.expanduser("~")
    return str(Path(root).joinpath(*parts))


class _GLib(metaclass=_StubMeta):
    """The slice of GLib that Gramps' headless code paths touch."""

    UserDirectory = _UserDirectory

    class Error(Exception):
        pass

    @staticmethod
    def get_user_data_dir():
        return _appdata("share")

    @staticmethod
    def get_user_config_dir():
        return _appdata("config")

    @staticmethod
    def get_user_cache_dir():
        return _appdata("cache")

    @staticmethod
    def get_user_special_dir(_which):
        return _appdata("Pictures")

    @staticmethod
    def set_prgname(name):
        return None

    @staticmethod
    def get_prgname():
        return "gramps"

    @staticmethod
    def check_version(*args):
        """Report an old-enough GLib so version-gated GTK paths stay off."""
        return False

    @staticmethod
    def markup_escape_text(text, *args):
        return text

    @staticmethod
    def get_current_time():
        return 0.0


GLib = _GLib()
Gtk = _StubNamespace("Gtk")
Gdk = _StubNamespace("Gdk")
GdkPixbuf = _StubNamespace("GdkPixbuf")
GObject = _StubNamespace("GObject")
Pango = _StubNamespace("Pango")
PangoCairo = _StubNamespace("PangoCairo")
Gio = _StubNamespace("Gio")
