"""Minimal PyGObject stub so Gramps' non-GUI core can run on Windows.

PyGObject needs a GTK toolchain, which is not installable here, but
``gramps.gen.const`` imports ``gi.repository.GLib`` at module level for
its XDG directory lookups and the XML exporter pulls in the GUI option
box module.

This stub provides the handful of names those code paths touch.  Any
GTK-specific attribute resolves to a permissive placeholder class, so
Gramps' own ``except ImportError`` guards behave as they would without
GTK.
"""


def require_version(*args, **kwargs):
    """No-op: there is no typelib to version-check against."""
    return None


def check_version(*args, **kwargs):
    return None


def get_required_version(*args, **kwargs):
    return None


class Repository:
    """Placeholder for ``gi.Repository`` (typelib registry)."""

    def __getattr__(self, name):
        return None

    @staticmethod
    def get_default():
        return None
