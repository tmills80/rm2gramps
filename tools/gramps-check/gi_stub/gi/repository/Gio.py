"""Stub ``gi.repository.Gio`` submodule."""

from .._stubcore import _StubBase, _StubMeta  # noqa: F401

SimpleActionGroup = _StubMeta("SimpleActionGroup", (_StubBase,), {})
SimpleAction = _StubMeta("SimpleAction", (_StubBase,), {})
Menu = _StubMeta("Menu", (_StubBase,), {})
MenuItem = _StubMeta("MenuItem", (_StubBase,), {})


def __getattr__(name):
    """Any other Gio name resolves to a permissive placeholder."""
    if name.startswith("__"):
        raise AttributeError(name)
    return _StubMeta(name, (_StubBase,), {})
