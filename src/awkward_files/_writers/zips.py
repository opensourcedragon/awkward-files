"""A small ZIP writer. It stores everything uncompressed and can write unusual headers."""

import struct
import zlib
from collections.abc import Sequence
from dataclasses import dataclass

SIZES_AFTER_DATA = 0x8
MIDDAY_2_JANUARY_2024 = (44 << 9 | 1 << 5 | 2) << 16 | 12 << 11


@dataclass(frozen=True)
class Entry:
    """One file inside a ZIP. The checksum is worked out unless one is given."""

    name: bytes
    data: bytes = b""
    flags: int = 0
    date: int = MIDDAY_2_JANUARY_2024
    checksum: int | None = None


def zip_file(
    entries: Sequence[Entry], *, before: bytes = b"", comment: bytes = b"", zip64: bool = False
) -> bytes:
    """`before` goes in front of the archive. `zip64` uses the format for archives over 4 GB."""
    out = bytearray(before)
    directory = bytearray()
    for entry in entries:
        start, size = len(out), len(entry.data)
        checksum = zlib.crc32(entry.data) if entry.checksum is None else entry.checksum
        version = 45 if zip64 else 20
        time, date = entry.date & 0xFFFF, entry.date >> 16
        after = bool(entry.flags & SIZES_AFTER_DATA)
        extra = struct.pack("<HHQQ", 1, 16, size, size) if zip64 else b""
        shown = 0xFFFFFFFF if zip64 else size
        out += struct.pack(
            "<4sHHHHHIIIHH",
            b"PK\3\4",
            version,
            entry.flags,
            0,
            time,
            date,
            0 if after else checksum,
            0 if after else shown,
            0 if after else shown,
            len(entry.name),
            len(extra),
        )
        out += entry.name + extra + entry.data
        if after:
            out += struct.pack("<4sIII", b"PK\7\x08", checksum, size, size)
        if zip64:
            extra = struct.pack("<HHQQQ", 1, 24, size, size, start)
        directory += struct.pack(
            "<4sHHHHHHIIIHHHHHII",
            b"PK\1\2",
            version,
            version,
            entry.flags,
            0,
            time,
            date,
            checksum,
            shown,
            shown,
            len(entry.name),
            len(extra),
            0,
            0,
            0,
            0x10 if entry.name.endswith(b"/") else 0,
            0xFFFFFFFF if zip64 else start,
        )
        directory += entry.name + extra
    start, size, count = len(out), len(directory), len(entries)
    out += directory
    if zip64:
        end = len(out)
        out += struct.pack("<4sQHHIIQQQQ", b"PK\6\6", 44, 45, 45, 0, 0, count, count, size, start)
        out += struct.pack("<4sIQI", b"PK\6\7", 0, end, 1)
        start = size = 0xFFFFFFFF
        count = 0xFFFF
    out += struct.pack("<4sHHHHIIH", b"PK\5\6", 0, 0, count, count, size, start, len(comment))
    return bytes(out + comment)
