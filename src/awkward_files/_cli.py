"""The awkward-files command."""

from __future__ import annotations

import argparse
import io
import json
import os
import sys
from collections.abc import Sequence
from pathlib import Path

from awkward_files._core import FORMATS, KINDS, find

MANIFEST = "awkward-files.json"


def main(argv: Sequence[str] | None = None) -> int:
    if isinstance(sys.stdout, io.TextIOWrapper):
        # Some descriptions have letters such as é, which not every terminal can show.
        sys.stdout.reconfigure(errors="backslashreplace")
    try:
        code = _run(argv)
        if sys.stdout is not None:  # It's None when the output is closed, as in `>&-`.
            sys.stdout.flush()
    except BrokenPipeError:
        # Whatever was reading the output has seen enough, as in `awkward-files list | head`.
        # Python would complain again when it flushes the output on the way out.
        _discard_output()
        return 1
    except OSError as error:
        print(f"awkward-files: can't write the output: {error}", file=sys.stderr)
        _discard_output()
        return 1
    return code


def _discard_output() -> None:
    os.dup2(os.open(os.devnull, os.O_WRONLY), sys.stdout.fileno())


def _run(argv: Sequence[str] | None) -> int:
    filters = argparse.ArgumentParser(add_help=False)
    filters.add_argument("--format", choices=FORMATS, help="only this format")
    filters.add_argument("--kind", choices=KINDS, help="only this kind of awkwardness")
    group = filters.add_mutually_exclusive_group()
    group.add_argument("--valid", action="store_true", default=None, help="only valid files")
    group.add_argument(
        "--broken", dest="valid", action="store_false", default=None, help="only broken files"
    )

    parser = argparse.ArgumentParser(prog="awkward-files", description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    listing = commands.add_parser("list", parents=[filters], help="show the files")
    listing.add_argument("--json", action="store_true", help="show everything known, as JSON")
    export = commands.add_parser(
        "export", parents=[filters], help=f"write the files and {MANIFEST} to a folder"
    )
    export.add_argument("folder", help="made if it doesn't exist. Files already in it stay")
    options = parser.parse_args(argv)
    if options.command == "export" and not options.folder:
        export.error("the folder has no name. Use . for the one you are in")

    files = find(format=options.format, kind=options.kind, valid=options.valid)
    if not files:
        print("awkward-files: no file matches all of those choices", file=sys.stderr)
        return 1
    # Plain ASCII, so that it survives any terminal or pipe.
    descriptions = json.dumps([file.describe() for file in files], indent=2) + "\n"
    if options.command == "export":
        folder = Path(options.folder)
        try:
            folder.mkdir(parents=True, exist_ok=True)
            for file in files:
                file.save(folder)
            (folder / MANIFEST).write_text(descriptions, encoding="utf-8", newline="\n")
        except OSError as error:
            print(f"awkward-files: can't write the files: {error}", file=sys.stderr)
            return 1
        print(f"Wrote {len(files)} files and {MANIFEST} to {folder}")
    elif options.json:
        sys.stdout.write(descriptions)
    else:
        for file in files:
            print(f"{file.id}  ({'valid' if file.valid else 'broken'})  {file.what}")
    return 0
