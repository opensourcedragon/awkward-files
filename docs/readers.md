# What Python's readers do with each file

Made by `tests/survey.py`, so don't edit it by hand. It calls each reader the way most
people do, telling it the encoding and delimiter when the file needs them.

Python 3.15.3 on Linux, fastexcel 0.22.0, openpyxl 3.1.5, pandas 3.1.2, pillow 13.0.0, polars 2.2.0, pypdf 7.4.2.

- **right**: returns what the file's description says. `42` counts as right for `"42"`.
- **DIFFERENT**: returns something else, without an error. It isn't always a bug: many
  of these are documented choices. But code that doesn't expect it gets wrong data.
- **error**: raises an error. Good for a broken file, and a problem for a valid one.
- **opens**: returns something for a broken file, without an error.
- **CRASH** or **HANG**: the process died, or gave no answer in a minute.

## csv

| File | | csv.reader | pandas.read_csv | polars.read_csv |
| --- | --- | --- | --- | --- |
| csv-blank-lines | valid | DIFFERENT | right | DIFFERENT |
| csv-byte-order-mark | valid | DIFFERENT | right | right |
| csv-doubled-quotes | valid | right | right | right |
| csv-empty | broken | opens | error | error |
| csv-formula-lookalikes | valid | right | right | right |
| csv-header-only | valid | right | right | right |
| csv-leading-zeros | valid | right | DIFFERENT | DIFFERENT |
| csv-long-field | valid | error | right | right |
| csv-missing-lookalikes | valid | right | DIFFERENT | right |
| csv-newline-in-quotes | valid | right | right | right |
| csv-old-mac-line-endings | valid | right | right | DIFFERENT |
| csv-repeated-column | valid | right | DIFFERENT | DIFFERENT |
| csv-semicolons | valid | right | right | right |
| csv-unclosed-quote | broken | opens | error | error |
| csv-unquoted-comma | broken | opens | error | error |
| csv-utf-16 | valid | right | right | right |
| csv-windows-1252 | valid | right | right | right |

What they returned or said, where it wasn't what you'd hope:

- csv-blank-lines, csv.reader: `[['name', 'age'], [], ['Ana', '31'], [], [], ['Ben', '42'], []]`
- csv-blank-lines, polars.read_csv: `[['name', 'age'], [None, None], ['Ana', 31], [None, None], [None, None], ['Ben', 42], [None, None]]`
- csv-byte-order-mark, csv.reader: `[['\ufeffid', 'name'], ['1', 'Zoë']]`
- csv-empty, csv.reader: `[]`
- csv-leading-zeros, pandas.read_csv: `[['code', 'account'], [420, 12345678901234567890], [7, 0]]`
- csv-leading-zeros, polars.read_csv: `[['code', 'account'], [420, 12345678901234567890], [7, 0]]`
- csv-long-field, csv.reader: Error: field larger than field limit (131072)
- csv-missing-lookalikes, pandas.read_csv: `[['surname', 'country'], ['Null', nan], [nan, nan], ['Ito', nan]]`
- csv-old-mac-line-endings, polars.read_csv: `[['name', 'age\rAna', '31\rBen', '42']]`
- csv-repeated-column, pandas.read_csv: `[['name', 'amount', 'amount.1'], ['Ana', 10, 12], ['Ben', 20, 24]]`
- csv-repeated-column, polars.read_csv: `[['name', 'amount', 'amount_duplicated_0'], ['Ana', 10, 12], ['Ben', 20, 24]]`
- csv-unclosed-quote, csv.reader: `[['name', 'age'], ['Ana,31\r\nBen,42\r\n']]`
- csv-unquoted-comma, csv.reader: `[['name', 'age'], ['Jones', '42'], ['Smith', ' Ana', '31']]`

## image

| File | | Pillow | Pillow, with exif_transpose |
| --- | --- | --- | --- |
| bmp-top-down | valid | right | right |
| gif-animated | valid | right | right |
| jpeg-cmyk | valid | right | right |
| jpeg-cut-off | broken | error | error |
| jpeg-odd-size | valid | right | right |
| jpeg-progressive | valid | right | right |
| jpeg-sideways | valid | DIFFERENT | right |
| png-16-bit | valid | right | right |
| png-called-jpg | valid | right | right |
| png-interlaced | valid | right | right |
| png-one-pixel | valid | right | right |
| png-see-through-palette | valid | right | right |
| png-wrong-checksum | broken | error | error |

What they returned or said, where it wasn't what you'd hope:

- jpeg-sideways, Pillow: `{'width': 32, 'height': 16, 'corners': {'top left': [200, 40, 40, 255], 'top right': [40, 160, 60, 255], 'bottom right': [40, 70, 200, 255], 'bottom left': [...`

## json

| File | | json.load, UTF-8 text | json.loads, bytes | pandas.read_json | polars.read_json |
| --- | --- | --- | --- | --- | --- |
| json-big-numbers | valid | right | right | right | right |
| json-byte-order-mark | broken | error | opens | error | opens |
| json-comments | broken | error | error | error | error |
| json-cut-off | broken | error | error | error | error |
| json-empty | broken | error | error | error | error |
| json-escaped-emoji | valid | right | right | error | right |
| json-just-null | valid | right | right | DIFFERENT | error |
| json-not-a-number | broken | opens | opens | error | error |
| json-python-printout | broken | error | error | error | error |
| json-raw-line-break | broken | error | error | error | error |
| json-really-html | broken | error | error | error | error |
| json-really-json-lines | broken | error | error | error | error |
| json-repeated-key | valid | right | right | error | DIFFERENT |
| json-trailing-comma | broken | error | error | error | error |
| json-utf-16 | broken | error | opens | error | error |

What they returned or said, where it wasn't what you'd hope:

- json-byte-order-mark, json.loads, bytes: `{'name': 'Ana'}`
- json-byte-order-mark, polars.read_json: `[{'name': 'Ana'}]`
- json-escaped-emoji, pandas.read_json: ValueError: If using all scalar values, you must pass an index
- json-just-null, pandas.read_json: `[]`
- json-just-null, polars.read_json: ComputeError: can only deserialize json objects
- json-not-a-number, json.load, UTF-8 text: `{'mean': nan, 'lowest': -inf, 'count': 0}`
- json-not-a-number, json.loads, bytes: `{'mean': nan, 'lowest': -inf, 'count': 0}`
- json-repeated-key, pandas.read_json: ValueError: If using all scalar values, you must pass an index
- json-repeated-key, polars.read_json: `[{'port': 8080, 'debug': False}]`
- json-utf-16, json.loads, bytes: `{'name': 'Zoë'}`

## pdf

| File | | pypdf |
| --- | --- | --- |
| pdf-cropped-page | valid | right |
| pdf-cut-off | broken | error |
| pdf-edited-at-the-end | valid | right |
| pdf-empty-password | valid | right |
| pdf-inherited-page-size | valid | right |
| pdf-mixed-page-sizes | valid | right |
| pdf-own-letter-numbers | valid | right |
| pdf-packed-objects | valid | right |
| pdf-picture-only | valid | right |
| pdf-really-html | broken | error |
| pdf-sideways-page | valid | right |

## text

| File | | open, line by line | read_text().splitlines() |
| --- | --- | --- | --- |
| text-cut-off-character | broken | error | error |
| text-empty | valid | right | right |
| text-false-line-breaks | valid | right | DIFFERENT |
| text-invisible-characters | valid | right | right |
| text-long-line | valid | right | right |
| text-mixed-line-endings | valid | right | right |
| text-no-final-newline | valid | right | right |
| text-shift-jis | valid | right | right |
| text-two-encodings | broken | error | error |
| text-two-kinds-of-accent | valid | right | right |
| text-utf-16-without-mark | valid | right | right |
| text-zero-bytes | valid | right | right |

What they returned or said, where it wasn't what you'd hope:

- text-false-line-breaks, read_text().splitlines(): `['web', 'page', 'form', 'feed', 'tab', 'next', 'end']`

## xlsx

| File | | openpyxl | openpyxl, data_only | openpyxl, data_only and read_only | pandas.read_excel | polars.read_excel |
| --- | --- | --- | --- | --- | --- | --- |
| xlsx-cut-off | broken | error | error | error | error | error |
| xlsx-dates-from-1904 | valid | right | right | right | right | right |
| xlsx-empty-first-sheet | valid | right | right | right | right | error |
| xlsx-error-values | valid | DIFFERENT | right | right | DIFFERENT | DIFFERENT |
| xlsx-formula-without-answer | valid | DIFFERENT | right | right | right | right |
| xlsx-formulas | valid | DIFFERENT | right | right | right | right |
| xlsx-hidden-sheet | valid | right | right | right | right | right |
| xlsx-merged-cells | valid | right | right | right | right | right |
| xlsx-missing-sheet | broken | opens | opens | opens | error | error |
| xlsx-numbers-as-text | valid | right | right | right | right | right |
| xlsx-odd-sheet-names | valid | right | right | right | right | right |
| xlsx-partly-bold-text | valid | right | right | right | right | right |
| xlsx-really-csv | broken | error | error | error | error | error |
| xlsx-starts-at-c3 | valid | right | right | right | right | DIFFERENT |
| xlsx-text-inside-cells | valid | right | right | right | right | right |
| xlsx-wrong-size-hint | valid | right | right | DIFFERENT | right | right |

What they returned or said, where it wasn't what you'd hope:

- xlsx-empty-first-sheet, polars.read_excel: NoDataError: empty Excel sheet If you want to read this as an empty DataFrame, set `raise_if_empty=False`.
- xlsx-error-values, openpyxl: `{'Means': [('mean', 'match'), ('=1/0', '#N/A'), (4, 'yes')]}`
- xlsx-error-values, pandas.read_excel: `{'Means': [['mean', 'match'], [nan, nan], [4, 'yes']]}`, with the warning: The default engine for reading 'xlsx' files will change from 'openpyxl' to 'calamine' in a future version. Pass engine='openpyxl' (or set the 'io.excel.xlsx....
- xlsx-error-values, polars.read_excel: `{'Means': [['mean', 'match'], ['4', 'yes']]}`
- xlsx-formula-without-answer, openpyxl: `{'Bill': [('tea', 2), ('cake', 3), ('total', '=SUM(B1:B2)')]}`
- xlsx-formulas, openpyxl: `{'Bill': [('tea', 2), ('cake', 3), ('total', '=SUM(B1:B2)')]}`
- xlsx-missing-sheet, openpyxl: `{}`
- xlsx-missing-sheet, openpyxl, data_only: `{}`
- xlsx-missing-sheet, openpyxl, data_only and read_only: `{}`
- xlsx-starts-at-c3, polars.read_excel: `{'Sheet1': [['name', 'age'], ['Ana', '31']]}`
- xlsx-wrong-size-hint, openpyxl, data_only and read_only: `{'Sheet1': [('name',)]}`

## zip

| File | | zipfile | shutil.unpack_archive |
| --- | --- | --- | --- |
| zip-cut-off | broken | error | error |
| zip-data-in-front | valid | right | right |
| zip-empty | valid | right | right |
| zip-long-comment | valid | right | right |
| zip-mac-extras | valid | right | right |
| zip-names-differ-by-case | valid | right | right |
| zip-no-dates | valid | right | right |
| zip-old-dos-names | valid | right | right |
| zip-repeated-name | valid | DIFFERENT | DIFFERENT |
| zip-sizes-after-data | valid | right | right |
| zip-small-zip64 | valid | right | right |
| zip-unmarked-utf-8-names | valid | right | DIFFERENT |
| zip-wrong-checksum | broken | error | error |

What they returned or said, where it wasn't what you'd hope:

- zip-repeated-name, zipfile: `[['report.txt', 'Second version.\n'], ['report.txt', 'Second version.\n']]`
- zip-repeated-name, shutil.unpack_archive: `[['report.txt', 'Second version.\n']]`
- zip-unmarked-utf-8-names, shutil.unpack_archive: `[['Krak├│w.txt', 'Krakow\n'], ['µ¥▒Σ║¼.txt', 'Tokyo\n']]`
