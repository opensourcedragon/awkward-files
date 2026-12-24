# Contributing

Thank you for helping. The most useful thing you can add is an awkward file, above all one that has really broken
somebody's code. It takes one Python function and a description. Bug reports without a fix are welcome too.

Issues labelled
[good first issue](https://github.com/opensourcedragon/awkward-files/issues?q=is%3Aissue+is%3Aopen+label%3A%22good+first+issue%22)
are small jobs that don't need you to know the code already. Leave a comment to say that you're working on one. For a new
format or a change to how the package works, open an issue first, so that you don't spend time on something that won't
fit.

## Set up

You need Git and [uv](https://docs.astral.sh/uv/getting-started/installation/). uv downloads Python if you don't have a
suitable version.

```console
git clone https://github.com/opensourcedragon/awkward-files
cd awkward-files
uv sync
uv run pytest
```

The tests take a few seconds. To send a change, fork the repository on GitHub first, and clone your fork instead.

## Add a file

Open the module for its format in `src/awkward_files/catalogue/` and add a function that returns the bytes. This is a
whole file from `csv_files.py`:

```python
@awkward(
    "csv",
    "structure",
    what="Semicolons separate the fields, because the commas are decimal points.",
    seen="Excel in most of Europe, where 1.5 is written 1,5.",
    reader="Let the caller choose the separator, and don't split the numbers.",
    read_with={"delimiter": ";"},
    content=[["item", "price"], ["tea", "1,50"], ["cake", "2,75"]],
)
def csv_semicolons() -> bytes:
    return b"item;price\r\ntea;1,50\r\ncake;2,75\r\n"
```

- The function's name becomes the ID, here `csv-semicolons`.
- The first two values are the format and the kind. `KINDS` in `src/awkward_files/_core.py` says what each kind means.
- `what` says what is awkward, `seen` where files like it turn up in real life, and `reader` what a good reader should do.
  Plain English, one or two short sentences each.
- `content` is what a good reader returns. Its shape for each format is in the table in the README.
- `read_with` is only for an encoding or a delimiter that no reader could be sure of by itself.
- `extension` is only for a file whose name doesn't end in the usual way for its format.

For a **broken** file, leave out `content` and give `repair` instead: a function that takes the bytes and undoes the flaw,
and nothing else. The tests check that readers refuse the file, and accept it once it's repaired. Search for `repair=` to
see some.

Then run `uv run pytest`. The tests find the new file by themselves, and check that at least two independent readers
return what you said. If one of them does something else, and you're sure that your description is right, add it to
`DIFFERENT` at the top of `tests/test_catalogue.py`, with what it does.

You'll get a warning that there is no check in `tests/test_claims.py`. That one is optional: a line or two which prove
that the file is awkward in the way you say, such as `file.data.startswith(b"\xff\xfe")` for a UTF-16 file.

### What fits

- Something that happens in real life. If you know which program writes files like it, say so in `seen`.
- One awkward thing per file, so that a failing test points to the cause.
- Small. The limit is 200 KB, and most files are under 2 KB.
- Harmless: no malware or exploits, nothing that unpacks to much more than its own size, and no paths that lead out of a
  folder. Please don't build a file from somebody else's file or from real people's details.
- The same bytes every time and on every system. Don't use the clock, random numbers or `zlib.compress`, whose output
  differs between systems. The helpers in `src/awkward_files/_writers/` build ZIP, XLSX, PDF, PNG, JPEG and GIF files
  without it. CI compares the files from Linux, macOS and Windows.

## Check your change

```console
uv run ruff format .
uv run ruff check .
uv run mypy
uv run pytest
```

If you change code and not files, add a test that fails without your change. If users will notice the difference, change
the README too. You don't need to touch `CHANGELOG.md` or `docs/readers.md`, which the maintainer updates before a
release.

## Where things are

| File | What it does |
| --- | --- |
| `src/awkward_files/catalogue/` | The files, one module per format |
| `src/awkward_files/_core.py` | The `awkward` decorator, `AwkwardFile`, `get`, `find` and `each` |
| `src/awkward_files/_cli.py` | The `awkward-files` command |
| `src/awkward_files/_writers/` | Helpers that build ZIP, XLSX, PDF and image files |
| `tests/readers.py` | The independent readers that each format is checked with |
| `tests/test_catalogue.py` | Checks every file against its description |
| `tests/test_claims.py` | Checks that each file is awkward in the way it says |
| `tests/test_use.py` | The functions, the command, and the examples in the README |
| `tests/survey.py` | Makes the table in `docs/readers.md` |
