"""What an awkward file is, and how to register one and look it up."""

from __future__ import annotations

import copy
import difflib
import hashlib
import importlib
import os
import pkgutil
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from functools import cache, cached_property
from pathlib import Path
from typing import TYPE_CHECKING, Any, Never

if TYPE_CHECKING:
    import pytest

FORMATS: Mapping[str, str] = {
    "csv": ".csv",
    "image": ".png",
    "json": ".json",
    "pdf": ".pdf",
    "text": ".txt",
    "xlsx": ".xlsx",
    "zip": ".zip",
}
"""Every format, with its usual file extension. Images come in several types."""

KINDS: Mapping[str, str] = {
    "damage": "Part of the file is missing or wrong.",
    "empty": "There is nothing where a reader expects something.",
    "encoding": "The text or colours are stored in a way the reader may not expect.",
    "metadata": "A setting or note in the file changes how to read the rest, or gets in the way.",
    "mislabelled": "The file isn't what its name says.",
    "structure": "The parts are arranged in an unusual way.",
    "values": "Ordinary-looking values that are easy to misread.",
}
"""Every kind of awkwardness, with what it means."""

READ_WITH = ("encoding", "delimiter")
"""The settings that `read_with` can hold."""

_NOT_GIVEN: Any = object()


@dataclass(frozen=True, eq=False)
class AwkwardFile:
    """One awkward file and its description. There is only one object for each file."""

    id: str
    filename: str
    format: str
    kind: str
    valid: bool
    """Whether the file follows the rules of its format."""
    what: str
    """What is awkward about it."""
    seen: str
    """Where files like it turn up in real life."""
    reader: str
    """What a good reader should do with it."""
    repair: Callable[[bytes], bytes] | None = field(repr=False)
    """For a broken file: undoes the flaw in `what`, and nothing else, to give a valid file."""
    _read_with: Mapping[str, str] = field(repr=False)
    _content: Any = field(repr=False)
    _build: Callable[[], bytes] = field(repr=False)

    def __reduce__(self) -> tuple[Callable[[str], AwkwardFile], tuple[str]]:
        """Copy or send to another process by ID, because functions such as `repair` can't be."""
        return get, (self.id,)

    @cached_property
    def data(self) -> bytes:
        """The bytes of the file."""
        return self._build()

    @property
    def read_with(self) -> dict[str, str]:
        """What a reader needs to be told: `encoding`, `delimiter`, or usually nothing.

        For a ZIP, the encoding is that of the file names. Like `content`, it's a new object each
        time, so a test that changes it doesn't affect the next one.
        """
        return dict(self._read_with)

    @property
    def content(self) -> Any:
        """What a good reader should get out of a valid file. None for a broken one.

        - csv: a list of rows, each a list of texts
        - json: the value
        - text: a list of lines, without their line endings
        - xlsx: the rows of each sheet, by sheet name. Dates are ISO 8601 text
        - zip: a list of [name, text] pairs, one for each file inside
        - pdf: a list of pages, each with its `text`, and its `width` and `height` as shown
        - image: the `width` and `height` as shown, and the colour of the pixel in each of the
          `corners`, as [red, green, blue, opacity] from 0 to 255. JPEG colours can be out by 3
        """
        return copy.deepcopy(self._content)

    @property
    def sha256(self) -> str:
        return hashlib.sha256(self.data).hexdigest()

    def save(self, folder: str | os.PathLike[str]) -> Path:
        """Write the file into an existing folder and return its path."""
        path = Path(folder) / self.filename
        path.write_bytes(self.data)
        return path

    def describe(self) -> dict[str, Any]:
        """The description as plain values that can be written as JSON."""
        return {
            "id": self.id,
            "filename": self.filename,
            "format": self.format,
            "kind": self.kind,
            "valid": self.valid,
            "what": self.what,
            "seen": self.seen,
            "reader": self.reader,
            "read_with": self.read_with,
            "content": self.content,
            "size": len(self.data),
            "sha256": self.sha256,
        }


_registered: dict[str, AwkwardFile] = {}


def awkward(
    format: str,
    kind: str,
    *,
    what: str,
    seen: str,
    reader: str,
    content: Any = _NOT_GIVEN,
    repair: Callable[[bytes], bytes] | None = None,
    read_with: Mapping[str, str] | None = None,
    extension: str | None = None,
) -> Callable[[Callable[[], bytes]], Callable[[], bytes]]:
    """Add the file that the decorated function builds to the collection.

    The function's name gives the file its ID. A valid file needs `content`, and a broken one needs
    `repair` instead. `extension` is only needed when it isn't the usual one for the format.
    """

    def register(build: Callable[[], bytes]) -> Callable[[], bytes]:
        id = build.__name__.replace("_", "-")
        if id in _registered:
            raise ValueError(f"there are two files called {id!r}")
        _check("format", format, FORMATS)
        _check("kind", kind, KINDS)
        for setting in read_with or {}:
            _check("setting", setting, dict.fromkeys(READ_WITH))
        if (content is _NOT_GIVEN) == (repair is None):
            raise ValueError(f"{id}: give content for a valid file, or repair for a broken one")
        _registered[id] = AwkwardFile(
            id=id,
            filename=id + (extension or FORMATS[format]),
            format=format,
            kind=kind,
            valid=repair is None,
            what=what,
            seen=seen,
            reader=reader,
            repair=repair,
            _read_with=read_with or {},
            _content=None if content is _NOT_GIVEN else content,
            _build=build,
        )
        return build

    return register


@cache
def _all_files() -> Mapping[str, AwkwardFile]:
    from awkward_files import catalogue

    for module in pkgutil.iter_modules(catalogue.__path__):
        importlib.import_module(f"{catalogue.__name__}.{module.name}")
    return dict(sorted(_registered.items()))


def _check(name: str, value: str | None, known: Mapping[str, object]) -> None:
    # A list of the names, because looking up something like ["csv"] in a dict is an error.
    if value is not None and value not in list(known):
        raise ValueError(f"unknown {name} {value!r}, choose from: {', '.join(known)}")


def get(id: str) -> AwkwardFile:
    """The file with this ID."""
    files = _all_files()
    if id not in files:
        near = difflib.get_close_matches(str(id), files, n=1)
        hint = f"did you mean {near[0]!r}?" if near else "`awkward-files list` shows them all"
        raise KeyError(f"no awkward file is called {id!r}, {hint}")
    return files[id]


def find(
    *, format: str | None = None, kind: str | None = None, valid: bool | None = None
) -> list[AwkwardFile]:
    """Every file that matches, in order of ID. With no arguments, every file."""
    _check("format", format, FORMATS)
    _check("kind", kind, KINDS)
    if valid not in (None, True, False):
        raise ValueError(f"valid must be True, False or None, not {valid!r}")
    return [
        file
        for file in _all_files().values()
        if format in (None, file.format)
        and kind in (None, file.kind)
        and valid in (None, file.valid)
    ]


def each(
    *unnamed: Never,
    format: str | None = None,
    kind: str | None = None,
    valid: bool | None = None,
) -> pytest.MarkDecorator:
    """Run a pytest test once per matching file, passed to it as `awkward_file`."""
    if unnamed:
        raise TypeError('write @each() for every file, or name the choices: @each(format="csv")')
    import pytest

    files = find(format=format, kind=kind, valid=valid)
    if not files:
        raise ValueError(f"no awkward file has {format=}, {kind=} and {valid=}")
    return pytest.mark.parametrize("awkward_file", files, ids=[file.id for file in files])
