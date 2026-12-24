# Stress test

What was tried on 24 December 2026, with 97 files, and what came of it.

## The same bytes on every system

CI exports every file on Linux and Windows and compares the folders byte for byte. A second workflow does the same for
macOS and Linux. It runs on every push, so a file that differs fails the build.

| System | Python | Result |
| --- | --- | --- |
| Linux | 3.11, 3.12, 3.13, 3.14, 3.15 | identical |
| Windows | 3.11, 3.15 | identical to Linux |
| macOS | 3.11, 3.15 | identical to Linux, before the change below |

The macOS result is for commit `003da84`. One file, `pdf-packed-objects`, has been rebuilt since then, and its macOS check
was still waiting for a free Mac when this was written.

On Linux, changing the time zone, the language, the hash seed and Python's optimisation level made no difference either.

## Every description is true

- **Valid files** are read by two independent readers for each format, and what they return is compared with the
  description. For text and ZIP the second reader is a Linux command (`iconv` and `unzip`), so on Windows and macOS those
  formats have only Python's own.
- **Broken files** must be refused by at least one reader, and accepted by all of them once only the stated flaw has been
  undone.
- **What is awkward** is checked for every file in `tests/test_claims.py`. For example, the progressive JPEG really is
  progressive, and the cut-off files are the start of a whole one.

This found one wrong description. `pdf-packed-objects` said that searching the file misses the page, but its streams
weren't compressed, so a search did find it. The file was fixed.

By hand, on Linux, the files also went through Poppler (PDF), FFmpeg (images), libarchive (ZIP) and jq (JSON). Poppler
agreed on the text and page sizes of every valid PDF, FFmpeg on the format and stored size of every valid image, and jq on
every valid JSON file. libarchive listed the right files in every valid ZIP, but didn't decode the old DOS names.

Known limits:

- In `xlsx-error-values`, only one independent reader (openpyxl) returns the error values. The other opens the file but
  returns empty cells, so the stored XML is checked as well.
- In `zip-repeated-name`, `unzip` extracts both files to the same place. It does show both when printing them.
- No file has been opened in Excel, LibreOffice, Acrobat or a web browser.

## What Python's readers do

Every file went through the everyday way of using Python's own readers, pandas, polars, openpyxl, Pillow and pypdf, each
in a process of its own with a one-minute limit. **The full table is in [readers.md](readers.md).** Nothing crashed and
nothing hung on Linux, and CI repeats this on Linux, Windows and macOS with Python 3.15.

These are the cases where code gets wrong data without an error. Most are documented choices and not bugs, but they are what
the files are for:

| Reader | What it does |
| --- | --- |
| `csv.reader` | Keeps a byte order mark as part of the first column's name. Accepts an unclosed quote, and swallows the rest of the file into one field. |
| `pandas.read_csv` | Turns `00420` into 420, and the surname `None` and the country code `NA` into missing values. |
| `polars.read_csv` | Turns `00420` into 420, returns blank lines as empty rows, and takes a file with old Mac line endings for a header with no rows. |
| `json` | Accepts `NaN` and `Infinity`, which aren't JSON. |
| `polars.read_json` | Keeps the first of two repeated keys, where `json` keeps the last. The standard allows either. |
| `str.splitlines` | Splits lines at rarer characters, such as a form feed, where reading a file line by line doesn't. |
| openpyxl | Leaves out a sheet that is missing from a damaged file. Returns formulas and not their answers, unless given `data_only`. |
| openpyxl, `read_only` | Trusts a wrong size note in the file, and returns one cell out of six. |
| `pandas.read_excel` | Turns `#DIV/0!` and `#N/A` into missing values. |
| `polars.read_excel` | Turns them into empty cells, and then drops the row, because all of it looks empty. |
| Pillow | Doesn't turn a sideways photo, unless you call `ImageOps.exif_transpose`. |
| `zipfile` | Returns the second file twice when two have the same name and you read them by name. |
| `shutil.unpack_archive` | Has no setting for the encoding of file names, so it garbles unmarked UTF-8 ones. |

The table shows one set of versions, listed at its top. Other versions may differ.
