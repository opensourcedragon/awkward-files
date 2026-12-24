from awkward_files._core import awkward
from awkward_files._writers.workbooks import DATE, Cell, Row, Sheet, text_item, workbook


@awkward(
    "xlsx",
    "structure",
    what="Cells are merged, so one value covers several cells and the rest are empty.",
    seen="Reports laid out for people to look at, with headings across several columns.",
    reader="Return the value once, in the top left cell, and the other cells as empty.",
    content={
        "Sales": [["2024", None, "2025", None], ["Jan", "Feb", "Jan", "Feb"], [1, 2, 3, 4]],
    },
)
def xlsx_merged_cells() -> bytes:
    merged = '<mergeCells count="2"><mergeCell ref="A1:B1"/><mergeCell ref="C1:D1"/></mergeCells>'
    rows: list[Row] = [["2024", None, "2025", None], ["Jan", "Feb", "Jan", "Feb"], [1, 2, 3, 4]]
    return workbook({"Sales": Sheet(rows, after=merged)})


@awkward(
    "xlsx",
    "metadata",
    what="Dates are counted from 1904 instead of 1900, and one setting says so.",
    seen="Workbooks started in older versions of Excel for Mac, and copies of them since.",
    reader="Check the setting. Without it, every date is four years and a day too early.",
    content={"Dates": [["born"], ["2024-02-29T00:00:00"], ["1999-12-31T00:00:00"]]},
)
def xlsx_dates_from_1904() -> bytes:
    rows: list[Row] = [
        ["born"],
        [Cell("<v>43889</v>", style=DATE)],
        [Cell("<v>35063</v>", style=DATE)],
    ]
    return workbook({"Dates": Sheet(rows)}, from_1904=True)


@awkward(
    "xlsx",
    "values",
    what="Codes that look like numbers are stored as text, next to a real number.",
    seen="Postcodes, product codes and phone numbers in lists of customers or stock.",
    reader="Keep the text as text, with its zeros. Don't turn it into a number to be helpful.",
    content={"Stock": [["code", "count"], ["00420", 7], ["1E5", 3]]},
)
def xlsx_numbers_as_text() -> bytes:
    return workbook({"Stock": Sheet([["code", "count"], ["00420", 7], ["1E5", 3]])})


@awkward(
    "xlsx",
    "values",
    what="Some cells are formulas, stored with the answer from the last time they were worked out.",
    seen="Nearly every spreadsheet that a person made in Excel.",
    reader="Return the stored answers, or let the caller choose between answers and formulas.",
    content={"Bill": [["tea", 2], ["cake", 3], ["total", 5]]},
)
def xlsx_formulas() -> bytes:
    total = Cell("<f>SUM(B1:B2)</f><v>5</v>")
    return workbook({"Bill": Sheet([["tea", 2], ["cake", 3], ["total", total]])})


@awkward(
    "xlsx",
    "values",
    what="A formula has no stored answer, because no spreadsheet program has opened the file.",
    seen="Workbooks written by a script and never opened and saved in Excel.",
    reader="Say that the answer is missing. Don't return 0 as if it had been worked out.",
    content={"Bill": [["tea", 2], ["cake", 3], ["total", None]]},
)
def xlsx_formula_without_answer() -> bytes:
    total = Cell("<f>SUM(B1:B2)</f>")
    return workbook({"Bill": Sheet([["tea", 2], ["cake", 3], ["total", total]])})


@awkward(
    "xlsx",
    "values",
    what="Some cells hold errors, such as #DIV/0! and #N/A, instead of values.",
    seen="Averages of nothing, and lookups that found no match.",
    reader="Show that the cell is an error. Don't return 0 or skip the row.",
    content={"Means": [["mean", "match"], ["#DIV/0!", "#N/A"], [4, "yes"]]},
)
def xlsx_error_values() -> bytes:
    errors = [Cell("<f>1/0</f><v>#DIV/0!</v>", "e"), Cell("<v>#N/A</v>", "e")]
    return workbook({"Means": Sheet([["mean", "match"], errors, [4, "yes"]])})


@awkward(
    "xlsx",
    "metadata",
    what="The first sheet is hidden, so people who open the file never see it.",
    seen="Templates that keep their lists of choices or settings on a hidden sheet.",
    reader="Know that it's there. The first sheet in the file isn't the first one people see.",
    content={"Choices": [["red"], ["blue"]], "Orders": [["colour"], ["blue"]]},
)
def xlsx_hidden_sheet() -> bytes:
    choices = Sheet([["red"], ["blue"]], hidden=True)
    return workbook({"Choices": choices, "Orders": Sheet([["colour"], ["blue"]])})


@awkward(
    "xlsx",
    "empty",
    what="The first sheet is empty and the data is on the second.",
    seen="Workbooks where someone added a new sheet and left the blank one.",
    reader="Return no rows for the first sheet, without failing, and still offer the second.",
    content={"Sheet1": [], "Data": [["name"], ["Ana"]]},
)
def xlsx_empty_first_sheet() -> bytes:
    return workbook({"Sheet1": Sheet(), "Data": Sheet([["name"], ["Ana"]])})


@awkward(
    "xlsx",
    "structure",
    what="The table starts at cell C3, with nothing above it or to its left.",
    seen="Spreadsheets laid out by hand, with a margin.",
    reader="Keep each value at its own address, or say clearly that the margin was removed.",
    content={
        "Sheet1": [[None] * 4, [None] * 4, [None, None, "name", "age"], [None, None, "Ana", 31]]
    },
)
def xlsx_starts_at_c3() -> bytes:
    return workbook({"Sheet1": Sheet([["name", "age"], ["Ana", 31]], first_row=3, first_column=3)})


@awkward(
    "xlsx",
    "structure",
    what="Text is stored inside each cell and not in the shared list where Excel puts it.",
    seen="Workbooks written by reporting tools and database exports.",
    reader="Read both ways of storing text.",
    content={"Sheet1": [["name", "city"], ["Zoë", "Kraków"]]},
)
def xlsx_text_inside_cells() -> bytes:
    def inline(text: str) -> Cell:
        return Cell(f"<is>{text_item(text)}</is>", "inlineStr")

    rows = [[inline("name"), inline("city")], [inline("Zoë"), inline("Kraków")]]
    return workbook({"Sheet1": Sheet(rows)})


@awkward(
    "xlsx",
    "structure",
    what="One word in a cell is bold, so the cell's text is stored in three pieces.",
    seen="Notes and instructions that someone formatted by hand.",
    reader="Join the pieces and keep the spaces between them.",
    content={"Sheet1": [["Pay before Friday please"]]},
)
def xlsx_partly_bold_text() -> bytes:
    pieces = (
        f"<r>{text_item('Pay ')}</r><r><rPr><b/></rPr>{text_item('before Friday')}</r>"
        f"<r>{text_item(' please')}</r>"
    )
    return workbook({"Sheet1": Sheet([[Cell(f"<is>{pieces}</is>", "inlineStr")]])})


@awkward(
    "xlsx",
    "values",
    what="Sheet names have spaces, an apostrophe, an emoji and an ampersand.",
    seen="Any workbook whose sheets were named by a person.",
    reader="Return the names exactly, and quote them properly in formulas.",
    content={" Ana's list ": [["tea"]], "Q1 & Q2 😀": [["cake"]]},
)
def xlsx_odd_sheet_names() -> bytes:
    return workbook({" Ana's list ": Sheet([["tea"]]), "Q1 & Q2 😀": Sheet([["cake"]])})


@awkward(
    "xlsx",
    "metadata",
    what="The sheet says that it only covers cell A1, but it has more cells than that.",
    seen="Workbooks from programs that write the size first and never correct it.",
    reader="Go by the cells. The stated size is only a hint.",
    content={"Sheet1": [["name", "age"], ["Ana", 31], ["Ben", 42]]},
)
def xlsx_wrong_size_hint() -> bytes:
    return workbook({"Sheet1": Sheet([["name", "age"], ["Ana", 31], ["Ben", 42]], dimension="A1")})


@awkward(
    "xlsx",
    "damage",
    what="The end of the file is missing.",
    seen="Interrupted downloads and uploads.",
    reader="Refuse it and say that the file is damaged or incomplete.",
    repair=lambda data: data + _names()[len(data) :],
)
def xlsx_cut_off() -> bytes:
    return _names()[:1500]


@awkward(
    "xlsx",
    "damage",
    what="The workbook lists a sheet, but the part of the file that holds it isn't there.",
    seen="Workbooks edited by a script that unpacks and repacks them.",
    reader="Refuse it and name the missing sheet.",
    repair=lambda data: _names(),
)
def xlsx_missing_sheet() -> bytes:
    return _names(leave_out=["xl/worksheets/sheet1.xml"])


@awkward(
    "xlsx",
    "mislabelled",
    what="It's a CSV file that was given an .xlsx name.",
    seen="People who rename a file to convert it, and websites that name their exports wrongly.",
    reader="Refuse it and say that it isn't a spreadsheet, or notice that it's CSV and read it.",
    repair=lambda data: workbook(
        {"Sheet1": Sheet([line.split(",") for line in data.decode().splitlines()])}
    ),
)
def xlsx_really_csv() -> bytes:
    return b"name,city\r\nAna,Leeds\r\n"


def _names(leave_out: list[str] | None = None) -> bytes:
    return workbook({"Names": Sheet([["name"], ["Ana"]])}, leave_out=leave_out or [])
