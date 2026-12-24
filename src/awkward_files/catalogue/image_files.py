import struct

from awkward_files._core import awkward
from awkward_files._writers.images import (
    BLUE,
    GREEN,
    RED,
    YELLOW,
    adobe_part,
    exif_orientation,
    four_colours,
    gif,
    jpeg,
    png,
    png_chunk,
    shown,
)

WIDE = four_colours(32, 16)
PALETTE = (RED, GREEN, BLUE, YELLOW)


def _rgb_rows(width: int, height: int) -> list[bytes]:
    colour = four_colours(width, height)
    return [b"".join(bytes(colour(x, y)) for x in range(width)) for y in range(height)]


@awkward(
    "image",
    "metadata",
    what="The photo is stored on its side, with a note that says to turn it.",
    seen="Nearly every photo taken with a phone held upright.",
    reader="Turn the picture before showing, resizing or measuring it.",
    extension=".jpg",
    content=shown(16, 32, (YELLOW, RED, GREEN, BLUE)),
)
def jpeg_sideways() -> bytes:
    return jpeg(32, 16, WIDE, parts=exif_orientation(6))


@awkward(
    "image",
    "encoding",
    what="The colours are stored as amounts of ink (CMYK) and not as light, and upside down.",
    seen="Pictures prepared for printing in Photoshop.",
    reader="Convert to RGB before showing it. Many web tools show wrong colours or fail.",
    extension=".jpg",
    content=shown(32, 16),
)
def jpeg_cmyk() -> bytes:
    # Adobe stores 255 for no ink, so the values are the same as those of the light left over.
    return jpeg(32, 16, lambda x, y: (*WIDE(x, y), 255), parts=adobe_part(), raw_colours=True)


@awkward(
    "image",
    "structure",
    what="It's a progressive JPEG, stored in several passes over the whole picture.",
    seen="Pictures saved for the web, which appear blurred at first and then sharpen.",
    reader="Read every pass. Simple readers on small devices often can't.",
    extension=".jpg",
    content=shown(32, 16),
)
def jpeg_progressive() -> bytes:
    return jpeg(32, 16, WIDE, progressive=True)


@awkward(
    "image",
    "structure",
    what="It's 13 by 11 pixels, but JPEG stores blocks of 8, so there are spare pixels inside.",
    seen="Pictures that were cropped by hand.",
    reader="Cut off the spare pixels, so that the picture isn't 16 by 16.",
    extension=".jpg",
    content=shown(13, 11),
)
def jpeg_odd_size() -> bytes:
    return jpeg(13, 11, four_colours(16, 16))


@awkward(
    "image",
    "damage",
    what="The file ends partway through the picture.",
    seen="Interrupted downloads and uploads, and photos rescued from a memory card.",
    reader="Say that it's incomplete. Some readers fill the rest with grey and say nothing.",
    extension=".jpg",
    repair=lambda data: data + jpeg(32, 16, WIDE)[len(data) :],
)
def jpeg_cut_off() -> bytes:
    return jpeg(32, 16, WIDE)[:-12]


@awkward(
    "image",
    "encoding",
    what="Pixels are numbers in a list of 4 colours, and one of the colours is see-through.",
    seen="Logos and icons that were made smaller by an image optimiser.",
    reader="Look up the colours, and keep the see-through part. Don't turn it black.",
    content=shown(16, 16, (RED, GREEN, BLUE, (*YELLOW, 0))),
)
def png_see_through_palette() -> bytes:
    # Two bits for each pixel: 4 pixels in a byte.
    top, bottom = b"\x00\x00\x55\x55", b"\xff\xff\xaa\xaa"
    chunks = png_chunk(b"PLTE", b"".join(bytes(colour) for colour in PALETTE))
    chunks += png_chunk(b"tRNS", b"\xff\xff\xff\x00")
    return png(16, 16, [top] * 8 + [bottom] * 8, bits=2, colour_type=3, chunks=chunks)


@awkward(
    "image",
    "encoding",
    what="Each colour takes 16 bits instead of the usual 8.",
    seen="Scanners, microscopes, medical pictures and photo editors.",
    reader="Scale the values down to 8 bits, or keep all 16. Don't cut them off at 255.",
    content=shown(16, 16),
)
def png_16_bit() -> bytes:
    # A value written twice, such as 0x2828, is exactly the same shade as 0x28.
    rows = [bytes(byte for byte in row for _ in range(2)) for row in _rgb_rows(16, 16)]
    return png(16, 16, rows, bits=16)


@awkward(
    "image",
    "structure",
    what="The pixels are interlaced: stored in 7 passes, each filling in more of the picture.",
    seen="Older web pictures, made to appear gradually on a slow connection.",
    reader="Put every pixel back in its place.",
    content=shown(16, 16),
)
def png_interlaced() -> bytes:
    colour = four_colours(16, 16)
    # Where each pass starts (across, down), and the size of its steps.
    passes = [(0, 0, 8, 8), (4, 0, 8, 8), (0, 4, 4, 8), (2, 0, 4, 4)]
    passes += [(0, 2, 2, 4), (1, 0, 2, 2), (0, 1, 1, 2)]
    rows = [
        b"".join(bytes(colour(x, y)) for x in range(left, 16, across))
        for left, top, across, down in passes
        for y in range(top, 16, down)
    ]
    return png(16, 16, rows, interlaced=True)


@awkward(
    "image",
    "structure",
    what="The whole picture is one pixel.",
    seen="Invisible spacers and trackers in web pages and emails.",
    reader="Open it as usual. Resizing by a percentage must not give a size of 0.",
    content=shown(1, 1, (BLUE, BLUE, BLUE, BLUE)),
)
def png_one_pixel() -> bytes:
    return png(1, 1, [bytes(BLUE)])


@awkward(
    "image",
    "mislabelled",
    what="It's a PNG that was given a .jpg name.",
    seen="People who rename a picture to convert it, and downloads named by a website.",
    reader="Go by the first bytes of the file, not by its name.",
    extension=".jpg",
    content=shown(16, 16),
)
def png_called_jpg() -> bytes:
    return png(16, 16, _rgb_rows(16, 16))


@awkward(
    "image",
    "damage",
    what="The pixels don't match their checksum, because one byte has changed.",
    seen="Failing disks and faulty transfers.",
    reader="Refuse it or warn. Don't show the changed picture as if it were fine.",
    repair=lambda data: png(16, 16, _rgb_rows(16, 16)),
)
def png_wrong_checksum() -> bytes:
    good = png(16, 16, _rgb_rows(16, 16))
    middle = good.index(b"IDAT") + 300
    return good[:middle] + bytes([good[middle] ^ 1]) + good[middle + 1 :]


@awkward(
    "image",
    "structure",
    what="It's animated: there are two frames, and the second has other colours.",
    seen="Reactions and short clips uploaded where a still picture was expected.",
    reader="Use the first frame if you need a still picture, or keep every frame.",
    extension=".gif",
    content=shown(16, 16),
)
def gif_animated() -> bytes:
    first = (b"\0" * 8 + b"\1" * 8) * 8 + (b"\3" * 8 + b"\2" * 8) * 8
    return gif(16, 16, [first, first[::-1]], PALETTE)


@awkward(
    "image",
    "structure",
    what="The height is negative, which means that the rows go from top to bottom.",
    seen="Screenshots and pictures made directly by Windows programs.",
    reader="Return a height of 16, with the picture the right way up.",
    extension=".bmp",
    content=shown(16, 16),
)
def bmp_top_down() -> bytes:
    # 16 pixels of 3 bytes come to 48, so the rows need no filling up to a multiple of 4.
    colour = four_colours(16, 16)
    pixels = b"".join(bytes(colour(x, y)[::-1]) for y in range(16) for x in range(16))
    header = struct.pack("<IiiHHIIiiII", 40, 16, -16, 1, 24, 0, len(pixels), 2835, 2835, 0, 0)
    return b"BM" + struct.pack("<IHHI", 54 + len(pixels), 0, 0, 54) + header + pixels
