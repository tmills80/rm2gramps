# AGENTS.md — rm2gramps

## What this is

**rm2gramps** converts RootsMagic 11 `.rmtree` SQLite databases into
Gramps XML `.gramps` files. Read-only on the input.

This repository used to live inside the `genealogy_tools` workspace, at
`tools/rm2gramps/`. It now stands alone. The house style below is
inherited from that workspace and is unchanged; only the *Layout* and
the *Sibling repository* sections are specific to this project.

Everything here should be **evidence-grade** — the kind of code that
gets cited in a research note, run against real records, and audited
later when a conclusion is challenged.

Optimise for: **correctness, traceability, reproducibility of evidence,
and clean hand-off to other researchers**. Optimise against: clever
abstractions, clever frameworks, "scale," premature packaging.

## Sibling repository

`rmread` is a **separate repository** and a hard runtime dependency. It
owns the read-only RootsMagic SQLite reader, the RootsMagic markup
dialect (`rmread.rmtext`), and the RM 11 schema reference
(`docs/rm11-schema.md` in *that* repository — the single source of
truth for column names, FactType IDs, and link-table semantics).

Neither repository copies the other's schema knowledge. When you change
something that the schema doc records, change it there too.

The two are expected to sit side by side:

```
~/projects/
├── rmread/
└── rm2gramps/
```

`rmread` is not on PyPI, so `[tool.uv.sources]` in `pyproject.toml`
resolves it from `../rmread`. Delete that block once `rmread` is
published.

## Setup commands

`uv` drives everything, from the repository root. The tool installs
from `src/`; `rmread` resolves from the sibling checkout — see
*Sibling repository* above.

- Install dependencies: `uv sync --all-extras`
- Run the CLI: `uv run rm2gramps --help`
- Run the tests: `uv run pytest tests/ -q`

There is **no linter and no type checker** configured — no ruff,
mypy, flake8 or black. `pytest` is the only gate on a change. Don't
add a lint step to a pull request without adding the configuration
that backs it.

The CLI exits `0` on success and `2` on an input / IO error (file
missing, schema rejection, write failure).

## House style

- **Plain Python 3.12+**, standard library first. Reach for a
  third-party package only when the standard library genuinely cannot do
  the job.
- **One script per concern.** Don't build a framework until four scripts
  need the same code — then factor it, not before.
- **Files are evidence.** Every output that names a person, date, or
  place must carry a source citation (archive, series, volume,
  folio/image, reference) next to the claim, not as a footnote. See
  [`references/evidence-discipline.md`](references/evidence-discipline.md)
  for what that means in practice.
- **No silent failure.** If a script produces no result, say so. If it
  picks between multiple plausible interpretations, surface them —
  never paper over.

## Conventions for code

- Type hints on public function signatures. Narrow types beat broad
  ones.
- Functions take **paths and parameters explicitly**; no implicit
  globals, no hidden state.
- CLI entry points use `argparse` with `--help` that documents every
  flag.
- Errors raise with context. `raise ValueError(f"line {lineno}: …")`,
  not bare `raise ValueError`.
- Tests live next to the code they test, named `test_*.py`.

## Testing

- Run: `uv run pytest tests/ -q`
- 220 tests: 155 run without the sample database, 65 are skipped
  until the fixture is available

`SampleTree.rmtree` (RM 11, 4.6 MB) sits at the repository root and is
gitignored. Tests that need it **skip** rather than fail when it is
absent — a fresh clone without the fixture is a normal state, not a
broken one. Point `RM_SAMPLE_TREE` at another file to override the
auto-detection:

```sh
RM_SAMPLE_TREE=/path/to/SampleTree.rmtree uv run pytest tests/ -q
```

On PowerShell: `$env:RM_SAMPLE_TREE = 'C:\path\to\SampleTree.rmtree'`.

The export is checked against Gramps' own **DTD**, not an XSD. The
DTD is vendored at `tests/data/grampsxml.dtd` (Gramps is GPL — see
the license header) and matched by `tests/grampsdtd.py`, a stdlib
content-model checker; `tests/test_grampsdtd.py` asserts that the
checker *rejects* known-bad shapes, so the checker itself is
trustworthy. `tests/test_schema.py` pins `schema_order.CHILD_ORDER`
against that same DTD — see *Architecture rules*.

There is **no CI workflow**, so nothing runs the suite for you. Run
`uv run pytest tests/ -q` before opening a pull request.

New fixtures follow the synthetic-data conventions: a six-or-more
identical-letter surname (`AAAAAA`), a recognisable placeholder given
name (`Zoe`, `Wren`), a tagged-fake place (`FFakePlace-1`), and
`fp-` / `FAKE-UUID-` id prefixes. See
[`docs/scaffolding-context.md`](docs/scaffolding-context.md).

## Conventions for evidence handling

For anything that touches a record, read the evidence-discipline
reference and follow it. The short version:

1. **Name the copy** (local register / GRO register / certified
   certificate).
2. **Cite inline**, not at the end.
3. **Treat GEDCOM as hypothesis**, not kinship.
4. **Provenance over polish** — the source line goes next to the claim.

Full rules: [`references/evidence-discipline.md`](references/evidence-discipline.md).

## Don't

- Don't add a `requirements.txt` for a one-file script.
- Don't reach for pandas / numpy / a database to join two CSV-shaped
  lists.
- Don't write a class when a function with module-level constants will
  do.
- Don't commit raw personal data, living-people records, or anything
  under UK GDPR / PIPL constraints. Anonymise or hash before committing.
- Don't rewrite history — `git rebase` is fine locally, but the public
  branch is append-only.

## Architecture rules

The architecture is a strict **renderer / writer split**:

- *Pure renderers* (`events.py`, `people.py`, `families.py`, `places.py`,
  `citations.py`, `sources.py`, `notes.py`, `media.py`,
  `repositories.py`, `citationrefs.py`, `schema_order.py`): dataclass in
  → string out, never touch `sqlite3`. The `change` timestamp is always
  a parameter, never read from the clock.
- `writer.py` — the only module that queries the database.
  `export_database()` is one ordered pipeline: events → places → people
  → families, then citations → sources, then a chain of *injection*
  passes (`citationref`, `noteref`, `objref`, `reporef`) that rewrite the
  rendered strings.
- `xml.py` — pre-rendered strings → document bytes.

Three rules the code enforces and the tests pin:

- **Injection order matters.** Each pass seeds from the *already-injected*
  lists, not the `*_pre` originals — seeding from `_pre` silently
  discards every `<citationref>`.
- **`reorder_children()` runs last**, on every element.
  `schema_order.CHILD_ORDER` carries the DTD's per-element child
  sequence; `tests/test_schema.py` pins that table against the vendored
  `tests/data/grampsxml.dtd` so it cannot drift.
- **Note dedup key is `(type, text)`**, not text alone — sha256 of
  `f"{note_type}\0{text}"`. The same string under two Gramps note types
  is two notes.
- **Note handles are content-derived**: `_g_n` + the first 12 hex of
  that same key. A note keeps its handle across a subset export and
  across a change in note kind; the *display id* (`N0001`) is
  sequential, per-export, and must not be used to identify a note
  between two files. The key and the handle are derived in one place
  (`notes.note_key`) so they cannot drift apart.
- **RM's citation owner types 7 and 19 are person-level citations**,
  not unknown types. `rmread.linktables.CITATION_PERSON_OWNER_TYPES`
  folds them into the `Person` bucket; dropping them cost 33 links
  and left 4 citations with no owner at all. Any other owner type
  outside 0–4 is warned and skipped.
- **A `<placeobj>` exists only if an exported event references it.**
  RM's `PlaceTable` also holds *master* places — the parents in RM's
  own place hierarchy, which no event ever points at — and places left
  behind by merges. A full export that emitted the whole table created
  `<placeobj>` elements that nothing referenced ("ABA - Aba Nigeria").
  `load_places()` deliberately has no "whole table" mode, so the
  mistake cannot come back. Unreferenced `<citation>` / `<source>`
  remain expected; unreferenced places are not.
- **RM's `PersonTable.Sex` is 0 = male, 1 = female, 2 = unknown.**
  Not 0/1/2 = unknown/male/female — the schema doc claimed the
  opposite until 2026-11-27. RM's own query idiom joins `Sex = 0` to
  `FamilyTable.FatherID` (the husband) and `Sex = 1` to `MotherID`, and
  the observed 206 / 212 / 11 distribution in a 429-person tree only
  reads sensibly as 206 male, 212 female, 11 unknown. Reading it the
  other way imported every woman as a man and every man as unknown.
  The constants live in `people.py` (`SEX_MALE` / `SEX_FEMALE` /
  `SEX_UNKNOWN`); a NULL sex is unknown, never male.
- **`<childof>` and `<parentin>` are opposites, and the direction is
  load-bearing.** `<childof>` means "this person is a *child* of that
  family"; `<parentin>` means "this person is a *parent* in that
  family". They come from two different RM tables: `ChildTable` gives
  the child side, `FamilyTable.FatherID` / `MotherID` gives the parent
  side. Swapping them makes Gramps show a child married to their own
  parents — the "invalid Gramps trees" bug in v3.3, where every
  relationship in every export was inverted. The loader names say
  which side is which (`_load_families_as_child` /
  `_load_families_as_parent`), and
  `tests/test_writer.py::test_person_family_links_use_the_right_gramps_tag`
  pins the rendered tags.

## Layout

```
AGENTS.md                                  ← you are here
CLAUDE.md                                  ← Claude Code entry point
LICENSE                                    ← MIT
MANIFEST.in                                ← sdist contents (tests + DTD)
README.md                                  ← the tool's documentation
pyproject.toml                             ← package metadata
uv.lock                                    ← pinned resolution
references/evidence-discipline.md           ← sourcing rules
docs/                                      ← project-specific guides
plans/                                     ← the design record
src/rm2gramps/                             ← library code on src-layout
src/rm2gramps/cli/                         ← CLI entry points
tests/                                     ← tests next to the code
tools/gramps-check/                        ← optional dev tool: check an export against real Gramps
```

`plans/` is the design record: what was decided, what was verified, what
was deliberately deferred. A plan's "Status" line says what shipped; a
plan's *body* may describe the state before a later slice, so read the
dated "Changed" notes at the top.

Per-tool `docs/` may hold things like `scaffolding-context.md` —
domain-specific refinements of the general scaffolding conventions,
written when a project has its own (fake-data rules, schema-name
quirks, read-only belt-and-braces).

`tools/` holds developer tools that are **not** part of the package and
not test dependencies. `tools/gramps-check/` loads an export into real
Gramps and reports what Gramps built from it — the check that found the
inverted family links. Gramps is a separate install; the package itself
keeps its "standard library only" promise.

Real research data (RootsMagic `.rmtree`, Gramps XML) lives outside the
repository and is gitignored.

## When you are unsure

Ask. One short question beats guessing and rewriting.
