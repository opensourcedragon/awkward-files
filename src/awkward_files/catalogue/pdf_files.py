from awkward_files._core import awkward
from awkward_files._writers import ERROR_PAGE
from awkward_files._writers.pdfs import (
    locked_pdf,
    object_stream_pdf,
    pdf,
    show,
    simple_objects,
    simple_pdf,
    stream,
)

A5 = b"/MediaBox [0 0 420 595]"


@awkward(
    "pdf",
    "metadata",
    what="The page is stored upright, with a setting that says to turn it by 90 degrees.",
    seen="Scanned documents, and wide tables in reports.",
    reader="Apply the setting, so that the page is wider than it is tall.",
    content=[{"text": "Turned page", "width": 595, "height": 420}],
)
def pdf_sideways_page() -> bytes:
    return simple_pdf([(A5 + b" /Rotate 90", b"Turned page")])


@awkward(
    "pdf",
    "structure",
    what="Every page has a different size: one tall, one wide and one like a till receipt.",
    seen="Expense claims and other bundles made by joining PDFs together.",
    reader="Look up the size of each page. Don't use the first page's size for all of them.",
    content=[
        {"text": "Tall page", "width": 420, "height": 595},
        {"text": "Wide page", "width": 842, "height": 595},
        {"text": "Receipt", "width": 160, "height": 500},
    ],
)
def pdf_mixed_page_sizes() -> bytes:
    return simple_pdf(
        [
            (A5, b"Tall page"),
            (b"/MediaBox [0 0 842 595]", b"Wide page"),
            (b"/MediaBox [0 0 160 500]", b"Receipt"),
        ]
    )


@awkward(
    "pdf",
    "empty",
    what="The page is a picture, so there is no text in the file at all.",
    seen="Scanned letters and receipts, and photos saved as PDF.",
    reader="Return no text without failing, and say that the page may need text recognition.",
    content=[{"text": "", "width": 420, "height": 595}],
)
def pdf_picture_only() -> bytes:
    pixels = bytes(255 if (x + y) % 2 else 180 for y in range(8) for x in range(8))
    picture = b"/Type /XObject /Subtype /Image /Width 8 /Height 8 "
    picture += b"/ColorSpace /DeviceGray /BitsPerComponent 8 "
    return pdf(
        [
            b"<< /Type /Catalog /Pages 2 0 R >>",
            b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
            b"<< /Type /Page /Parent 2 0 R /Resources << /XObject << /Im1 5 0 R >> >>"
            b" /Contents 4 0 R " + A5 + b" >>",
            stream(b"q 420 0 0 595 0 0 cm /Im1 Do Q"),
            stream(pixels, picture),
        ]
    )


@awkward(
    "pdf",
    "metadata",
    what="The page is cropped, and its bottom left corner isn't at 0, 0.",
    seen="Pages cut out of a larger sheet, and PDFs prepared for printing.",
    reader="Use the cropped area as the page, and measure positions from its corner.",
    content=[{"text": "Cropped page", "width": 300, "height": 400}],
)
def pdf_cropped_page() -> bytes:
    boxes = b"/MediaBox [-100 -100 500 700] /CropBox [10 20 310 420]"
    return simple_pdf([(boxes, b"Cropped page")])


@awkward(
    "pdf",
    "structure",
    what="The pages don't state their own size. It's set once, in the list of pages.",
    seen="PDFs from programs that keep files small by not repeating themselves.",
    reader="Look in the list of pages for settings that a page doesn't have.",
    content=[
        {"text": "First page", "width": 420, "height": 595},
        {"text": "Second page", "width": 420, "height": 595},
    ],
)
def pdf_inherited_page_size() -> bytes:
    return simple_pdf([(b"", b"First page"), (b"", b"Second page")], shared=A5 + b" ")


@awkward(
    "pdf",
    "structure",
    what="The page and the index are packed inside streams, so searching the file misses them.",
    seen="Many PDFs made since 2003, when this way of saving space came in.",
    reader="Read them with a real PDF library. Don't search the bytes for page markers.",
    content=[{"text": "Packed page", "width": 420, "height": 595}],
)
def pdf_packed_objects() -> bytes:
    return object_stream_pdf(simple_objects([(A5, b"Packed page")]))


@awkward(
    "pdf",
    "structure",
    what="It was edited by adding to the end, so the old text is still inside the file.",
    seen="PDFs that were signed, filled in or commented on.",
    reader="Return only the newest version. Know that the old text can still be found.",
    content=[{"text": "Final price 20", "width": 420, "height": 595}],
)
def pdf_edited_at_the_end() -> bytes:
    first = simple_pdf([(A5, b"Draft price 10")])
    old_index = first.rindex(b"xref\n0 ")
    change = b"5 0 obj\n%b\nendobj\n" % stream(show(b"Final price 20"))
    return first + (
        b"%bxref\n5 1\n%010d 00000 n \ntrailer\n<< /Size 6 /Root 1 0 R /Prev %d >>\n"
        b"startxref\n%d\n%%%%EOF\n" % (change, len(first), old_index, len(first) + len(change))
    )


@awkward(
    "pdf",
    "metadata",
    what="It's encrypted, but with an empty password, so anyone can open it.",
    seen="Bank statements and forms that are locked against printing or copying.",
    reader="Try an empty password before asking for one.",
    content=[{"text": "Locked page", "width": 420, "height": 595}],
)
def pdf_empty_password() -> bytes:
    return locked_pdf([(A5, b"Locked page")], owner_password=b"owner")


@awkward(
    "pdf",
    "encoding",
    what="The letters are numbered 1, 2, 3 and so on, and a table says which letter each one is.",
    seen="PDFs with their fonts included, which often hold only the letters that they use.",
    reader="Use the table. The bytes on the page aren't text in any normal encoding.",
    content=[{"text": "Zoë paid 5 €", "width": 420, "height": 595}],
)
def pdf_own_letter_numbers() -> bytes:
    text = "Zoë paid 5 €"
    letters = {letter: n for n, letter in enumerate(dict.fromkeys(text), 1)}
    objects = simple_objects([(A5, bytes(letters[letter] for letter in text))])
    table = b"".join(b"<%02x> <%04x>\n" % (n, ord(letter)) for letter, n in letters.items())
    drawn = b" ".join(b"/g%d" % n for n in letters.values())
    boxes = b" ".join(b"/g%d 7 0 R" % n for n in letters.values())
    # Every letter is drawn as the same box, as the point is how the text is stored.
    objects[2] = (
        b"<< /Type /Font /Subtype /Type3 /FontBBox [0 0 600 700] /FontMatrix [.001 0 0 .001 0 0]"
        b" /FirstChar 1 /LastChar %d /Widths [%b] /Encoding << /Type /Encoding /Differences"
        b" [1 %b] >> /CharProcs << %b >> /Resources << >> /ToUnicode 6 0 R >>"
        % (len(letters), b" ".join([b"600"] * len(letters)), drawn, boxes)
    )
    objects.append(
        stream(
            b"/CIDInit /ProcSet findresource begin\n12 dict begin\nbegincmap\n"
            b"/CIDSystemInfo << /Registry (Adobe) /Ordering (UCS) /Supplement 0 >> def\n"
            b"/CMapName /Adobe-Identity-UCS def\n/CMapType 2 def\n"
            b"1 begincodespacerange\n<00> <ff>\nendcodespacerange\n"
            b"%d beginbfchar\n%bendbfchar\nendcmap\n"
            b"CMapName currentdict /CMap defineresource pop\nend\nend" % (len(letters), table)
        )
    )
    objects.append(stream(b"600 0 d0 50 0 500 700 re f"))
    return pdf(objects)


@awkward(
    "pdf",
    "damage",
    what="Most of the file is missing, including the page itself and the index.",
    seen="Interrupted downloads and uploads.",
    reader="Refuse it and say that the file is incomplete. Don't call it a PDF with no pages.",
    repair=lambda data: data + _whole()[len(data) :],
)
def pdf_cut_off() -> bytes:
    return _whole()[:180]


@awkward(
    "pdf",
    "mislabelled",
    what="It's a web page with an error message, saved under a .pdf name.",
    seen="Scripts that save a download without checking whether it worked.",
    reader="Refuse it and say that it isn't a PDF.",
    repair=lambda data: simple_pdf([(A5, b"502 Bad Gateway")]),
)
def pdf_really_html() -> bytes:
    return ERROR_PAGE


def _whole() -> bytes:
    return simple_pdf([(A5, b"Whole page")])
