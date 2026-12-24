"""A small PDF writer. Objects are written by hand, and nothing is compressed."""

import hashlib
import zlib
from collections.abc import Sequence

HELVETICA = b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>"
# The bytes after the first line tell other programs that this isn't a text file.
_HEADER = b"%PDF-1.7\n%\xe2\xe3\xcf\xd3\n"


def stream(data: bytes, entries: bytes = b"") -> bytes:
    return b"<< %b/Length %d >>\nstream\n%b\nendstream" % (entries, len(data), data)


def show(text: bytes, x: int = 40, y: int = 60) -> bytes:
    """The commands that write one line of text on a page, with the font called F1."""
    return b"BT /F1 18 Tf %d %d Td <%b> Tj ET" % (x, y, text.hex().encode())


def write_objects(objects: Sequence[bytes], start: int = 0) -> tuple[bytes, list[int]]:
    """Write objects numbered from 1, and return them with the position of each."""
    out, positions = b"", []
    for number, body in enumerate(objects, 1):
        positions.append(start + len(out))
        out += b"%d 0 obj\n%b\nendobj\n" % (number, body)
    return out, positions


def pdf(objects: Sequence[bytes], trailer: bytes = b"") -> bytes:
    """Build a PDF from the bodies of its objects. The first one must be the catalogue."""
    body, positions = write_objects(objects, len(_HEADER))
    out = _HEADER + body
    table = b"0000000000 65535 f \n" + b"".join(b"%010d 00000 n \n" % p for p in positions)
    size = len(objects) + 1
    return out + (
        b"xref\n0 %d\n%btrailer\n<< /Size %d /Root 1 0 R %b>>\nstartxref\n%d\n%%%%EOF\n"
        % (size, table, size, trailer, len(out))
    )


def simple_pdf(pages: Sequence[tuple[bytes, bytes]], shared: bytes = b"", **kwargs: bytes) -> bytes:
    """Build a PDF from the settings and the text of each page.

    `shared` holds settings that every page inherits. `font` replaces Helvetica.
    """
    return pdf(simple_objects(pages, shared, **kwargs))


def simple_objects(
    pages: Sequence[tuple[bytes, bytes]], shared: bytes = b"", font: bytes = HELVETICA
) -> list[bytes]:
    """The objects are: catalogue, page list, font, then each page followed by its text."""
    kids = b" ".join(b"%d 0 R" % (4 + 2 * n) for n in range(len(pages)))
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [%b] /Count %d %b>>" % (kids, len(pages), shared),
        font,
    ]
    for n, (settings, text) in enumerate(pages):
        objects.append(
            b"<< /Type /Page /Parent 2 0 R /Resources << /Font << /F1 3 0 R >> >>"
            b" /Contents %d 0 R %b >>" % (5 + 2 * n, settings)
        )
        objects.append(stream(show(text)))
    return objects


def object_stream_pdf(objects: Sequence[bytes]) -> bytes:
    """Like `pdf`, but the way PDF 1.5 allows: most objects and the index sit inside streams."""
    # A stream can't be stored inside another one, so those stay outside.
    packed = [n for n, body in enumerate(objects, 1) if not body.endswith(b"endstream")]
    places, inside = b"", b""
    for n in packed:
        places += b"%d %d " % (n, len(inside))
        inside += objects[n - 1] + b"\n"
    holder, index = len(objects) + 1, len(objects) + 2
    settings = b"/Type /ObjStm /Filter /FlateDecode /N %d /First %d " % (len(packed), len(places))
    out, rows = bytearray(_HEADER), {0: (0, 0, 255)}
    rows |= {n: (2, holder, i) for i, n in enumerate(packed)}
    loose = {n: body for n, body in enumerate(objects, 1) if n not in packed}
    for n, body in {**loose, holder: stream(_deflated(places + inside), settings)}.items():
        rows[n] = (1, len(out), 0)
        out += b"%d 0 obj\n%b\nendobj\n" % (n, body)
    start = len(out)
    rows[index] = (1, start, 0)
    table = b"".join(
        bytes([kind]) + place.to_bytes(2, "big") + bytes([extra])
        for _, (kind, place, extra) in sorted(rows.items())
    )
    settings = b"/Type /XRef /Size %d /W [1 2 1] /Root 1 0 R " % (index + 1)
    out += b"%d 0 obj\n%b\nendobj\nstartxref\n%d\n%%%%EOF\n" % (
        index,
        stream(table, settings),
        start,
    )
    return bytes(out)


def _deflated(data: bytes) -> bytes:
    """Wrap data in the zlib format, with every byte as a code from the format's fixed table.

    It isn't smaller, but the text no longer shows, and the result is the same with any zlib.
    """
    bits = "110"  # The last block, using the fixed table.
    for byte in data:
        bits += f"{byte + 0x30:08b}" if byte < 144 else f"{byte - 144 + 0x190:09b}"
    bits += "0" * 7  # The end of the block.
    bits += "0" * (-len(bits) % 8)
    # Each byte is filled from its lowest bit up.
    packed = bytes(int(bits[i : i + 8][::-1], 2) for i in range(0, len(bits), 8))
    return b"\x78\x01" + packed + zlib.adler32(data).to_bytes(4, "big")


_PADDING = bytes.fromhex("28BF4E5E4E758A4164004E56FFFA01082E2E00B6D0683E802F0CA9FE6453697A")


def locked_pdf(pages: Sequence[tuple[bytes, bytes]], owner_password: bytes) -> bytes:
    """Encrypt a simple PDF so that it opens without a password (128-bit RC4, revision 3).

    RC4 is long broken. It's used here because old files use it, and it protects nothing.
    """
    file_id = bytes(range(16))
    permissions = -3904  # Only viewing is allowed.
    digest = (owner_password + _PADDING)[:32]
    for _ in range(51):
        digest = _md5(digest)
    owner = _rc4_20_times(digest, _PADDING)
    key = _md5(_PADDING + owner + permissions.to_bytes(4, "little", signed=True) + file_id)
    for _ in range(50):
        key = _md5(key)
    user = _rc4_20_times(key, _md5(_PADDING + file_id)) + bytes(16)

    objects = simple_objects(pages)
    for n, (_, text) in enumerate(pages):
        number = 5 + 2 * n
        page_key = _md5(key + number.to_bytes(3, "little") + bytes(2))
        objects[number - 1] = stream(_rc4(page_key, show(text)))
    objects.append(
        b"<< /Filter /Standard /V 2 /R 3 /Length 128 /P %d /O <%b> /U <%b> >>"
        % (permissions, owner.hex().encode(), user.hex().encode())
    )
    name = file_id.hex().encode()
    return pdf(objects, b"/Encrypt %d 0 R /ID [<%b> <%b>] " % (len(objects), name, name))


def _md5(data: bytes) -> bytes:
    return hashlib.md5(data, usedforsecurity=False).digest()


def _rc4_20_times(key: bytes, data: bytes) -> bytes:
    for turn in range(20):
        data = _rc4(bytes(byte ^ turn for byte in key), data)
    return data


def _rc4(key: bytes, data: bytes) -> bytes:
    box = list(range(256))
    j = 0
    for i in range(256):
        j = (j + box[i] + key[i % len(key)]) % 256
        box[i], box[j] = box[j], box[i]
    i = j = 0
    out = bytearray()
    for byte in data:
        i = (i + 1) % 256
        j = (j + box[i]) % 256
        box[i], box[j] = box[j], box[i]
        out.append(byte ^ box[(box[i] + box[j]) % 256])
    return bytes(out)
