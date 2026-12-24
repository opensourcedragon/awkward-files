# awkward-files

Small, harmless, awkward files for testing code that reads files.

**This project is in early development.** It has 97 files so far, isn't on PyPI yet, and anything may change.

The files are things like a CSV in UTF-16, a sideways photo and a spreadsheet with merged cells. Each one says what is awkward about it, where files like it turn up, and what a good reader should do with it. Valid files also
come with the content a reader should get, so your tests can catch wrong data as well as crashes.

| Format | Files |
| --- | --- |
| csv | 17 |
| image | 13 |
| json | 15 |
| pdf | 11 |
| text | 12 |
| xlsx | 16 |
| zip | 13 |

The files are built by the code in this repository when you ask for them. None of them is harmful: there is no malware,
no archive that unpacks to something huge, and no path trick.

## Try it

```sh
pip install git+https://github.com/opensourcedragon/awkward-files
```

This runs a test once for each valid CSV file:

```python
from awkward_files import each
from my_app import read_table


@each(format="csv", valid=True)
def test_read_table(awkward_file, tmp_path):
    path = awkward_file.save(tmp_path)
    # Some files need an `encoding` or a `delimiter`, which no reader could be sure of by itself.
    assert read_table(path, **awkward_file.read_with) == awkward_file.content
```

Use `valid=False` for files that your code should refuse, and `kind="encoding"` for one kind of awkwardness. `find()`
takes the same choices and returns a list, and `get("csv-utf-16")` returns one file.

For other languages, write the files and a JSON description of them to a folder:

```sh
awkward-files export some-folder
```

It needs Python 3.11 or later and nothing else.

## What the files show

[What Python's readers do with each file](docs/readers.md) has a table for `csv`, `json`, pandas, polars, openpyxl, Pillow
and others. [Stress test](docs/stress-test.md) says how the files and their descriptions were checked.

## License

MIT
