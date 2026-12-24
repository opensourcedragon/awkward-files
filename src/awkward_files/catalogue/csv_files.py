from awkward_files._core import awkward


@awkward(
    "csv",
    "encoding",
    what="The text is UTF-16 with a byte order mark, so most letters take two bytes.",
    seen="Excel's 'Unicode Text' export, and reports from older Windows programs.",
    reader="Notice the byte order mark, or let the caller choose the encoding.",
    read_with={"encoding": "utf-16"},
    content=[["name", "city"], ["Zoë", "Kraków"], ["Jun", "東京"]],
)
def csv_utf_16() -> bytes:
    return b"\xff\xfe" + "name,city\r\nZoë,Kraków\r\nJun,東京\r\n".encode("utf-16-le")
