from awkward_files._core import awkward


@awkward(
    "csv",
    "encoding",
    what="The text is UTF-16 with a byte order mark, so most letters take two bytes.",
    seen="Reports from older Windows programs. Excel's 'Unicode Text' is the same, but with tabs.",
    reader="Notice the byte order mark, or let the caller choose the encoding.",
    read_with={"encoding": "utf-16"},
    content=[["name", "city"], ["Zoë", "Kraków"], ["Jun", "東京"]],
)
def csv_utf_16() -> bytes:
    return b"\xff\xfe" + "name,city\r\nZoë,Kraków\r\nJun,東京\r\n".encode("utf-16-le")


@awkward(
    "csv",
    "encoding",
    what="The text is UTF-8, but starts with an invisible byte order mark.",
    seen="Excel's 'CSV UTF-8' export.",
    reader="Drop the mark. If it stays, the first column is called '\\ufeffid' and not 'id'.",
    content=[["id", "name"], ["1", "Zoë"]],
)
def csv_byte_order_mark() -> bytes:
    return b"\xef\xbb\xbf" + "id,name\r\n1,Zoë\r\n".encode()


@awkward(
    "csv",
    "encoding",
    what="The text is Windows-1252, where the euro sign and curly quotes are single bytes.",
    seen="Excel's plain 'CSV' export on Windows in Western Europe and the Americas.",
    reader="Let the caller choose the encoding. As Latin-1, € turns into an invisible character.",
    read_with={"encoding": "windows-1252"},
    content=[["item", "price"], ["Zoë’s “special”", "€5"]],
)
def csv_windows_1252() -> bytes:
    return "item,price\r\nZoë’s “special”,€5\r\n".encode("windows-1252")


@awkward(
    "csv",
    "structure",
    what="Semicolons separate the fields, because the commas are decimal points.",
    seen="Excel in most of Europe, where 1.5 is written 1,5.",
    reader="Let the caller choose the separator, and don't split the numbers.",
    read_with={"delimiter": ";"},
    content=[["item", "price"], ["tea", "1,50"], ["cake", "2,75"]],
)
def csv_semicolons() -> bytes:
    return b"item;price\r\ntea;1,50\r\ncake;2,75\r\n"


@awkward(
    "csv",
    "structure",
    what="Tabs separate the fields. A comma belongs to the item name.",
    seen="Cells copied from a spreadsheet or saved as tab-delimited text in Excel.",
    reader="Split at tabs so the whole item name stays in the first column.",
    read_with={"delimiter": "\t"},
    content=[["item", "quantity"], ["pencils, blue", "12"], ["erasers", "4"]],
)
def csv_tabs() -> bytes:
    return b"item\tquantity\r\npencils, blue\t12\r\nerasers\t4\r\n"


@awkward(
    "csv",
    "structure",
    what="A quoted field has a line break inside it.",
    seen="Addresses and comments that people typed into a form.",
    reader="Keep the line break as part of the field. Don't split the file into lines first.",
    content=[["name", "address"], ["Ana", "1 High Street\nLeeds"], ["Ben", "2 Low Road"]],
)
def csv_newline_in_quotes() -> bytes:
    return b'name,address\r\nAna,"1 High Street\nLeeds"\r\nBen,2 Low Road\r\n'


@awkward(
    "csv",
    "structure",
    what="Quoted fields contain commas, and quotation marks written twice.",
    seen="Product names with sizes in inches, and quoted speech.",
    reader="Turn each doubled quotation mark into one, and keep the commas.",
    content=[["item", "size"], ['TV, 32" wide', '32"'], ['"Best" kettle', ""]],
)
def csv_doubled_quotes() -> bytes:
    return b'item,size\r\n"TV, 32"" wide","32"""\r\n"""Best"" kettle",""\r\n'


@awkward(
    "csv",
    "structure",
    what="Lines end with a carriage return alone, with no line feed anywhere.",
    seen="Excel's 'CSV (Macintosh)' export, and files from very old Macs.",
    reader="Treat a lone carriage return as the end of a line. Don't return one enormous row.",
    content=[["name", "age"], ["Ana", "31"], ["Ben", "42"]],
)
def csv_old_mac_line_endings() -> bytes:
    return b"name,age\rAna,31\rBen,42\r"


@awkward(
    "csv",
    "values",
    what="The fields are made of digits but aren't numbers: some start with 0, one is very long.",
    seen="Postcodes, phone numbers, and card, account and product numbers.",
    reader="Keep every digit. As numbers, 00420 becomes 420 and the long one gets rounded.",
    content=[["code", "account"], ["00420", "12345678901234567890"], ["007", "0"]],
)
def csv_leading_zeros() -> bytes:
    return b"code,account\r\n00420,12345678901234567890\r\n007,0\r\n"


@awkward(
    "csv",
    "values",
    what="Fields start with =, +, - or @, which spreadsheets take for formulas.",
    seen="Phone numbers, user names, and notes typed with a dash at the start.",
    reader="Keep them as text, and never calculate them.",
    content=[["note", "contact"], ["=1+1", "+44 20 7946 0000"], ["-none-", "@ana"]],
)
def csv_formula_lookalikes() -> bytes:
    return b"note,contact\r\n=1+1,+44 20 7946 0000\r\n-none-,@ana\r\n"


@awkward(
    "csv",
    "values",
    what="Real values look like missing ones: NA, None, null and nan.",
    seen="Namibia's country code is NA, and None and Null are surnames.",
    reader="Keep them as text. Only the field with nothing in it is empty.",
    content=[["surname", "country"], ["Null", "NA"], ["None", "nan"], ["Ito", ""]],
)
def csv_missing_lookalikes() -> bytes:
    return b"surname,country\r\nNull,NA\r\nNone,nan\r\nIto,\r\n"


@awkward(
    "csv",
    "structure",
    what="There are blank lines between the rows and at the end.",
    seen="Files edited by hand, and files made by joining others together.",
    reader="Skip the blank lines. Don't return empty rows or stop at the first one.",
    content=[["name", "age"], ["Ana", "31"], ["Ben", "42"]],
)
def csv_blank_lines() -> bytes:
    return b"name,age\r\n\r\nAna,31\r\n\r\n\r\nBen,42\r\n\r\n"


@awkward(
    "csv",
    "structure",
    what="Two columns have the same name.",
    seen="Reports that join two tables, and spreadsheets with a repeated heading.",
    reader="Keep both columns. Rows stored by column name lose the first one without a word.",
    content=[["name", "amount", "amount"], ["Ana", "10", "12"], ["Ben", "20", "24"]],
)
def csv_repeated_column() -> bytes:
    return b"name,amount,amount\r\nAna,10,12\r\nBen,20,24\r\n"


@awkward(
    "csv",
    "empty",
    what="There is a header, but no rows after it.",
    seen="Exports of a search or a day that had no results.",
    reader="Return the header and no rows. Don't fail, and don't take the header for data.",
    content=[["name", "age"]],
)
def csv_header_only() -> bytes:
    return b"name,age\r\n"


@awkward(
    "csv",
    "empty",
    what="The file is zero bytes long, so it doesn't even have a header.",
    seen="Exports that failed, and files that were created but never written to.",
    reader="Say that the file is empty, and not something vague about columns or indexes.",
    repair=lambda data: data + b"name,age\r\n",
)
def csv_empty() -> bytes:
    return b""


@awkward(
    "csv",
    "values",
    what="One field is 150,000 letters long.",
    seen="Web pages, logs and encoded pictures stored in a database column.",
    reader="Return the whole field. Python's csv module stops at 131,072 unless told otherwise.",
    content=[["id", "body"], ["1", "long " * 30_000], ["2", "short"]],
)
def csv_long_field() -> bytes:
    return b"id,body\r\n1," + b"long " * 30_000 + b"\r\n2,short\r\n"


@awkward(
    "csv",
    "damage",
    what="One row has a field too many, because a comma in a name wasn't quoted.",
    seen="Files made by joining values with commas instead of using a CSV library.",
    reader="Refuse it and name the line. Don't drop the extra field or shift the columns.",
    repair=lambda data: data.replace(b"Smith, Ana", b'"Smith, Ana"'),
)
def csv_unquoted_comma() -> bytes:
    return b"name,age\r\nJones,42\r\nSmith, Ana,31\r\n"


@awkward(
    "csv",
    "damage",
    what="A quotation mark is opened and never closed.",
    seen="Files that were cut short, and files written without a CSV library.",
    reader="Refuse it. Don't return the rest of the file as one field.",
    repair=lambda data: data.replace(b'"Ana', b'"Ana"'),
)
def csv_unclosed_quote() -> bytes:
    return b'name,age\r\n"Ana,31\r\nBen,42\r\n'
