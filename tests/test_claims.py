"""Check that every file really is awkward in the way its description says.

A plain UTF-8 file would pass the tests in test_catalogue.py too, if it were called csv-utf-16 by
mistake. A file without a check here gives a warning.
"""

import io
import json
import re
import struct
import sys
import unicodedata
import warnings
import zipfile
from collections.abc import Callable
from pathlib import Path
from typing import Any

import openpyxl
import pypdf
import pytest
from PIL import Image

from awkward_files import AwkwardFile, each, find, get

CHECKS: dict[str, Callable[[AwkwardFile], Any]] = {}


def check(function: Callable[[AwkwardFile], Any]) -> Callable[[AwkwardFile], Any]:
    CHECKS[function.__name__.replace("_", "-")] = function
    return function


@each()
def test_it_is_awkward_in_the_way_it_says(awkward_file: AwkwardFile) -> None:
    if awkward_file.id not in CHECKS:
        warnings.warn(f"no check in test_claims.py for {awkward_file.id}", stacklevel=1)
        return
    assert CHECKS[awkward_file.id](awkward_file) is not False


def test_every_check_is_for_a_real_file() -> None:
    assert set(CHECKS) <= {file.id for file in find()}


def part(file: AwkwardFile, name: str) -> str:
    """The XML of one part of a workbook."""
    with zipfile.ZipFile(io.BytesIO(file.data)) as book:
        return book.read(name).decode()


def sheet(file: AwkwardFile, number: int = 1) -> str:
    return part(file, f"xl/worksheets/sheet{number}.xml")


def picture(file: AwkwardFile) -> Image.Image:
    return Image.open(io.BytesIO(file.data))


def entries(file: AwkwardFile) -> list[zipfile.ZipInfo]:
    with zipfile.ZipFile(io.BytesIO(file.data)) as archive:
        return archive.infolist()


def pdf(file: AwkwardFile) -> pypdf.PdfReader:
    return pypdf.PdfReader(io.BytesIO(file.data))


def is_cut_from_the_repaired_file(file: AwkwardFile) -> None:
    assert file.repair
    whole = file.repair(file.data)
    assert whole.startswith(file.data)
    assert len(whole) > len(file.data)


for id in ("jpeg-cut-off", "json-cut-off", "pdf-cut-off", "xlsx-cut-off", "zip-cut-off"):
    CHECKS[id] = is_cut_from_the_repaired_file
CHECKS["text-cut-off-character"] = is_cut_from_the_repaired_file
for id in ("csv-empty", "json-empty", "text-empty"):
    CHECKS[id] = lambda file: file.data == b""
for id in ("json-really-html", "pdf-really-html"):
    CHECKS[id] = lambda file: file.data.startswith(b"<!DOCTYPE html>")

# --- CSV and text ---------------------------------------------------------------------------------


@check
def csv_blank_lines(file: AwkwardFile) -> None:
    lines = file.data.split(b"\r\n")
    assert b"" in lines[1:-3]
    assert lines[-2:] == [b"", b""]


@check
def csv_byte_order_mark(file: AwkwardFile) -> None:
    assert file.data.startswith(b"\xef\xbb\xbf")
    file.data.decode("utf-8")


@check
def csv_doubled_quotes(file: AwkwardFile) -> None:
    assert re.search(rb'"[^"\n]*,[^"\n]*""', file.data)


@check
def csv_formula_lookalikes(file: AwkwardFile) -> None:
    starts = {field[0] for row in file.content[1:] for field in row}
    assert starts == set("=+-@")


@check
def csv_header_only(file: AwkwardFile) -> None:
    assert len(file.data.splitlines()) == 1


@check
def csv_leading_zeros(file: AwkwardFile) -> None:
    fields = [field for row in file.content[1:] for field in row]
    assert all(field.isdigit() for field in fields)
    assert any(field.startswith("0") and len(field) > 1 for field in fields)
    assert any(int(field) > 2**64 - 1 or len(field) > 16 for field in fields)


@check
def csv_long_field(file: AwkwardFile) -> None:
    assert max(len(field) for row in file.content for field in row) == 150_000


@check
def csv_missing_lookalikes(file: AwkwardFile) -> None:
    fields = {field.lower() for row in file.content[1:] for field in row}
    assert {"na", "none", "null", "nan"} <= fields


@check
def csv_newline_in_quotes(file: AwkwardFile) -> None:
    assert re.search(rb'"[^"]*\n[^"]*"', file.data)


@check
def csv_old_mac_line_endings(file: AwkwardFile) -> None:
    assert b"\n" not in file.data
    assert file.data.count(b"\r") == len(file.content)


@check
def csv_repeated_column(file: AwkwardFile) -> None:
    header = file.content[0]
    assert len(header) - len(set(header)) == 1


@check
def csv_tabs(file: AwkwardFile) -> None:
    rows = file.data.splitlines()
    assert all(row.count(b"\t") == 1 for row in rows)
    assert any(b"," in row.split(b"\t")[0] for row in rows[1:])


@check
def csv_semicolons(file: AwkwardFile) -> None:
    assert re.search(rb"\d,\d", file.data)
    assert b";" in file.data


@check
def csv_unclosed_quote(file: AwkwardFile) -> None:
    assert file.data.count(b'"') == 1


@check
def csv_unquoted_comma(file: AwkwardFile) -> None:
    commas = [line.count(b",") for line in file.data.splitlines()]
    assert sorted(commas) == [1, 1, 2]
    assert b'"' not in file.data


@check
def csv_utf_16(file: AwkwardFile) -> None:
    assert file.data[:2] in (b"\xff\xfe", b"\xfe\xff")
    assert len(file.data) == 2 + 2 * len(file.data.decode("utf-16"))


@check
def csv_windows_1252(file: AwkwardFile) -> None:
    assert {0x80, 0x93, 0x94, 0x92} <= set(file.data)
    with pytest.raises(UnicodeDecodeError):
        file.data.decode()


@check
def text_false_line_breaks(file: AwkwardFile) -> None:
    assert len(file.data.decode().splitlines()) > len(file.content)
    assert sum(len(line.splitlines()) > 1 for line in file.content) == 2


@check
def text_invisible_characters(file: AwkwardFile) -> None:
    text = "".join(file.content)
    assert sum(unicodedata.category(letter) == "Cf" for letter in text) >= 2
    assert "\N{NO-BREAK SPACE}" in text


@check
def text_long_line(file: AwkwardFile) -> None:
    assert len(file.data.decode()) == 150_000
    assert not set(b"\r\n") & set(file.data)


@check
def text_mixed_line_endings(file: AwkwardFile) -> None:
    rest = file.data.replace(b"\r\n", b"", 1)
    assert rest != file.data
    assert b"\r" in rest
    assert b"\n" in rest


@check
def text_no_final_newline(file: AwkwardFile) -> None:
    assert b"\n" in file.data
    assert not file.data.endswith((b"\n", b"\r"))


@check
def text_shift_jis(file: AwkwardFile) -> None:
    assert b"\\" in file.data
    assert "\\" not in file.data.decode("shift_jis")


@check
def text_two_encodings(file: AwkwardFile) -> None:
    good, bad = [], []
    for line in file.data.splitlines():
        try:
            good.append(line.decode())
        except UnicodeDecodeError:
            bad.append(line.decode("latin-1"))
    assert bad == ["Zoë"]
    assert not all(line.isascii() for line in good)


@check
def text_two_kinds_of_accent(file: AwkwardFile) -> None:
    first, second = file.content
    assert first != second
    assert unicodedata.normalize("NFC", first) == unicodedata.normalize("NFC", second)


@check
def text_utf_16_without_mark(file: AwkwardFile) -> None:
    assert file.data[:2] not in (b"\xff\xfe", b"\xfe\xff")
    assert file.data[1] == 0


@check
def text_zero_bytes(file: AwkwardFile) -> None:
    assert re.search(rb"[^\0]\0{4,}[^\0]|\n\0{4,}[^\0]", file.data)


# --- JSON -----------------------------------------------------------------------------------------


@check
def json_big_numbers(file: AwkwardFile) -> None:
    numbers = file.content["ids"]
    assert all(int(float(number)) != number for number in numbers)


@check
def json_byte_order_mark(file: AwkwardFile) -> None:
    assert file.data.startswith(b"\xef\xbb\xbf")
    json.loads(file.data[3:].decode())


@check
def json_comments(file: AwkwardFile) -> None:
    assert b"//" in file.data
    assert b"/*" in file.data
    json.loads(re.sub(rb"//.*|/\*.*?\*/", b"", file.data))


@check
def json_escaped_emoji(file: AwkwardFile) -> None:
    assert re.search(rb"\\ud83d\\u[d-f][0-9a-f]{3}", file.data, re.IGNORECASE)


@check
def json_just_null(file: AwkwardFile) -> None:
    assert file.data.strip() == b"null"


@check
def json_not_a_number(file: AwkwardFile) -> None:
    json.loads(re.sub(rb"NaN|-?Infinity", b"0", file.data), parse_constant=pytest.fail)
    assert b"NaN" in file.data
    assert b"Infinity" in file.data


@check
def json_python_printout(file: AwkwardFile) -> None:
    import ast

    value = ast.literal_eval(file.data.decode())
    assert {True, None} <= set(value.values())


@check
def json_raw_line_break(file: AwkwardFile) -> None:
    json.loads(file.data, strict=False)
    assert re.search(rb'"[^"]*\n[^"]*"\}', file.data)


@check
def json_really_json_lines(file: AwkwardFile) -> None:
    assert len([json.loads(line) for line in file.data.splitlines()]) > 1


@check
def json_repeated_key(file: AwkwardFile) -> None:
    pairs = json.loads(file.data, object_pairs_hook=list)
    assert len({key for key, _ in pairs}) == len(pairs) - 1
    assert len({str(value) for _, value in pairs}) == len(pairs)


@check
def json_trailing_comma(file: AwkwardFile) -> None:
    assert re.search(rb",\s*\]", file.data)
    assert re.search(rb",\s*\}", file.data)
    json.loads(re.sub(rb",(\s*[\]}])", rb"\1", file.data))


@check
def json_utf_16(file: AwkwardFile) -> None:
    json.loads(file.data.decode("utf-16"))
    with pytest.raises(UnicodeDecodeError):
        file.data.decode()


# --- Images ---------------------------------------------------------------------------------------


@check
def bmp_top_down(file: AwkwardFile) -> None:
    assert file.data[:2] == b"BM"
    assert struct.unpack_from("<i", file.data, 22)[0] < 0


@check
def gif_animated(file: AwkwardFile) -> None:
    image = picture(file)
    first = image.convert("RGB").tobytes()
    assert image.n_frames == 2
    image.seek(1)
    assert image.convert("RGB").tobytes() != first


@check
def jpeg_cmyk(file: AwkwardFile) -> None:
    image = picture(file)
    assert image.mode == "CMYK"
    assert "adobe" in image.info
    # No black ink is used, which is stored as 255. Pillow turns inverted values back.
    assert image.getchannel("K").getextrema() == (0, 0)


@check
def jpeg_odd_size(file: AwkwardFile) -> None:
    assert picture(file).size == (13, 11)


@check
def jpeg_progressive(file: AwkwardFile) -> None:
    assert picture(file).info.get("progressive")
    assert file.data.count(b"\xff\xda") > 1


@check
def jpeg_sideways(file: AwkwardFile) -> None:
    image = picture(file)
    assert image.getexif()[0x0112] == 6
    assert image.width > image.height


@check
def png_16_bit(file: AwkwardFile) -> None:
    assert file.data[24] == 16


@check
def png_called_jpg(file: AwkwardFile) -> None:
    assert file.filename.endswith(".jpg")
    assert picture(file).format == "PNG"


@check
def png_interlaced(file: AwkwardFile) -> None:
    assert picture(file).info["interlace"] == 1
    # The other tests only look at the corners. This is the same picture, stored the usual way.
    plain = picture(get("png-called-jpg")).convert("RGB")
    assert picture(file).convert("RGB").tobytes() == plain.tobytes()


@check
def png_one_pixel(file: AwkwardFile) -> None:
    assert picture(file).size == (1, 1)


@check
def png_see_through_palette(file: AwkwardFile) -> None:
    image = picture(file)
    assert image.mode == "P"
    colours = image.convert("RGBA").getcolors()
    assert len(colours) == 4
    assert sum(colour[3] == 0 for _, colour in colours) == 1


@check
def png_wrong_checksum(file: AwkwardFile) -> None:
    assert file.repair
    repaired = file.repair(file.data)
    assert len(repaired) == len(file.data)
    assert sum(a != b for a, b in zip(repaired, file.data, strict=True)) == 1


# --- PDF ------------------------------------------------------------------------------------------


@check
def pdf_cropped_page(file: AwkwardFile) -> None:
    page = pdf(file).pages[0]
    assert page.cropbox != page.mediabox
    assert tuple(page.cropbox.lower_left) != (0, 0)


@check
def pdf_edited_at_the_end(file: AwkwardFile) -> None:
    assert file.data.count(b"%%EOF") == 2
    assert b"Draft price 10".hex().encode() in file.data.lower()
    assert "Draft" not in pdf(file).pages[0].extract_text()


@check
def pdf_empty_password(file: AwkwardFile) -> None:
    reader = pdf(file)
    assert reader.is_encrypted
    assert reader.decrypt("") != pypdf.PasswordType.NOT_DECRYPTED
    assert b"Locked page" not in file.data


@check
def pdf_inherited_page_size(file: AwkwardFile) -> None:
    pages = pdf(file).pages
    assert file.data.count(b"/MediaBox") == 1
    assert len(pages) == 2


@check
def pdf_mixed_page_sizes(file: AwkwardFile) -> None:
    sizes = [(page.mediabox.width, page.mediabox.height) for page in pdf(file).pages]
    assert len(set(sizes)) == 3
    assert any(width > height for width, height in sizes)


@check
def pdf_own_letter_numbers(file: AwkwardFile) -> None:
    drawn = pdf(file).pages[0].get_contents().get_data()
    assert not any(word in drawn for word in (b"Zo", b"paid"))
    assert b"/ToUnicode" in file.data


@check
def pdf_packed_objects(file: AwkwardFile) -> None:
    assert b"/ObjStm" in file.data
    assert not re.search(rb"/Type\s*/Page\b", file.data)
    assert b"\nxref" not in file.data


@check
def pdf_picture_only(file: AwkwardFile) -> None:
    page = pdf(file).pages[0]
    assert len(page.images) == 1
    assert b"/Font" not in file.data


@check
def pdf_sideways_page(file: AwkwardFile) -> None:
    page = pdf(file).pages[0]
    assert page.rotation == 90
    assert page.mediabox.width < page.mediabox.height


# --- XLSX -----------------------------------------------------------------------------------------


@check
def xlsx_dates_from_1904(file: AwkwardFile) -> None:
    assert re.search(r'date1904="(1|true)"', part(file, "xl/workbook.xml"))


@check
def xlsx_empty_first_sheet(file: AwkwardFile) -> None:
    assert "<c " not in sheet(file, 1)
    assert "<c " in sheet(file, 2)


@check
def xlsx_error_values(file: AwkwardFile) -> None:
    # Only one of the readers in readers.py returns these, so look at what is stored as well.
    cells = re.findall(r'<c r="(\w+)"[^>]*t="e"[^>]*>.*?<v>([^<]*)</v>', sheet(file))
    assert cells == [("A2", "#DIV/0!"), ("B2", "#N/A")]


@check
def xlsx_formula_without_answer(file: AwkwardFile) -> None:
    assert re.search(r"<f>[^<]+</f>(<v\s*/>|<v></v>)?</c>", sheet(file))


@check
def xlsx_formulas(file: AwkwardFile) -> None:
    assert re.search(r"<f>[^<]+</f><v>5</v>", sheet(file))


@check
def xlsx_hidden_sheet(file: AwkwardFile) -> None:
    book = openpyxl.load_workbook(io.BytesIO(file.data))
    assert [sheet.sheet_state for sheet in book.worksheets] == ["hidden", "visible"]


@check
def xlsx_merged_cells(file: AwkwardFile) -> None:
    book = openpyxl.load_workbook(io.BytesIO(file.data))
    assert len(book.worksheets[0].merged_cells.ranges) == 2


@check
def xlsx_missing_sheet(file: AwkwardFile) -> None:
    listed = part(file, "xl/_rels/workbook.xml.rels")
    parts = {f"xl/{name}" for name in re.findall(r'Target="(worksheets/[^"]+)"', listed)}
    assert parts
    assert not parts & {item.filename for item in entries(file)}


@check
def xlsx_numbers_as_text(file: AwkwardFile) -> None:
    book = openpyxl.load_workbook(io.BytesIO(file.data))
    types = [cell.data_type for row in book.worksheets[0].iter_rows(min_row=2) for cell in row]
    assert set(types) == {"s", "n"}
    for row in file.content["Stock"][1:]:
        float(row[0])


@check
def xlsx_odd_sheet_names(file: AwkwardFile) -> None:
    names = "".join(file.content)
    assert all(letter in names for letter in " '&\N{GRINNING FACE}")


@check
def xlsx_partly_bold_text(file: AwkwardFile) -> None:
    texts = part(file, "xl/sharedStrings.xml") if "sharedStrings" in str(entries(file)) else ""
    xml = texts + sheet(file)
    assert len(re.findall(r"<r>", xml)) == 3
    assert len(re.findall(r"<b\s*/>", xml)) == 1


@check
def xlsx_really_csv(file: AwkwardFile) -> None:
    assert file.filename.endswith(".xlsx")
    assert file.data.decode().count(",") == 2


@check
def xlsx_starts_at_c3(file: AwkwardFile) -> None:
    cells = re.findall(r'<c r="([A-Z]+)(\d+)"', sheet(file))
    assert cells[0] == ("C", "3")
    assert all(column >= "C" and int(row) >= 3 for column, row in cells)


@check
def xlsx_text_inside_cells(file: AwkwardFile) -> None:
    assert 't="inlineStr"' in sheet(file)
    assert "<si>" not in part(file, "xl/sharedStrings.xml")


@check
def xlsx_wrong_size_hint(file: AwkwardFile) -> None:
    assert re.search(r'<dimension ref="A1(:A1)?"\s*/>', sheet(file))
    assert sheet(file).count("<c ") > 1


# --- ZIP ------------------------------------------------------------------------------------------


@check
def zip_data_in_front(file: AwkwardFile) -> None:
    assert not file.data.startswith(b"PK")
    assert entries(file)[0].header_offset > 0


@check
def zip_empty(file: AwkwardFile) -> None:
    assert len(file.data) == 22


@check
def zip_long_comment(file: AwkwardFile) -> None:
    with zipfile.ZipFile(io.BytesIO(file.data)) as archive:
        assert len(archive.comment) == 60_000


@check
def zip_mac_extras(file: AwkwardFile) -> None:
    names = [item.filename for item in entries(file)]
    assert sum(name.startswith("__MACOSX/._") for name in names) == len(names) - 1 >= 1


@check
def zip_names_differ_by_case(file: AwkwardFile) -> None:
    names = [item.filename for item in entries(file)]
    assert len(set(names)) == 2
    assert len({name.lower() for name in names}) == 1


@check
def zip_no_dates(file: AwkwardFile) -> None:
    assert {item.date_time[1:3] for item in entries(file)} == {(0, 0)}


@check
def zip_old_dos_names(file: AwkwardFile) -> None:
    for item in entries(file):
        assert not item.flag_bits & 0x800
        assert item.filename.encode("cp437") in file.data


@check
def zip_repeated_name(file: AwkwardFile) -> None:
    assert len({item.filename for item in entries(file)}) == 1
    assert len(entries(file)) == 2


@check
def zip_sizes_after_data(file: AwkwardFile) -> None:
    for item in entries(file):
        assert item.flag_bits & 0x08
        sizes = struct.unpack_from("<II", file.data, item.header_offset + 18)
        assert sizes == (0, 0)
        assert item.file_size > 0


@check
def zip_small_zip64(file: AwkwardFile) -> None:
    assert b"PK\x06\x06" in file.data
    assert b"PK\x06\x07" in file.data
    assert b"\xff\xff\xff\xff" in file.data


@check
def zip_unmarked_utf_8_names(file: AwkwardFile) -> None:
    assert not any(item.flag_bits & 0x800 for item in entries(file))
    assert "東京.txt".encode() in file.data


@check
def zip_wrong_checksum(file: AwkwardFile) -> None:
    assert file.repair
    repaired = file.repair(file.data)
    assert len(repaired) == len(file.data)
    # The text is there once in the archive, so one letter is one byte.
    assert sum(a != b for a, b in zip(repaired, file.data, strict=True)) == 1


if sys.platform == "linux":

    def test_unzip_finds_both_files_with_the_same_name(tmp_path: Path) -> None:
        """When it isn't extracting them to a folder, where only one can stay."""
        import subprocess

        path = get("zip-repeated-name").save(tmp_path)
        command = ["unzip", "-p", str(path)]
        shown = subprocess.run(command, capture_output=True, check=True).stdout
        assert shown == b"First version.\nSecond version.\n"
