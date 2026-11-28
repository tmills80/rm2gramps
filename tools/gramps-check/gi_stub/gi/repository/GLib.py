"""Stub ``gi.repository.GLib`` submodule."""

from .._stubcore import GLib as _GLib  # noqa: F401
from .._stubcore import _StubBase, _StubMeta  # noqa: F401

Variant = _StubMeta("Variant", (_StubBase,), {})
VariantType = _StubMeta("VariantType", (_StubBase,), {})
SOURCE = _StubMeta("SOURCE", (_StubBase,), {})


def markup_escape_text(text, *args):
    """GLib's markup_escape_text escapes &, < and >."""
    return (
        text.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
    )


def __getattr__(name):
    """Any other GLib name resolves to a permissive placeholder."""
    if name.startswith("__"):
        raise AttributeError(name)
    return _StubMeta(name, (_StubBase,), {})
