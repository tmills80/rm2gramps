# Gramps validation harness

Checks an rm2gramps export against **real Gramps** rather than by
reading the XML by eye. Gramps' own importer reports the damage when a
family's members do not refer back to it:

```
Error: family 'F0001' child 'I0002' does not refer back to the
family. Reference added.
```

and repairs the reference silently. Those messages are the signal that
an export is internally inconsistent — which is how the inverted
`<childof>` / `<parentin>` bug was found.

This is a **developer tool**, not a test dependency. The package itself
has no third-party dependencies and the test suite does not need Gramps.

## Running it

Gramps is a separate install (`pip install gramps`); it is not a
dependency of `rm2gramps`. Two interpreters are involved:

```sh
# 1. build a synthetic RootsMagic tree and export it (project env)
uv run python tools/gramps-check/make_repro.py

# 2. load the export into Gramps and report what it built (Gramps env)
python tools/gramps-check/gramps_check.py tools/gramps-check/repro.gramps
```

`gramps_check.py` accepts any `.gramps` file, so a real tree can be
checked the same way:

```sh
rm2gramps ~/research/MyTree.rmtree /tmp/my.gramps --change-ts 1700000000
python tools/gramps-check/gramps_check.py /tmp/my.gramps
```

Exit status is `0` when the tree is consistent and `1` when it is not,
so it drops straight into a script.

## What it reports

- the families as Gramps built them, with each person's gender;
- for each person, the families Gramps thinks they are a **child** of
  and the families Gramps thinks they are a **spouse** in;
- anyone who is both a child and a spouse of the same family, or
  married to their own parent;
- places that no event references, and event references to places that
  were not exported;
- Gramps' own re-export, for comparison.

## `gi_stub/`

Gramps' core imports `gi.repository.GLib` at module level even in
headless use, and PyGObject cannot be installed on Windows without a
GTK toolchain. `gi_stub/` is a minimal stand-in for the handful of
names the non-GUI code paths touch. It is placed on `sys.path` ahead of
Gramps by `gramps_check.py`; on a machine with real PyGObject, delete
the stub and the script still works.

## Files

| File | What it is |
|---|---|
| `make_repro.py` | Builds a synthetic RM 11 tree and exports it with the CLI |
| `gramps_check.py` | Imports a `.gramps` into Gramps and validates the tree |
| `gi_stub/` | Minimal PyGObject stand-in for headless Gramps |
