"""Independent readers for each format. Each takes the bytes and returns the content."""

import csv
import io
import json
import os
import subprocess
import sys
import tempfile
import zipfile
from collections.abc import Callable, Iterable, Mapping
from datetime import date, datetime
from pathlib import Path
from typing import Any

import cv2
import numpy as np
import openpyxl
import orjson
import pandas as pd
import polars as pl
import pypdf
import pypdfium2
import python_calamine
from PIL import Image, ImageOps

Reader = Callable[[bytes, Mapping[str, str]], Any]


def python_csv(data: bytes, settings: Mapping[str, str]) -> Any:
    text = data.decode(settings.get("encoding", "utf-8")).removeprefix("\ufeff")
    lines = csv.reader(
        io.StringIO(text, newline=""), delimiter=settings.get("delimiter", ","), strict=True
    )
    rows = [row for row in lines if row]
    if not rows:
        raise ValueError("the file is empty")
    if any(len(row) != len(rows[0]) for row in rows):
        raise ValueError("the rows have different lengths")
    return rows


def pandas_csv(data: bytes, settings: Mapping[str, str]) -> Any:
    frame = pd.read_csv(
        io.BytesIO(data),
        encoding=settings.get("encoding", "utf-8"),
        sep=settings.get("delimiter", ","),
        header=None,
        dtype=str,
        keep_default_na=False,
    )
    return frame.to_numpy().tolist()


def polars_csv(data: bytes, settings: Mapping[str, str]) -> Any:
    frame = pl.read_csv(
        data,
        encoding=settings.get("encoding", "utf8"),
        separator=settings.get("delimiter", ","),
        has_header=False,
        infer_schema=False,
        empty_string_is_null=False,
    )
    return [list(row) for row in frame.rows()]


def python_json(data: bytes, settings: Mapping[str, str]) -> Any:
    def refuse(name: str) -> None:
        raise ValueError(f"{name} isn't allowed in JSON")

    return json.loads(data.decode(), parse_constant=refuse)


def orjson_json(data: bytes, settings: Mapping[str, str]) -> Any:
    return orjson.loads(data)


def _lines(text: str) -> list[str]:
    lines = text.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    return lines if lines[-1] else lines[:-1]


def python_text(data: bytes, settings: Mapping[str, str]) -> Any:
    encoding = settings.get("encoding", "utf-8")
    return [line.removesuffix("\n") for line in io.TextIOWrapper(io.BytesIO(data), encoding)]


def iconv_text(data: bytes, settings: Mapping[str, str]) -> Any:
    command = ["iconv", "-f", settings.get("encoding", "utf-8"), "-t", "utf-8"]
    result = subprocess.run(command, input=data, capture_output=True, check=True)
    return _lines(result.stdout.decode())


def _tidy(cell: Any) -> Any:
    """Write empty cells and dates as `content` does."""
    if isinstance(cell, date) and not isinstance(cell, datetime):
        cell = datetime(cell.year, cell.month, cell.day)
    if isinstance(cell, datetime):
        return cell.isoformat()
    return None if cell == "" else cell


def _trim(rows: Iterable[Iterable[Any]]) -> list[list[Any]]:
    """Drop empty rows at the end."""
    tidy = [[_tidy(cell) for cell in row] for row in rows]
    while tidy and not any(cell is not None for cell in tidy[-1]):
        tidy.pop()
    return tidy


def openpyxl_xlsx(data: bytes, settings: Mapping[str, str]) -> Any:
    book = openpyxl.load_workbook(io.BytesIO(data), data_only=True)
    return {sheet.title: _trim(sheet.iter_rows(values_only=True)) for sheet in book.worksheets}


def calamine_xlsx(data: bytes, settings: Mapping[str, str]) -> Any:
    book = python_calamine.CalamineWorkbook.from_filelike(io.BytesIO(data))
    return {
        name: _trim(book.get_sheet_by_name(name).to_python(skip_empty_area=False))
        for name in book.sheet_names
    }


def python_zip(data: bytes, settings: Mapping[str, str]) -> Any:
    with zipfile.ZipFile(io.BytesIO(data), metadata_encoding=settings.get("encoding")) as archive:
        return [[item.filename, archive.read(item).decode()] for item in archive.infolist()]


def unzip_zip(data: bytes, settings: Mapping[str, str]) -> Any:
    """Info-ZIP's unzip, which can only extract to a folder."""
    with tempfile.TemporaryDirectory() as name:
        archive, folder = Path(name, "archive.zip"), Path(name, "out")
        archive.write_bytes(data)
        folder.mkdir()
        names = settings.get("encoding", "cp437")
        command = ["unzip", "-qq", "-o", "-O", names, str(archive), "-d", str(folder)]
        environment = {**os.environ, "LC_ALL": "C.UTF-8"}
        result = subprocess.run(command, capture_output=True, env=environment)
        # 1 means that it worked, with a warning.
        if result.returncode > 1:
            raise ValueError(result.stderr.decode())
        files = [
            [path.relative_to(folder).as_posix(), path.read_bytes().decode()]
            for path in folder.rglob("*")
            if path.is_file()
        ]
        # A folder has no order of its own, so put the files back in the order of the archive.
        return sorted(files, key=lambda file: data.find(file[0].encode(names)))


def pypdf_pdf(data: bytes, settings: Mapping[str, str]) -> Any:
    pages = []
    for page in pypdf.PdfReader(io.BytesIO(data)).pages:
        size = [round(page.cropbox.width), round(page.cropbox.height)]
        if page.rotation % 180:
            size.reverse()
        pages.append({"text": page.extract_text().strip(), "width": size[0], "height": size[1]})
    return pages


def pdfium_pdf(data: bytes, settings: Mapping[str, str]) -> Any:
    pages = []
    with pypdfium2.PdfDocument(data) as document:
        for page in document:
            width, height = page.get_size()
            text = page.get_textpage().get_text_range().strip()
            pages.append({"text": text, "width": round(width), "height": round(height)})
    return pages


def _corners(pixels: Any) -> dict[str, Any]:
    """Describe an array of rows of red, green, blue and opacity."""
    height, width = pixels.shape[:2]
    places = {
        "top left": (0, 0),
        "top right": (0, -1),
        "bottom right": (-1, -1),
        "bottom left": (-1, 0),
    }
    corners = {name: pixels[place].tolist() for name, place in places.items()}
    return {"width": width, "height": height, "corners": corners}


def pillow_image(data: bytes, settings: Mapping[str, str]) -> Any:
    with Image.open(io.BytesIO(data)) as image:
        upright = ImageOps.exif_transpose(image)
        # Pillow only goes from CMYK to RGBA by way of RGB.
        rgb = upright.convert("RGB") if upright.mode == "CMYK" else upright
        return _corners(np.asarray(rgb.convert("RGBA")))


def opencv_image(data: bytes, settings: Mapping[str, str]) -> Any:
    # OpenCV either turns photos the right way up or keeps what is see-through, but not both.
    jpeg = data.startswith(b"\xff\xd8")
    flag = cv2.IMREAD_COLOR if jpeg else cv2.IMREAD_UNCHANGED
    pixels = cv2.imdecode(np.frombuffer(data, np.uint8), flag)
    if pixels is None:
        raise ValueError("OpenCV can't read it")
    if pixels.dtype == np.uint16:
        pixels = (pixels // 257).astype(np.uint8)
    order = cv2.COLOR_BGR2RGBA if pixels.shape[2] == 3 else cv2.COLOR_BGRA2RGBA
    return _corners(cv2.cvtColor(pixels, order))


READERS: dict[str, list[Reader]] = {
    "csv": [python_csv, pandas_csv, polars_csv],
    "image": [pillow_image, opencv_image],
    "json": [python_json, orjson_json],
    "pdf": [pypdf_pdf, pdfium_pdf],
    "text": [python_text],
    "xlsx": [openpyxl_xlsx, calamine_xlsx],
    "zip": [python_zip],
}
if sys.platform == "linux":
    # These two are ordinary commands there, and share no code with Python.
    READERS["text"].append(iconv_text)
    READERS["zip"].append(unzip_zip)
