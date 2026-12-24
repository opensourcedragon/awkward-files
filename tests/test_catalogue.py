"""Prove every description. New files are picked up automatically."""

import io
import json
import sys
import zipfile
from pathlib import Path
from typing import Any

import pytest
from readers import READERS

import awkward_files
from awkward_files import FORMATS, KINDS, AwkwardFile, each, find, get

MAX_FILE = 200_000
MAX_TOTAL = 3_000_000

# Where a reader doesn't do what the description asks. The tests check that each of these is still
# true, so an entry has to go once the reader changes.
DIFFERENT = {
    ("csv-blank-lines", "polars_csv"): "returns blank lines as rows of empty fields",
    ("csv-long-field", "python_csv"): "stops at 131,072 letters unless told otherwise",
    ("csv-old-mac-line-endings", "polars_csv"): "doesn't take \\r for the end of a line",
    ("xlsx-error-values", "calamine_xlsx"): "returns errors as empty cells",
    ("xlsx-missing-sheet", "openpyxl_xlsx"): "leaves the sheet out without a word",
    ("zip-repeated-name", "unzip_zip"): "extracts both to the same place, so one is lost",
}
# Valid files that only one of the readers here gets right.
ONE_READER = {"xlsx-error-values", "zip-repeated-name"}


def same(found: Any, content: Any) -> bool:
    """Whether they are equal, allowing colours to be out by 3."""
    if not (isinstance(content, dict) and "corners" in content):
        return bool(found == content)
    return (
        (found["width"], found["height"]) == (content["width"], content["height"])
        and found["corners"].keys() == content["corners"].keys()
        and all(
            abs(a - b) <= 3
            for name, colour in content["corners"].items()
            for a, b in zip(found["corners"][name], colour, strict=True)
        )
    )


@each(valid=True)
def test_valid_files_read_as_described(awkward_file: AwkwardFile) -> None:
    right = 0
    for reader in READERS[awkward_file.format]:
        if (awkward_file.id, reader.__name__) in DIFFERENT:
            try:
                found = reader(awkward_file.data, awkward_file.read_with)
            except Exception:
                continue
            assert not same(found, awkward_file.content), f"{reader.__name__} gets it right now"
        else:
            found = reader(awkward_file.data, awkward_file.read_with)
            assert same(found, awkward_file.content), f"{reader.__name__} returned {found!r:.500}"
            right += 1
    if len(READERS[awkward_file.format]) > 1:
        assert right == 1 if awkward_file.id in ONE_READER else right >= 2


@each(valid=False)
def test_broken_files_are_broken_for_the_stated_reason(awkward_file: AwkwardFile) -> None:
    """Readers refuse the file, but accept it once only the stated flaw has been undone."""
    assert awkward_file.repair
    repaired = awkward_file.repair(awkward_file.data)
    refused = 0
    for reader in READERS[awkward_file.format]:
        reader(repaired, awkward_file.read_with)
        if (awkward_file.id, reader.__name__) in DIFFERENT:
            reader(awkward_file.data, awkward_file.read_with)
        else:
            # Each library has its own errors. That the repaired file opens shows that this isn't
            # a mistake in the reader.
            with pytest.raises(Exception):  # noqa: B017
                reader(awkward_file.data, awkward_file.read_with)
            refused += 1
    assert refused


def test_the_exceptions_are_about_real_files_and_readers() -> None:
    for id, name in DIFFERENT:
        names = [reader.__name__ for reader in READERS[get(id).format]]
        assert name in names or (name == "unzip_zip" and sys.platform != "linux")
    for id in ONE_READER:
        assert get(id).valid


@each()
def test_every_file_is_small_and_described(awkward_file: AwkwardFile) -> None:
    assert len(awkward_file.data) < MAX_FILE
    assert awkward_file.data == awkward_file._build(), "building it twice gives different bytes"
    for text in (awkward_file.what, awkward_file.seen, awkward_file.reader):
        assert text.endswith(".")
        assert text[0].isupper()
    json.dumps(awkward_file.describe(), allow_nan=False)


@each()
def test_every_file_is_harmless(awkward_file: AwkwardFile) -> None:
    """Archives don't unpack to more than their own size or outside their folder."""
    if zipfile.is_zipfile(io.BytesIO(awkward_file.data)):
        with zipfile.ZipFile(io.BytesIO(awkward_file.data)) as archive:
            assert sum(item.file_size for item in archive.infolist()) <= len(awkward_file.data)
            for name in archive.namelist():
                assert not name.startswith("/")
                assert ".." not in name
                assert "\\" not in name
                assert ":" not in name
    if awkward_file.format == "pdf":
        for action in (b"/JavaScript", b"/JS", b"/OpenAction", b"/AA", b"/Launch", b"/URI"):
            assert action not in awkward_file.data


def test_the_collection_is_big_enough_and_the_package_small_enough() -> None:
    assert len(find()) >= 60
    package = Path(awkward_files.__file__).parent
    code = sum(path.stat().st_size for path in package.rglob("*.py"))
    assert code + sum(len(file.data) for file in find()) < MAX_TOTAL


def test_every_format_and_kind_is_used() -> None:
    assert {file.format for file in find()} == set(FORMATS)
    assert {file.kind for file in find()} == set(KINDS)


def test_file_names_dont_clash_on_any_system() -> None:
    names = [file.filename.casefold() for file in find()]
    assert len(names) == len(set(names))
