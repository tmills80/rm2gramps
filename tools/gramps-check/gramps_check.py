"""Load a .gramps export into real Gramps and report the tree it builds.

This is the ground-truth check. Rather than reading the XML by eye,
hand the file to Gramps' own importer, ask Gramps what tree it built,
and let Gramps re-export it.

Gramps itself reports the damage: when a family's members do not refer
back to it, its importer prints

    Error: family 'F0001' child 'I0002' does not refer back to the
    family. Reference added.

and repairs the reference. Those messages are the signal that the
export is internally inconsistent.

Usage — with an interpreter that has Gramps installed:

    python tools/gramps-check/gramps_check.py [file.gramps]

Defaults to ``repro.gramps`` next to this script (see
``make_repro.py``). On Windows, Gramps needs PyGObject, which the
``gi_stub/`` directory next to this script stands in for.
"""

from __future__ import annotations

import pathlib
import shutil
import sys
import xml.etree.ElementTree as ET

# The PyGObject stub must come before Gramps is imported.
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent / "gi_stub"))

from gramps.gen.db.utils import make_database  # noqa: E402
from gramps.gen.user import User  # noqa: E402
from gramps.plugins.export.exportxml import export_data  # noqa: E402
from gramps.plugins.importer.importxml import importData  # noqa: E402

HERE = pathlib.Path(__file__).resolve().parent
GRAMPS_NS = "http://gramps-project.org/xml/1.7.2/"
DBID = "sqlite"


def noop(*args, **kwargs):
    return None


def open_db(dbdir: pathlib.Path):
    dbdir.mkdir(parents=True, exist_ok=True)
    db = make_database(DBID)
    db.load(str(dbdir), noop)
    return db


def name_of(db, handle) -> str:
    if not handle:
        return "(none)"
    person = db.get_person_from_handle(handle)
    if person is None:
        return f"(dangling {handle})"
    name = person.get_primary_name()
    if name is None:
        return handle
    return f"{name.get_surname()} {name.get_first_name()}".strip() or handle


def fam_label(db, family_handle) -> str:
    return db.get_family_from_handle(family_handle).get_gramps_id()


def check_xml_references(gramps_file: pathlib.Path) -> int:
    """Check the raw XML for dangling or unreferenced place references."""
    print("-" * 72)
    print("RAW XML: place references")
    print("-" * 72)
    import gzip

    raw = gramps_file.read_bytes()
    if raw[:2] == b"\x1f\x8b":
        raw = gzip.decompress(raw)
    root = ET.fromstring(raw)
    places = root.findall(f"{{{GRAMPS_NS}}}places/{{{GRAMPS_NS}}}placeobj")
    place_handles = {p.get("handle") for p in places}
    referenced = {
        ev.find(f"{{{GRAMPS_NS}}}place").get("hlink")
        for ev in root.findall(f"{{{GRAMPS_NS}}}events/{{{GRAMPS_NS}}}event")
        if ev.find(f"{{{GRAMPS_NS}}}place") is not None
    }
    problems = 0
    for hlink in sorted(referenced - place_handles):
        print(f"INVALID: an event references a place that was not exported: {hlink}")
        problems += 1
    for hlink in sorted(place_handles - referenced):
        name = next(
            (p.find(f"{{{GRAMPS_NS}}}ptitle").text
             for p in places
             if p.get("handle") == hlink
             and p.find(f"{{{GRAMPS_NS}}}ptitle") is not None),
            hlink,
        )
        print(f"INVALID: exported a place nothing references: {name} ({hlink})")
        problems += 1
    if not problems:
        print(
            f"OK: {len(places)} places, every one referenced by an event, "
            f"every reference resolves."
        )
    return problems


def main() -> int:
    user = User()
    gramps_file = pathlib.Path(
        sys.argv[1] if len(sys.argv) > 1 else HERE / "repro.gramps"
    ).resolve()
    if not gramps_file.is_file():
        raise SystemExit(f"{gramps_file} not found")
    dbdir = HERE / "gramps-db"

    print("=" * 72)
    print(f"IMPORTING {gramps_file.name} INTO GRAMPS")
    print("=" * 72)

    if dbdir.exists():
        shutil.rmtree(dbdir)
    db = open_db(dbdir)
    importData(db, str(gramps_file), user)
    db.close()

    # Re-open the tree Gramps just built; do NOT import a second time.
    db = open_db(dbdir)

    people = {}
    for handle in db.get_person_handles():
        people[handle] = db.get_person_from_handle(handle)

    print()
    print("-" * 72)
    print("FAMILIES AS GRAMPS BUILT THEM")
    print("-" * 72)
    for handle in db.get_family_handles():
        family = db.get_family_from_handle(handle)
        print(f"Family {family.get_gramps_id()}:")
        print(f"    father: {name_of(db, family.get_father_handle())}")
        print(f"    mother: {name_of(db, family.get_mother_handle())}")
        children = [
            name_of(db, cref.ref) for cref in family.get_child_ref_list()
        ]
        print(f"    children: {', '.join(children) if children else '(none)'}")

    print()
    print("-" * 72)
    print("PERSONS: WHERE GRAMPS THINKS THEY ARE A CHILD / A SPOUSE")
    print("-" * 72)
    for handle, person in people.items():
        child_of = [fam_label(db, h) for h in person.get_parent_family_handle_list()]
        spouse_in = [fam_label(db, h) for h in person.get_family_handle_list()]
        print(f"{name_of(db, handle)}  [gender: {person.gender}]")
        print(f"    child of   : {', '.join(child_of) if child_of else '(none)'}")
        print(f"    spouse in  : {', '.join(spouse_in) if spouse_in else '(none)'}")

    print()
    print("-" * 72)
    print("VALIDATION")
    print("-" * 72)
    problems = 0
    for handle, person in people.items():
        label = name_of(db, handle)
        child_of = set(person.get_parent_family_handle_list())
        spouse_in = set(person.get_family_handle_list())

        for fh in sorted(child_of & spouse_in):
            print(
                f"INVALID: {label} is listed as a child AND a spouse of "
                f"family {fam_label(db, fh)}"
            )
            problems += 1

        my_parents = set()
        for fh in child_of:
            family = db.get_family_from_handle(fh)
            for parent_handle in (
                family.get_father_handle(),
                family.get_mother_handle(),
            ):
                if parent_handle:
                    my_parents.add(parent_handle)

        for fh in spouse_in:
            family = db.get_family_from_handle(fh)
            for parent_handle in (
                family.get_father_handle(),
                family.get_mother_handle(),
            ):
                if parent_handle and parent_handle == handle:
                    continue
                if parent_handle and parent_handle in my_parents:
                    print(
                        f"INVALID: {label} is married to their own parent "
                        f"{name_of(db, parent_handle)} "
                        f"(family {fam_label(db, fh)})"
                    )
                    problems += 1

    problems += check_xml_references(gramps_file)

    if problems == 0:
        print()
        print("OK: no self-contradictory family relationships found.")

    print()
    print("-" * 72)
    print("GRAMPS RE-EXPORT (what Gramps itself writes back out)")
    print("-" * 72)
    reexport = HERE / "gramps-roundtrip.gramps"
    export_data(db, str(reexport), user)
    db.close()
    print(f"wrote {reexport}")

    return 0 if problems == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
