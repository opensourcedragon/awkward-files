from awkward_files._core import awkward


@awkward(
    "text",
    "empty",
    what="The file is zero bytes long, which is a perfectly good text file.",
    seen="New files, and logs on a quiet day.",
    reader="Return no lines. Don't fail.",
    content=[],
)
def text_empty() -> bytes:
    return b""


@awkward(
    "text",
    "encoding",
    what="The text is UTF-16 with no byte order mark to say so.",
    seen="Text copied out of Windows programs and databases.",
    reader="Let the caller choose the encoding. Guesses based on the bytes are often wrong.",
    read_with={"encoding": "utf-16le"},
    content=["Zoë", "Kraków"],
)
def text_utf_16_without_mark() -> bytes:
    return "Zoë\r\nKraków\r\n".encode("utf-16-le")


@awkward(
    "text",
    "encoding",
    what="The text is Shift JIS, where the second byte of a character can be a backslash.",
    seen="Japanese text files and exports from older Windows programs.",
    reader="Decode the text before looking for backslashes, quotes or commas in it.",
    read_with={"encoding": "shift_jis"},
    content=["ソフト", "表示"],
)
def text_shift_jis() -> bytes:
    return "ソフト\r\n表示\r\n".encode("shift_jis")


@awkward(
    "text",
    "structure",
    what="The lines end in three different ways: Windows, Unix and old Mac.",
    seen="Files edited on several systems, or joined together from several sources.",
    reader="Treat all three as line endings, and leave no stray \\r on any line.",
    content=["windows", "unix", "old mac", "last"],
)
def text_mixed_line_endings() -> bytes:
    return b"windows\r\nunix\nold mac\rlast\n"


@awkward(
    "text",
    "structure",
    what="The last line has no line ending after it.",
    seen="Files saved by editors that don't add one, and output captured from programs.",
    reader="Return the last line too. A shell's 'while read' loop skips it.",
    content=["first", "last"],
)
def text_no_final_newline() -> bytes:
    return b"first\nlast"


@awkward(
    "text",
    "structure",
    what="Two lines contain rarer characters that some tools take for line breaks.",
    seen="Text pasted from web pages, chat programs and word processors.",
    reader="Return 3 lines. Python's str.splitlines() makes 7.",
    content=["web\u2028page", "form\x0cfeed\x0btab\x85next", "end"],
)
def text_false_line_breaks() -> bytes:
    return "web\u2028page\nform\x0cfeed\x0btab\x85next\nend\n".encode()


@awkward(
    "text",
    "structure",
    what="It's one line of 150,000 letters, with no line ending at all.",
    seen="Squashed web code, and data written without line breaks.",
    reader="Return the whole line, without cutting it at the size of a buffer.",
    content=["word " * 30_000],
)
def text_long_line() -> bytes:
    return b"word " * 30_000


@awkward(
    "text",
    "values",
    what="A run of zero bytes sits in the middle of ordinary text.",
    seen="Logs from a computer that lost power, where space was reserved but never filled.",
    reader="Read past them. In C, a zero byte ends the text, so the rest gets lost.",
    content=["10:00 started", "\0" * 16 + "10:05 started again"],
)
def text_zero_bytes() -> bytes:
    return b"10:00 started\n" + b"\0" * 16 + b"10:05 started again\n"


@awkward(
    "text",
    "values",
    what="Both lines look the same, but one has é as a letter and the other as e plus an accent.",
    seen="Names typed on different systems, and file names copied from a Mac.",
    reader="Return each as it was stored. Normalise both before comparing or searching.",
    content=["caf\u00e9", "cafe\u0301"],
)
def text_two_kinds_of_accent() -> bytes:
    return "caf\u00e9\ncafe\u0301\n".encode()


@awkward(
    "text",
    "values",
    what="There are invisible characters in the words, and a space that isn't the usual one.",
    seen="Names, codes and passwords copied from web pages and documents.",
    reader="Return them as stored. Know that 'ana' won't match, and that trimming may not help.",
    content=["\u200bana", "10\u00a0000", "co\u00adoperate"],
)
def text_invisible_characters() -> bytes:
    return "\u200bana\n10\u00a0000\nco\u00adoperate\n".encode()


@awkward(
    "text",
    "damage",
    what="One line is Latin-1 and the rest is UTF-8, so no single encoding is right.",
    seen="Logs that several programs write to, and files joined together from several sources.",
    reader="Refuse it and say where the bad byte is, or replace it if the caller asked for that.",
    repair=lambda data: data.replace(b"\xeb", "ë".encode()),
)
def text_two_encodings() -> bytes:
    return "Kraków\n".encode() + "Zoë\n".encode("latin-1") + "東京\n".encode()


@awkward(
    "text",
    "damage",
    what="The file ends in the middle of a character, after two of its three bytes.",
    seen="Text cut to a number of bytes, and downloads read in pieces.",
    reader="Refuse it and say that the text ends too early. Don't drop the bytes without a word.",
    repair=lambda data: data + b"\xac",
)
def text_cut_off_character() -> bytes:
    return "東京 costs 5 €".encode()[:-1]
