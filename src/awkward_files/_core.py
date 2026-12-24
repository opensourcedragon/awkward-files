"""What an awkward file is, and how to register one and look it up."""

from __future__ import annotations

import copy
import hashlib
import importlib
import os
import pkgutil
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from functools import cache, cached_property
from pathlib import Path
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    import pytest

FORMATS: Mapping[str, str] = {
    "csv": ".csv",
    "json": ".json",
}
"""Every format, with its usual file extension."""

KINDS: Mapping[str, str] = {
    "encoding": "The text is stored in a way the reader may not expect.",
    "damage": "Part of the file is missing or wrong.",
}
"""Every kind of awkwardness, with what it means."""


@dataclass(frozen=True)
class AwkwardFile:
    """One awkward file and its description."""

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
    read_with: Mapping[str, str]
    """Settings a reader needs to be told, such as the encoding."""
    repair: Callable[[bytes], bytes] | None = field(repr=False)
    """For a broken file: undoes the flaw in `what`, and nothing else, to give a valid file."""
    _content: Any = field(repr=False)
    _build: Callable[[], bytes] = field(repr=False)

    @cached_property
    def data(self) -> bytes:
        """The bytes of the file."""
        return self._build()

    @property
    def content(self) -> Any:
        """What a good reader should get out of a valid file. None for a broken one."""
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
            "read_with": dict(self.read_with),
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
    content: Any = None,
    repair: Callable[[bytes], bytes] | None = None,
    read_with: Mapping[str, str] | None = None,
    filename: str | None = None,
) -> Callable[[Callable[[], bytes]], Callable[[], bytes]]:
    """Add the file that the decorated function builds to the collection.

    The function's name gives the file its ID. A valid file needs `content`, and a broken one needs
    `repair` instead.
    """

    def register(build: Callable[[], bytes]) -> Callable[[], bytes]:
        id = build.__name__.replace("_", "-")
        if id in _registered:
            raise ValueError(f"there are two files called {id!r}")
        _check("format", format, FORMATS)
        _check("kind", kind, KINDS)
        if (content is None) == (repair is None):
            raise ValueError(f"{id}: give content for a valid file, or repair for a broken one")
        _registered[id] = AwkwardFile(
            id=id,
            filename=filename or id + FORMATS[format],
            format=format,
            kind=kind,
            valid=repair is None,
            what=what,
            seen=seen,
            reader=reader,
            read_with=read_with or {},
            repair=repair,
            _content=content,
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
    if value is not None and value not in known:
        raise ValueError(f"unknown {name} {value!r}, choose from: {', '.join(known)}")


def get(id: str) -> AwkwardFile:
    """The file with this ID."""
    try:
        return _all_files()[id]
    except KeyError:
        raise KeyError(f"no awkward file is called {id!r}") from None


def find(
    *, format: str | None = None, kind: str | None = None, valid: bool | None = None
) -> list[AwkwardFile]:
    """Every file that matches, in order of ID. With no arguments, every file."""
    _check("format", format, FORMATS)
    _check("kind", kind, KINDS)
    return [
        file
        for file in _all_files().values()
        if format in (None, file.format)
        and kind in (None, file.kind)
        and valid in (None, file.valid)
    ]


def each(
    *, format: str | None = None, kind: str | None = None, valid: bool | None = None
) -> pytest.MarkDecorator:
    """Run a pytest test once per matching file, passed to it as `awkward_file`."""
    import pytest

    files = find(format=format, kind=kind, valid=valid)
    if not files:
        raise ValueError(f"no awkward file has {format=}, {kind=} and {valid=}")
    return pytest.mark.parametrize("awkward_file", files, ids=[file.id for file in files])
