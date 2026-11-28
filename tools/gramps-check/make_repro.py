"""Build a synthetic RootsMagic 11 tree that exercises the export.

The scenario is the one from the bug reports: a person who is a child
in one family becomes a spouse in another family whose other parent is
their own father, plus a place that no event references.

    Family 1   father Zed (AAAAAA), mother Vic (CCCCCC), child Wren (BBBBBB)
    Family 2   father Zed (AAAAAA), mother Wren (BBBBBB)

Wren is a child of Zed and Vic, and then marries Zed. The place
"ABA - Aba Nigeria" is an RM master place: nothing references it, so
it must not reach the export.

Run with the project interpreter:

    uv run python tools/gramps-check/make_repro.py

Writes ``repro.rmtree`` and ``repro.gramps`` next to this file.
"""

from __future__ import annotations

import gzip
import pathlib
import shutil
import sqlite3
import subprocess
import sys

HERE = pathlib.Path(__file__).resolve().parent
RMTREE = HERE / "repro.rmtree"
GRAMPS = HERE / "repro.gramps"

# The full set of tables the export path touches.  The RM 11 schema has
# 33 tables; only the ones rm2gramps actually queries are needed here,
# and only the columns those queries select.
SCHEMA = """
CREATE TABLE ConfigTable (RecID INTEGER, RecType INTEGER, Title TEXT,
                          DataRec BLOB, UTCModDate FLOAT);
CREATE TABLE PersonTable (PersonID INTEGER PRIMARY KEY, UniqueID TEXT,
                          Sex INTEGER, Living INTEGER, IsPrivate INTEGER,
                          Note TEXT);
CREATE TABLE NameTable (NameID INTEGER PRIMARY KEY, OwnerID INTEGER,
                        Surname TEXT, Given TEXT, Prefix TEXT,
                        Suffix TEXT, Nickname TEXT, NameType INTEGER,
                        SortDate BIGINT, IsPrimary INTEGER,
                        Sentence TEXT, BirthYear INTEGER);
CREATE TABLE EventTable (EventID INTEGER PRIMARY KEY,
                         EventType INTEGER, OwnerType INTEGER,
                         OwnerID INTEGER, PlaceID INTEGER, Date TEXT,
                         SortDate BIGINT, IsPrimary INTEGER,
                         Sentence TEXT, Details TEXT, Note TEXT);
CREATE TABLE PlaceTable (PlaceID INTEGER PRIMARY KEY, Name TEXT, Note TEXT);
CREATE TABLE FactTypeTable (FactTypeID INTEGER PRIMARY KEY, Name TEXT);
CREATE TABLE FamilyTable (FamilyID INTEGER PRIMARY KEY,
                          FatherID INTEGER, MotherID INTEGER, ChildID INTEGER,
                          Note TEXT);
CREATE TABLE ChildTable (RecID INTEGER PRIMARY KEY, ChildID INTEGER,
                         FamilyID INTEGER, RelFather INTEGER,
                         RelMother INTEGER, ChildOrder INTEGER);
CREATE TABLE SourceTable (SourceID INTEGER PRIMARY KEY, Name TEXT,
                          IsPrivate INTEGER, ActualText TEXT,
                          RefNumber TEXT, Comments TEXT);
CREATE TABLE CitationTable (CitationID INTEGER PRIMARY KEY, SourceID INTEGER,
                             RefNumber TEXT, ActualText TEXT,
                             ShortFootnote TEXT, Footnote TEXT,
                             Bibliography TEXT, Comments TEXT);
CREATE TABLE CitationLinkTable (RecID INTEGER PRIMARY KEY, CitationID INTEGER,
                                 OwnerType INTEGER, OwnerID INTEGER,
                                 SortOrder INTEGER);
CREATE TABLE AddressTable (AddressID INTEGER PRIMARY KEY, Name TEXT,
                           Street1 TEXT, City TEXT, State TEXT, Zip TEXT,
                           Country TEXT, Phone1 TEXT, Email TEXT, URL TEXT);
CREATE TABLE AddressLinkTable (RecID INTEGER PRIMARY KEY, AddressID INTEGER,
                                OwnerType INTEGER, OwnerID INTEGER);
CREATE TABLE MultimediaTable (MediaID INTEGER PRIMARY KEY, MediaFile TEXT,
                              MediaPath TEXT, URL TEXT, MediaType INTEGER,
                              Description TEXT);
CREATE TABLE MediaLinkTable (RecID INTEGER PRIMARY KEY, MediaID INTEGER,
                              OwnerType INTEGER, OwnerID INTEGER);
"""


def build_rmtree() -> None:
    if RMTREE.exists():
        RMTREE.unlink()
    con = sqlite3.connect(RMTREE)
    cur = con.cursor()
    cur.executescript(SCHEMA)
    cur.execute(
        "INSERT INTO ConfigTable VALUES (1, 1, '', ?, 0)",
        (
            b"<Root><Version>11000</Version><STVersion>700</STVersion>"
            b"<UniqueID>FAKE-UUID</UniqueID><RootPerson>1</RootPerson></Root>",
        ),
    )
    # 1 = Zed (father), 2 = Wren (child, then mother), 3 = Vic (mother).
    # RM stores Sex as 0 = male, 1 = female, 2 = unknown.
    for pid, uid, sex in ((1, "synth-1", 0), (2, "synth-2", 1), (3, "synth-3", 2)):
        cur.execute(
            "INSERT INTO PersonTable (PersonID, UniqueID, Sex, Living, "
            "IsPrivate, Note) VALUES (?, ?, ?, 0, 0, '')",
            (pid, uid, sex),
        )
    for nid, owner, surname, given, sex in (
        (10, 1, "AAAAAA", "Zed", 1),
        (20, 2, "BBBBBB", "Wren", 2),
        (30, 3, "CCCCCC", "Vic", 0),
    ):
        cur.execute(
            "INSERT INTO NameTable (NameID, OwnerID, Surname, Given, Prefix, "
            "Suffix, Nickname, NameType, SortDate, IsPrimary, Sentence, BirthYear) "
            "VALUES (?, ?, ?, ?, '', '', '', 0, 1, 1, ?, 0)",
            (nid, owner, surname, given, f"{given} {surname}"),
        )
    # Family 1: Zed + Vic, with Wren as their child.
    cur.execute(
        "INSERT INTO FamilyTable (FamilyID, FatherID, MotherID, ChildID, Note) "
        "VALUES (1, 1, 3, 0, '')"
    )
    cur.execute("INSERT INTO ChildTable VALUES (1, 2, 1, 1, 1, 1)")
    # Family 2: Zed + Wren.  Wren marries her own father.
    cur.execute(
        "INSERT INTO FamilyTable (FamilyID, FatherID, MotherID, ChildID, Note) "
        "VALUES (2, 1, 2, 0, '')"
    )
    # Places: "Aba" is referenced by a birth event; "ABA - Aba Nigeria" is
    # an RM master place that nothing references.
    cur.execute("INSERT INTO PlaceTable (PlaceID, Name, Note) VALUES (1, 'Aba', '')")
    cur.execute(
        "INSERT INTO PlaceTable (PlaceID, Name, Note) "
        "VALUES (2, 'ABA - Aba Nigeria', '')"
    )
    cur.execute(
        "INSERT INTO FactTypeTable (FactTypeID, Name) VALUES (1, 'Birth')"
    )
    cur.execute(
        "INSERT INTO EventTable (EventID, EventType, OwnerType, OwnerID, "
        "PlaceID, Date, SortDate, IsPrimary, Sentence, Details, Note) "
        "VALUES (100, 1, 0, 1, 1, '1 JAN 1900', 1, 1, '', '', '')"
    )
    con.commit()
    con.close()


def export() -> None:
    """Run the rm2gramps CLI over the tree we just built."""
    exe = pathlib.Path(sys.executable).parent / (
        "rm2gramps.exe" if sys.platform == "win32" else "rm2gramps"
    )
    if not exe.exists():
        raise SystemExit(
            f"{exe} not found — run this with the project interpreter "
            f"(uv run python tools/gramps-check/make_repro.py)"
        )
    subprocess.run(
        [str(exe), str(RMTREE), str(GRAMPS), "--change-ts", "1700000000"],
        check=True,
    )


def main() -> None:
    build_rmtree()
    export()
    print(f"wrote {RMTREE}")
    print(f"wrote {GRAMPS}")
    print()
    print(gzip.decompress(GRAMPS.read_bytes()).decode("utf-8"))


if __name__ == "__main__":
    main()
