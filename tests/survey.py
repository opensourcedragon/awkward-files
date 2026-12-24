"""Try the everyday ways to read files in Python on every awkward file, and print a table.

    python tests/survey.py > docs/readers.md

Unlike the readers in readers.py, which are set up to get everything right, these are called the way
that most people call them. Every attempt gets its own process and a time limit, so a crash or a
hang shows up as one, and makes this exit with 1.
"""

import csv
import functools
import importlib.metadata
import io
import json
import logging
import math
import platform
import re
import shutil
import subprocess
import sys
import tempfile
import warnings
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime
from pathlib import Path
from typing import Any

from compare import corners, same

from awkward_files import FORMATS, AwkwardFile, find, get

SECONDS = 60
PACKAGES = ("fastexcel", "openpyxl", "pandas", "pillow", "polars", "pypdf")

# --- The ways to read each format -----------------------------------------------------------------
# Each takes the path and the `encoding` and `delimiter`, if the file needs them.


def csv_reader(path: Path, encoding: str = "utf-8", delimiter: str = ",") -> Any:
    with open(path, encoding=encoding, newline="") as file:
        return list(csv.reader(file, delimiter=delimiter))


def pandas_csv(path: Path, encoding: str = "utf-8", delimiter: str = ",") -> Any:
    import pandas as pd

    frame = pd.read_csv(path, encoding=encoding, sep=delimiter)
    return [list(frame.columns), *frame.to_numpy(dtype=object).tolist()]


def polars_csv(path: Path, encoding: str = "utf8", delimiter: str = ",") -> Any:
    import polars as pl

    frame = pl.read_csv(path, encoding=encoding, separator=delimiter)
    return [frame.columns, *map(list, frame.rows())]


def json_text(path: Path) -> Any:
    with open(path, encoding="utf-8") as file:
        return json.load(file)


def json_bytes(path: Path) -> Any:
    return json.loads(path.read_bytes())


def _like(content: Any, records: list[Any], columns: dict[str, Any]) -> Any:
    """A table can stand for JSON in a few ways. Pick the one that matches, if any does."""
    options = [records, records[0] if len(records) == 1 else records, columns]
    return next((option for option in options if option == content), records)


def pandas_json(path: Path) -> Any:
    import pandas as pd

    frame = pd.read_json(path)
    return _like(get(path.stem).content, frame.to_dict("records"), frame.to_dict("list"))


def polars_json(path: Path) -> Any:
    import polars as pl

    frame = pl.read_json(path)
    return _like(get(path.stem).content, frame.to_dicts(), frame.to_dict(as_series=False))


def text_loop(path: Path, encoding: str = "utf-8") -> Any:
    with open(path, encoding=encoding) as file:
        return [line.removesuffix("\n") for line in file]


def text_splitlines(path: Path, encoding: str = "utf-8") -> Any:
    return path.read_text(encoding=encoding).splitlines()


def openpyxl_normal(path: Path) -> Any:
    import openpyxl

    book = openpyxl.load_workbook(path)
    return {sheet.title: list(sheet.iter_rows(values_only=True)) for sheet in book.worksheets}


def openpyxl_values(path: Path) -> Any:
    import openpyxl

    book = openpyxl.load_workbook(path, data_only=True)
    return {sheet.title: list(sheet.iter_rows(values_only=True)) for sheet in book.worksheets}


def openpyxl_read_only(path: Path) -> Any:
    import openpyxl

    book = openpyxl.load_workbook(path, data_only=True, read_only=True)
    try:
        return {sheet.title: list(sheet.iter_rows(values_only=True)) for sheet in book.worksheets}
    finally:
        book.close()


def pandas_xlsx(path: Path) -> Any:
    import pandas as pd

    sheets = pd.read_excel(path, sheet_name=None, header=None)
    return {name: frame.to_numpy(dtype=object).tolist() for name, frame in sheets.items()}


def polars_xlsx(path: Path) -> Any:
    import polars as pl

    sheets = pl.read_excel(path, sheet_id=0, has_header=False)
    return {name: list(map(list, frame.rows())) for name, frame in sheets.items()}


def zipfile_read(path: Path, encoding: str | None = None) -> Any:
    import zipfile

    with zipfile.ZipFile(path, metadata_encoding=encoding) as archive:
        return [[name, archive.read(name).decode()] for name in archive.namelist()]


def unpack_archive(path: Path) -> Any:
    folder = path.parent / "out"
    shutil.unpack_archive(path, folder)
    found = [
        [item.relative_to(folder).as_posix(), item.read_bytes().decode()]
        for item in folder.rglob("*")
        if item.is_file()
    ]
    # A folder has no order of its own.
    return sorted(found)


def pypdf_read(path: Path) -> Any:
    import readers

    return readers.pypdf_pdf(path.read_bytes(), {})


def pillow_open(path: Path) -> Any:
    import numpy as np
    from PIL import Image

    with Image.open(path) as image:
        rgb = image.convert("RGB") if image.mode == "CMYK" else image
        return corners(np.asarray(rgb.convert("RGBA")))


def pillow_upright(path: Path) -> Any:
    import readers

    return readers.pillow_image(path.read_bytes(), {})


WAYS: dict[str, dict[str, Callable[..., Any]]] = {
    "csv": {"csv.reader": csv_reader, "pandas.read_csv": pandas_csv, "polars.read_csv": polars_csv},
    "image": {"Pillow": pillow_open, "Pillow, with exif_transpose": pillow_upright},
    "json": {
        "json.load, UTF-8 text": json_text,
        "json.loads, bytes": json_bytes,
        "pandas.read_json": pandas_json,
        "polars.read_json": polars_json,
    },
    "pdf": {"pypdf": pypdf_read},
    "text": {"open, line by line": text_loop, "read_text().splitlines()": text_splitlines},
    "xlsx": {
        "openpyxl": openpyxl_normal,
        "openpyxl, data_only": openpyxl_values,
        "openpyxl, data_only and read_only": openpyxl_read_only,
        "pandas.read_excel": pandas_xlsx,
        "polars.read_excel": polars_xlsx,
    },
    "zip": {"zipfile": zipfile_read, "shutil.unpack_archive": unpack_archive},
}

# --- Comparing ------------------------------------------------------------------------------------


def _plain(cell: Any) -> Any:
    """Forgive differences in type alone: 42 for "42", or a missing value for an empty field."""
    if cell is None or cell == "" or (isinstance(cell, float) and math.isnan(cell)):
        return None
    if type(cell).__name__ in ("NaTType", "NAType"):
        return None
    if isinstance(cell, datetime | date):
        return cell.isoformat()
    if isinstance(cell, float) and cell.is_integer():
        cell = int(cell)
    # Some write a date and time with a space between them, and not a T.
    return re.sub(r"^(\d{4}-\d\d-\d\d) (\d\d:\d\d:\d\d)$", r"\1T\2", str(cell))


def _rows(rows: Any) -> list[list[Any]]:
    """Rows without the empty cells and rows at their ends."""
    tidy = [[_plain(cell) for cell in row] for row in rows]
    for row in tidy:
        while row and row[-1] is None:
            row.pop()
    while tidy and not tidy[-1]:
        tidy.pop()
    return tidy


def normal(format: str, value: Any) -> Any:
    if format == "csv":
        return _rows(value)
    if format == "xlsx":
        return {name: _rows(rows) for name, rows in value.items()}
    if format == "zip":
        return sorted(value)
    return value


def _short(value: Any) -> str:
    text = " ".join(str(value).split())
    return text if len(text) <= 160 else text[:157] + "..."


def attempt(file: AwkwardFile, way: str, path: Path) -> dict[str, str]:
    """What happens, in one word, and the details."""
    said: list[str] = []
    handler = logging.Handler()
    handler.emit = lambda record: said.append(record.getMessage())  # type: ignore[method-assign]
    logging.getLogger().addHandler(handler)
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        settings = dict(file.read_with)
        if way == "shutil.unpack_archive":
            settings = {}  # It has no setting for the encoding.
        try:
            found = WAYS[file.format][way](path, **settings)
        except BaseException as error:
            # polars reports a crash in its Rust code as a PanicException.
            result = "CRASH" if type(error).__name__ == "PanicException" else "error"
            return {"result": result, "detail": f"{type(error).__name__}: {_short(error)}"}
    said += [str(warning.message) for warning in caught]
    detail = f"`{_short(found)}`" + (f", with the warning: {_short(said[0])}" if said else "")
    if not file.valid:
        return {"result": "opens", "detail": detail}
    right = same(normal(file.format, found), normal(file.format, file.content))
    return {"result": "right" if right else "DIFFERENT", "detail": detail}


def run(job: tuple[AwkwardFile, str]) -> dict[str, str]:
    """Make one attempt in a process of its own."""
    file, way = job
    with tempfile.TemporaryDirectory() as folder:
        command = [sys.executable, "-X", "utf8", __file__, file.id, way, folder]
        try:
            done = subprocess.run(command, capture_output=True, timeout=SECONDS, encoding="utf-8")
        except subprocess.TimeoutExpired:
            return {"result": "HANG", "detail": f"no answer after {SECONDS} seconds"}
    if done.returncode:
        return {"result": "CRASH", "detail": f"exit code {done.returncode}: {done.stderr[-300:]}"}
    answer: dict[str, str] = json.loads(done.stdout.splitlines()[-1])
    return answer


# --- The table ------------------------------------------------------------------------------------


def main() -> int:
    jobs = [(file, way) for file in find() for way in WAYS[file.format]]
    with ThreadPoolExecutor() as pool:
        results = dict(
            zip([(file.id, way) for file, way in jobs], pool.map(run, jobs), strict=True)
        )

    versions = ", ".join(f"{name} {importlib.metadata.version(name)}" for name in PACKAGES)
    out = io.StringIO()
    say = functools.partial(print, file=out)
    say("# What Python's readers do with each file\n")
    say("Made by `tests/survey.py`, so don't edit it by hand. It calls each reader the way most")
    say("people do, telling it the encoding and delimiter when the file needs them.\n")
    say(f"Python {platform.python_version()} on {platform.system()}, {versions}.\n")
    say('- **right**: returns what the file\'s description says. `42` counts as right for `"42"`.')
    say("- **DIFFERENT**: returns something else, without an error. It isn't always a bug: many")
    say("  of these are documented choices. But code that doesn't expect it gets wrong data.")
    say("- **error**: raises an error. Good for a broken file, and a problem for a valid one.")
    say("- **opens**: returns something for a broken file, without an error.")
    say("- **CRASH** or **HANG**: the process died, or gave no answer in a minute.")
    for format in FORMATS:
        ways = list(WAYS[format])
        say(f"\n## {format}\n")
        say(f"| File | | {' | '.join(ways)} |")
        say("| --- " * (len(ways) + 2) + "|")
        notes = []
        for file in find(format=format):
            cells = [results[file.id, way]["result"] for way in ways]
            say(f"| {file.id} | {'valid' if file.valid else 'broken'} | {' | '.join(cells)} |")
            for way, cell in zip(ways, cells, strict=True):
                if cell not in ("right", "error" if not file.valid else "right"):
                    notes.append(f"- {file.id}, {way}: {results[file.id, way]['detail']}")
        if notes:
            say("\nWhat they returned or said, where it wasn't what you'd hope:\n")
            say("\n".join(notes))
    sys.stdout.reconfigure(encoding="utf-8", newline="\n")  # type: ignore[union-attr]
    print(out.getvalue(), end="")
    bad = [key for key, result in results.items() if result["result"] in ("CRASH", "HANG")]
    if bad:
        print("Crashes and hangs:", bad, file=sys.stderr)
    return 1 if bad else 0


if __name__ == "__main__":
    if len(sys.argv) == 4:
        chosen = get(sys.argv[1])
        print(json.dumps(attempt(chosen, sys.argv[2], chosen.save(sys.argv[3]))))
    else:
        sys.exit(main())
