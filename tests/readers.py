"""Independent readers for each format. Each takes the bytes and returns the content."""

import csv
import io
import json
from collections.abc import Callable, Mapping
from typing import Any

import orjson
import pandas as pd

Reader = Callable[[bytes, Mapping[str, str]], Any]


def python_csv(data: bytes, settings: Mapping[str, str]) -> Any:
    text = data.decode(settings.get("encoding", "utf-8"))
    return list(csv.reader(io.StringIO(text, newline=""), strict=True))


def pandas_csv(data: bytes, settings: Mapping[str, str]) -> Any:
    frame = pd.read_csv(
        io.BytesIO(data),
        encoding=settings.get("encoding", "utf-8"),
        header=None,
        dtype=str,
        keep_default_na=False,
    )
    return frame.to_numpy().tolist()


def python_json(data: bytes, settings: Mapping[str, str]) -> Any:
    return json.loads(data)


def orjson_json(data: bytes, settings: Mapping[str, str]) -> Any:
    return orjson.loads(data)


READERS: dict[str, list[Reader]] = {
    "csv": [python_csv, pandas_csv],
    "json": [python_json, orjson_json],
}
