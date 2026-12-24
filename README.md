# awkward-files

Small, harmless, awkward files for testing code that reads files.

**This project is in early development.** It has two files so far, isn't on PyPI yet, and anything may change.

The plan is a collection of files such as a CSV in UTF-16, a sideways photo and a spreadsheet with merged cells. Each
one says what is awkward about it, where files like it turn up, and what a good reader should do with it. Valid files
also come with the content a reader should get, so your tests can catch wrong data as well as crashes.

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
    encoding = awkward_file.read_with.get("encoding", "utf-8")
    assert read_table(path, encoding=encoding) == awkward_file.content
```

For other languages, write the files and a JSON description of them to a folder:

```sh
awkward-files export some-folder
```

It needs Python 3.11 or later and nothing else.

## License

MIT
