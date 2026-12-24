import json

from awkward_files._core import awkward
from awkward_files._writers import ERROR_PAGE


@awkward(
    "json",
    "damage",
    what="The file stops partway through, before the last text and brackets are closed.",
    seen="Interrupted downloads, full disks, and programs stopped while saving.",
    reader="Refuse it and say that the file ends too early. Don't return the part that arrived.",
    repair=lambda data: data + b'pped"}]}',
)
def json_cut_off() -> bytes:
    return b'{"orders": [{"id": 1, "status": "paid"}, {"id": 2, "status": "shi'


@awkward(
    "json",
    "encoding",
    what="It starts with an invisible byte order mark, which the JSON standard forbids.",
    seen="Files saved by older versions of Notepad and PowerShell.",
    reader="Either skip the mark or name it in the error. The standard allows both.",
    repair=lambda data: data.removeprefix(b"\xef\xbb\xbf"),
)
def json_byte_order_mark() -> bytes:
    return b'\xef\xbb\xbf{"name": "Ana"}'


@awkward(
    "json",
    "encoding",
    what="The text is UTF-16, but the JSON standard asks for UTF-8.",
    seen="Output sent to a file with > in Windows PowerShell.",
    reader="Refuse it and name the encoding, or read it correctly. Don't return garbled text.",
    repair=lambda data: data.decode("utf-16").encode(),
)
def json_utf_16() -> bytes:
    return b"\xff\xfe" + '{"name": "Zoë"}\r\n'.encode("utf-16-le")


@awkward(
    "json",
    "encoding",
    what="An emoji is written as two \\u codes, which only mean something as a pair.",
    seen="JSON written by Python, PHP and others with their default settings.",
    reader="Join the two codes into one character.",
    content={"mood": "😀", "place": "Kraków"},
)
def json_escaped_emoji() -> bytes:
    return rb'{"mood": "\ud83d\ude00", "place": "Krak\u00f3w"}'


@awkward(
    "json",
    "values",
    what="The numbers are too big to be stored exactly as ordinary decimal numbers.",
    seen="IDs from social networks and databases.",
    reader="Keep every digit. JavaScript and others turn 9007199254740993 into 9007199254740992.",
    content={"ids": [9007199254740993, 1234567890123456789]},
)
def json_big_numbers() -> bytes:
    return b'{"ids": [9007199254740993, 1234567890123456789]}'


@awkward(
    "json",
    "structure",
    what="The same key appears twice in one object, with different values.",
    seen="Settings files edited by hand, and files merged by a script.",
    reader="Refuse it, warn, or keep the last value as most readers do. Write down which.",
    content={"port": 9090, "debug": False},
)
def json_repeated_key() -> bytes:
    return b'{"port": 8080, "debug": false, "port": 9090}'


@awkward(
    "json",
    "values",
    what="It has NaN and Infinity in it, which aren't allowed in JSON.",
    seen="Measurements and averages saved by Python, whose json module writes them by default.",
    reader="Refuse it. Python's json module accepts it unless told otherwise.",
    repair=lambda data: data.replace(b"-Infinity", b"null").replace(b"NaN", b"null"),
)
def json_not_a_number() -> bytes:
    return b'{"mean": NaN, "lowest": -Infinity, "count": 0}'


@awkward(
    "json",
    "damage",
    what="There is a comma after the last item in a list and in an object.",
    seen="Settings files edited by hand, where JavaScript habits creep in.",
    reader="Refuse it and point to the comma.",
    repair=lambda data: data.replace(b",\n  ]", b"\n  ]").replace(b",\n}", b"\n}"),
)
def json_trailing_comma() -> bytes:
    return b'{\n  "colours": [\n    "red",\n    "blue",\n  ],\n}\n'


@awkward(
    "json",
    "damage",
    what="It has comments in it, which aren't allowed in JSON.",
    seen="Settings files for editors and compilers, which use their own relaxed kind of JSON.",
    reader="Refuse it and point to the comment, unless you promise to accept comments.",
    repair=lambda data: data.replace(b"  // seconds", b"").replace(b"/* off for now */ ", b""),
)
def json_comments() -> bytes:
    return b'{\n  "timeout": 30,  // seconds\n  "retry": /* off for now */ false\n}\n'


@awkward(
    "json",
    "damage",
    what="It uses single quotes, and True and None, because it's a printed Python value.",
    seen="Scripts that write str(data) to a file instead of using a JSON library.",
    reader="Refuse it. Never run it as code to get at the values.",
    repair=lambda data: (
        data.replace(b"'", b'"').replace(b"True", b"true").replace(b"None", b"null")
    ),
)
def json_python_printout() -> bytes:
    return b"{'name': 'Ana', 'member': True, 'phone': None}\n"


@awkward(
    "json",
    "mislabelled",
    what="It's JSON Lines: a separate JSON value on every line, and not one JSON value.",
    seen="Logs and big data exports that were given the wrong extension.",
    reader="Refuse it and say that there is more data after the first value.",
    repair=lambda data: b"[" + b",".join(data.splitlines()) + b"]",
)
def json_really_json_lines() -> bytes:
    return b'{"id": 1}\n{"id": 2}\n{"id": 3}\n'


@awkward(
    "json",
    "damage",
    what="There is a real line break inside a text, where the standard asks for \\n.",
    seen="JSON made by pasting text into a template.",
    reader="Refuse it and point to the line.",
    repair=lambda data: data.replace(b"\n", b"\\n"),
)
def json_raw_line_break() -> bytes:
    return b'{"address": "1 High Street\nLeeds"}'


@awkward(
    "json",
    "empty",
    what="The whole file is the word null, which is valid JSON.",
    seen="Saved replies from web services that had nothing to return.",
    reader="Accept it as JSON, then check for it before looking for keys inside.",
    content=None,
)
def json_just_null() -> bytes:
    return b"null\n"


@awkward(
    "json",
    "empty",
    what="The file is zero bytes long, which isn't valid JSON.",
    seen="Settings files caught by a crash or a full disk while being saved.",
    reader="Say that the file is empty. Don't treat it as an empty object.",
    repair=lambda data: data + b"{}",
)
def json_empty() -> bytes:
    return b""


@awkward(
    "json",
    "mislabelled",
    what="It's a web page with an error message, saved under a .json name.",
    seen="Scripts that save a download without checking whether it worked.",
    reader="Refuse it, and show the start of the text so that the cause is clear.",
    repair=lambda data: json.dumps({"error": data.decode()}).encode(),
)
def json_really_html() -> bytes:
    return ERROR_PAGE
