"""Prove every description. New files are picked up automatically."""

import json

import pytest
from readers import READERS

from awkward_files import FORMATS, KINDS, AwkwardFile, each, find

MAX_FILE = 200_000


@each(valid=True)
def test_valid_files_read_as_described(awkward_file: AwkwardFile) -> None:
    for reader in READERS[awkward_file.format]:
        found = reader(awkward_file.data, awkward_file.read_with)
        assert found == awkward_file.content, reader.__name__


@each(valid=False)
def test_broken_files_are_broken_for_the_stated_reason(awkward_file: AwkwardFile) -> None:
    assert awkward_file.repair
    repaired = awkward_file.repair(awkward_file.data)
    for reader in READERS[awkward_file.format]:
        with pytest.raises(ValueError):
            reader(awkward_file.data, awkward_file.read_with)
        reader(repaired, awkward_file.read_with)


@each()
def test_every_file_is_small_and_described(awkward_file: AwkwardFile) -> None:
    assert 0 <= len(awkward_file.data) < MAX_FILE
    assert awkward_file.data == awkward_file._build(), "building it twice gives different bytes"
    for text in (awkward_file.what, awkward_file.seen, awkward_file.reader):
        assert text.endswith(".")
    json.dumps(awkward_file.describe(), allow_nan=False)


def test_every_format_and_kind_is_used() -> None:
    assert {file.format for file in find()} == set(FORMATS)
    assert {file.kind for file in find()} == set(KINDS)


def test_file_names_dont_clash_on_any_system() -> None:
    names = [file.filename.casefold() for file in find()]
    assert len(names) == len(set(names))
