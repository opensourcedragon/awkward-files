# awkward-files

Small, harmless, awkward files for testing code that reads files.

Code that reads files usually gets tested with tidy ones. Then a customer sends a CSV in UTF-16, a
photo that is stored sideways, or a spreadsheet with merged cells, and the code crashes or, worse, quietly returns the
wrong data. Making such files by hand is slow, and it's hard to be sure that they are awkward in the way you meant.

This is a Python package with more than 90 files like that, across CSV, JSON, plain text, XLSX, ZIP, PDF and images.
One line runs your test on each of them. Every valid file comes with the content that a good reader should return, so
your tests catch wrong data as well as crashes.

It's a new project: this is the first version, and it isn't on PyPI yet.

## Quick start

You need Python 3.11 or later, and Git for as long as the package has to come from GitHub.

```sh
pip install pytest git+https://github.com/opensourcedragon/awkward-files
```

Save this as `test_people.py`. `read_table` stands in for your own code, and has mistakes that are easy to make:

```python
import csv

import pytest

from awkward_files import each


def read_table(path, encoding="utf-8", delimiter=","):
    with open(path, encoding=encoding, newline="") as file:
        return list(csv.reader(file, delimiter=delimiter))


@each(format="csv", valid=True)
def test_read_table(awkward_file, tmp_path):
    path = awkward_file.save(tmp_path)
    assert read_table(path, **awkward_file.read_with) == awkward_file.content
```

Run `pytest`. The test runs once for each valid CSV file, most of them pass, and the end of the output names the ones
that don't:

```text
FAILED test_people.py::test_read_table[csv-blank-lines]
FAILED test_people.py::test_read_table[csv-byte-order-mark]
FAILED test_people.py::test_read_table[csv-long-field]
```

- `csv-blank-lines`: blank lines came back as rows with nothing in them.
- `csv-byte-order-mark`: the first column was called `\ufeffid` and not `id`. Excel's "CSV UTF-8" files start with that
  invisible mark.
- `csv-long-field`: Python's `csv` module refuses fields longer than 131,072 characters, unless you raise the limit.

With this `read_table` in its place, every file passes:

```python
def read_table(path, encoding="utf-8-sig", delimiter=","):
    csv.field_size_limit(10_000_000)
    with open(path, encoding=encoding, newline="") as file:
        return [row for row in csv.reader(file, delimiter=delimiter) if row]
```

`read_with` is a `dict` of what a reader can't be expected to work out by itself. It's usually empty. For a few files
it holds an `encoding` or a `delimiter`, which the test above passes on. For a ZIP, the encoding is that of the file
names.

## Broken files

Some files break the rules of their format, and most readers should refuse them. This test checks that `json` does:

```python
import json

import pytest

from awkward_files import each


@each(format="json", valid=False)
def test_refuses_broken_json(awkward_file, tmp_path):
    path = awkward_file.save(tmp_path)
    with pytest.raises(ValueError):
        json.loads(path.read_text(encoding="utf-8"))
```

It fails for `json-not-a-number`, because Python's `json` accepts `NaN`, which isn't JSON.

Refusing isn't always the only good answer. For example, a JSON reader may skip a byte order mark. Each file's
`reader` says what a good reader should do. A broken file has no right content, so its `content` is `None`.

## Files that don't matter to you

You decide what your code has to cope with. To leave a file out, skip it by its ID and say why. In the quick start's
`test_people.py`, that means replacing the test with this:

```python
SKIP = {"csv-long-field": "our fields are never this long"}


@each(format="csv", valid=True)
def test_read_table(awkward_file, tmp_path):
    if awkward_file.id in SKIP:
        pytest.skip(SKIP[awkward_file.id])
    path = awkward_file.save(tmp_path)
    assert read_table(path, **awkward_file.read_with) == awkward_file.content
```

## What's in it

| Format | Some of the files | What `content` holds for a valid file |
| --- | --- | --- |
| `csv` | UTF-16, semicolons, line breaks inside quotes | A list of rows, each a list of texts |
| `image` | a sideways photo, CMYK, a PNG called `.jpg` | A `dict` with `width`, `height` and `corners`, as they are when shown the right way up |
| `json` | very big numbers, a repeated key, `NaN` | The value |
| `pdf` | a turned page, no real text, an empty password | A list of pages, each a `dict` with `text`, `width` and `height` |
| `text` | Shift JIS, mixed line endings, two encodings in one file | A list of lines, without their line endings |
| `xlsx` | merged cells, dates counted from 1904, a hidden sheet | A `dict` of sheet names, each with a list of rows. Empty cells are `None`, and dates are ISO 8601 text |
| `zip` | two files with one name, unmarked UTF-8 names | A list of `[name, text]` pairs |

Your reader may return another type, such as a data frame. Convert one to the other in your test before comparing
them.

The `corners` of an image are the colours of its corner pixels: a `dict` from `"top left"`, `"top right"`, `"bottom
right"` and `"bottom left"` to `[red, green, blue, opacity]`, each from 0 to 255. Allow a difference of 3 for a JPEG,
which doesn't store colours exactly.

To see every file with a line about each, run `awkward-files list`, or `awkward-files list --json` for everything
known about them. To see only some, add `--format`, `--kind`, `--valid` or `--broken`, such as `--format csv`. The
kinds are `damage`, `empty`, `encoding`, `metadata`, `mislabelled`, `structure` and `values`. `each` and `find` take
the same choices:

```python
from awkward_files import find, get

damaged_csv_files = find(format="csv", kind="damage")

file = get("csv-semicolons")
file.what  # 'Semicolons separate the fields, because the commas are decimal points.'
file.seen  # 'Excel in most of Europe, where 1.5 is written 1,5.'
file.reader  # "Let the caller choose the separator, and don't split the numbers."
file.data  # b'item;price\r\ntea;1,50\r\ncake;2,75\r\n'
```

A file also has `filename`, `format`, `kind`, `valid`, `read_with`, `content` and `sha256`, and `save(folder)` writes
it to a folder that exists.

## Other languages

This writes the files to a folder, with everything known about them in `awkward-files.json`:

```sh
awkward-files export some-folder
```

It takes the same choices as `list`. Files that are already in the folder stay there, so use a new one if you change
your choices. Run it once and keep the folder with your tests, or run it in CI. The files are the same, byte for byte,
on Linux, macOS and Windows.

If you commit the folder to Git, first add this line to a file called `.gitattributes` next to it. Otherwise Git may change
the line endings, above all on Windows, and with them what is awkward about the files:

```text
some-folder/** -text
```

JavaScript rounds the numbers in `json-big-numbers`, in `awkward-files.json` as well as in the file. A reader that rounds
them would therefore look right, so check for the digits `9007199254740993` instead.

## Is it safe?

Yes. There is no malware, no archive that unpacks to something huge, and no file name that climbs out of its folder.
The tests check the last two for every ZIP and workbook, and that every file is under 200 KB. The code in this
repository builds each file when you ask for it, so there are no binary files to take on trust. The package installs
nothing else.

## Limitations

- New versions will add files, so an upgrade can make your tests fail without a change to your code. Pin the version if
  that would be a nuisance.
- Each file has been checked with two or three independent readers. Only one of them gets `xlsx-error-values` and
  `zip-repeated-name` right, and no file has been opened in Excel, LibreOffice,
  Acrobat or a web browser.
- There are no old Office formats (`.xls`, `.doc`), Word files, Parquet, XML, audio or video.
- The files are about reading them correctly. They aren't a security test, and won't show how your code copes with an
  attack.

[What Python's readers do with each file](https://github.com/opensourcedragon/awkward-files/blob/main/docs/readers.md) has a table for `csv`, `json`, pandas, polars, openpyxl,
Pillow and others. [Stress test](https://github.com/opensourcedragon/awkward-files/blob/main/docs/stress-test.md) says how the files and their descriptions were checked.

## Alternatives

- [Big List of Naughty Strings](https://github.com/minimaxir/big-list-of-naughty-strings) does this for text that people
  type in, and gave this project the idea.
- [naughty-files](https://github.com/fractalsaurabh0710/naughty-files) is a folder of files to clone, meant for upload
  forms, and says for each whether to accept or refuse it.
- [JSONTestSuite](https://github.com/nst/JSONTestSuite) and [csv-spectrum](https://github.com/max-mapper/csv-spectrum)
  cover one format each. JSONTestSuite goes much deeper into JSON than this does.

## Contributing

Has a file ever broken your code? Adding one like it takes one Python function and a description, and the tests pick
it up by themselves. [CONTRIBUTING.md](https://github.com/opensourcedragon/awkward-files/blob/main/CONTRIBUTING.md) shows how.

## License

[MIT](https://github.com/opensourcedragon/awkward-files/blob/main/LICENSE). That covers the files too, so you can copy them into your own project.
