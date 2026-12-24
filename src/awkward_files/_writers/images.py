"""Small image writers. Every picture has a different colour in each corner."""

import struct
import zlib
from collections.abc import Callable, Sequence

Colour = tuple[int, ...]
Picture = Callable[[int, int], Colour]

RED, GREEN, BLUE, YELLOW = (200, 40, 40), (40, 160, 60), (40, 70, 200), (240, 200, 40)
JPEG_BLOCK = 8


def four_colours(width: int, height: int) -> Picture:
    """Red, green, blue and yellow quarters, clockwise from the top left."""

    def colour(x: int, y: int) -> Colour:
        left = x < width // 2
        if y < height // 2:
            return RED if left else GREEN
        return YELLOW if left else BLUE

    return colour


def shown(
    width: int, height: int, corners: Sequence[Colour] = (RED, GREEN, BLUE, YELLOW)
) -> dict[str, object]:
    """The content of a picture, from its corners as shown, clockwise from the top left."""
    names = ("top left", "top right", "bottom right", "bottom left")
    solid = [[*corner, 255][:4] for corner in corners]
    return {"width": width, "height": height, "corners": dict(zip(names, solid, strict=True))}


def png_chunk(name: bytes, data: bytes) -> bytes:
    return struct.pack(">I", len(data)) + name + data + struct.pack(">I", zlib.crc32(name + data))


def png(
    width: int,
    height: int,
    rows: Sequence[bytes],
    *,
    bits: int = 8,
    colour_type: int = 2,
    interlaced: bool = False,
    chunks: bytes = b"",
) -> bytes:
    """Build a PNG from rows of packed pixels. `chunks` goes in front of the pixels."""
    pixels = b"".join(b"\0" + row for row in rows)
    header = struct.pack(">IIBBBBB", width, height, bits, colour_type, 0, 0, interlaced)
    return (
        b"\x89PNG\r\n\x1a\n"
        + png_chunk(b"IHDR", header)
        + chunks
        + png_chunk(b"IDAT", _stored(pixels))
        + png_chunk(b"IEND", b"")
    )


def _stored(data: bytes) -> bytes:
    """Wrap data in the zlib format without compressing it. It must be under 64 KB."""
    return (
        b"\x78\x01\x01"
        + struct.pack("<HH", len(data), len(data) ^ 0xFFFF)
        + data
        + struct.pack(">I", zlib.adler32(data))
    )


def jpeg(
    width: int,
    height: int,
    picture: Picture,
    *,
    parts: bytes = b"",
    progressive: bool = False,
    raw_colours: bool = False,
) -> bytes:
    """Build a JPEG where each block of 8 by 8 pixels has one colour, taken from its corner.

    That needs only the first of the 64 numbers in a block, which keeps this short. `parts` goes
    at the start. `raw_colours` stores the picture's own values instead of converting from RGB.
    """
    blocks = []
    for y in range(0, height, JPEG_BLOCK):
        for x in range(0, width, JPEG_BLOCK):
            colour = picture(x, y)
            blocks.append(colour if raw_colours else _ycbcr(*colour))
    count = len(blocks[0])
    ids = range(1, count + 1)
    frame = struct.pack(">BHHB", 8, height, width, count) + b"".join(
        bytes([n, 0x11, 0]) for n in ids
    )
    # Differences of up to 11 bits, each with its standard code, then a table with one entry.
    first_table = bytes([0x00, 0, 1, 5, 1, 1, 1, 1, 1, 1, 0, 0, 0, 0, 0, 0, 0, *range(12)])
    rest_table = bytes([0x10, 1, *[0] * 15, 0])
    out = b"\xff\xd8" + parts
    out += _jpeg_part(0xDB, b"\0" + bytes([8] * 64))
    out += _jpeg_part(0xC2 if progressive else 0xC0, frame)
    out += _jpeg_part(0xC4, first_table) + _jpeg_part(0xC4, rest_table)

    # "0" is the only code in the second table, and means that the rest of the block is zero.
    end_of_block = "" if progressive else "0"
    bits, before = "", [0] * count
    for block in blocks:
        for n, value in enumerate(block):
            bits += _difference(value - 128 - before[n]) + end_of_block
            before[n] = value - 128
    scan = bytes([count]) + b"".join(bytes([n, 0]) for n in ids)
    out += _jpeg_part(0xDA, scan + bytes([0, 0 if progressive else 63, 0])) + _pack(bits)
    if progressive:
        for n in ids:
            out += _jpeg_part(0xDA, bytes([1, n, 0, 1, 63, 0])) + _pack("0" * len(blocks))
    return out + b"\xff\xd9"


def _jpeg_part(marker: int, data: bytes) -> bytes:
    return bytes([0xFF, marker]) + struct.pack(">H", len(data) + 2) + data


def exif_orientation(value: int) -> bytes:
    """The part of a JPEG that says how to turn the picture before showing it."""
    entry = struct.pack(">HHIHH", 0x0112, 3, 1, value, 0)
    tiff = b"MM\0*" + struct.pack(">IH", 8, 1) + entry + bytes(4)
    return _jpeg_part(0xE1, b"Exif\0\0" + tiff)


def adobe_part() -> bytes:
    """The part of a JPEG that says that its colours haven't been converted."""
    return _jpeg_part(0xEE, b"Adobe\0\x64\0\0\0\0\0")


def _ycbcr(red: int, green: int, blue: int) -> Colour:
    return (
        (299 * red + 587 * green + 114 * blue + 500) // 1000,
        (-168736 * red - 331264 * green + 500000 * blue + 128_500_000) // 1_000_000,
        (500000 * red - 418688 * green - 81312 * blue + 128_500_000) // 1_000_000,
    )


def _difference(value: int) -> str:
    """The code for the size of a number, then the number itself."""
    size = abs(value).bit_length()
    codes = ("00", "010", "011", "100", "101", "110", "1110", "11110", "111110", "1111110")
    if not size:
        return codes[0]
    return codes[size] + format(value if value > 0 else value + (1 << size) - 1, f"0{size}b")


def _pack(bits: str) -> bytes:
    bits += "1" * (-len(bits) % 8)
    data = bytes(int(bits[i : i + 8], 2) for i in range(0, len(bits), 8))
    return data.replace(b"\xff", b"\xff\0")


def gif(width: int, height: int, frames: Sequence[bytes], palette: Sequence[Colour]) -> bytes:
    """Build a GIF from frames of one byte per pixel. The palette must have 4 colours."""
    out = b"GIF89a" + struct.pack("<HHBBB", width, height, 0x91, 0, 0)
    out += b"".join(bytes(colour) for colour in palette)
    out += b"!\xff\x0bNETSCAPE2.0\3\1\0\0\0"
    for frame in frames:
        # With 7-bit pixels every code is one byte, as long as the table is often cleared (128).
        codes = b"".join(b"\x80" + frame[i : i + 100] for i in range(0, len(frame), 100)) + b"\x81"
        out += b"!\xf9\x04\x04\x32\0\0\0," + struct.pack("<HHHHBB", 0, 0, width, height, 0, 7)
        for i in range(0, len(codes), 255):
            block = codes[i : i + 255]
            out += bytes([len(block)]) + block
        out += b"\0"
    return out + b";"
