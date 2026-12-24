"""A small XLSX writer, for workbooks that ordinary libraries won't write."""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from xml.sax.saxutils import escape, quoteattr

from awkward_files._writers.zips import Entry, zip_file

_HEAD = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
_MAIN = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
_OFFICE = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
_PACKAGE = "http://schemas.openxmlformats.org/package/2006"
_TYPE = "application/vnd.openxmlformats-officedocument.spreadsheetml"

DATE = 1
"""The style of a cell that holds a date."""


@dataclass(frozen=True)
class Cell:
    """A cell written by hand: the XML inside it, its type and its style."""

    xml: str
    type: str = "n"
    style: int = 0


Row = Sequence[str | int | float | Cell | None]


@dataclass(frozen=True)
class Sheet:
    """Rows of cells. None leaves a cell out of the file."""

    rows: Sequence[Row] = ()
    first_row: int = 1
    first_column: int = 1
    after: str = ""
    """XML to put after the rows, such as merged cells."""
    dimension: str | None = None
    hidden: bool = False


def text_item(text: str) -> str:
    return f'<t xml:space="preserve">{escape(text)}</t>'


def workbook(
    sheets: Mapping[str, Sheet],
    *,
    from_1904: bool = False,
    leave_out: Sequence[str] = (),
) -> bytes:
    """Build a workbook. `leave_out` names parts to leave out of the archive."""
    strings: dict[str, int] = {}
    parts = {}
    for number, sheet in enumerate(sheets.values(), 1):
        parts[f"xl/worksheets/sheet{number}.xml"] = _sheet(sheet, strings)
    numbers = range(1, len(sheets) + 1)
    links = "".join(
        f'<Relationship Id="rId{n}" Type="{_OFFICE}/worksheet" Target="worksheets/sheet{n}.xml"/>'
        for n in numbers
    )
    listed = "".join(
        f'<sheet name={quoteattr(name)} sheetId="{n}"'
        f'{" state=" + quoteattr("hidden") if sheet.hidden else ""} r:id="rId{n}"/>'
        for n, (name, sheet) in enumerate(sheets.items(), 1)
    )
    types = "".join(
        f'<Override PartName="/xl/worksheets/sheet{n}.xml" ContentType="{_TYPE}.worksheet+xml"/>'
        for n in numbers
    )
    parts = {
        "[Content_Types].xml": f'<Types xmlns="{_PACKAGE}/content-types">'
        '<Default Extension="rels"'
        ' ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        f'<Override PartName="/xl/workbook.xml" ContentType="{_TYPE}.sheet.main+xml"/>'
        f'<Override PartName="/xl/styles.xml" ContentType="{_TYPE}.styles+xml"/>'
        f'<Override PartName="/xl/sharedStrings.xml" ContentType="{_TYPE}.sharedStrings+xml"/>'
        f"{types}</Types>",
        "_rels/.rels": f'<Relationships xmlns="{_PACKAGE}/relationships">'
        f'<Relationship Id="rId1" Type="{_OFFICE}/officeDocument" Target="xl/workbook.xml"/>'
        "</Relationships>",
        "xl/workbook.xml": f'<workbook xmlns="{_MAIN}" xmlns:r="{_OFFICE}">'
        f"<workbookPr{' date1904=' + quoteattr('1') if from_1904 else ''}/>"
        f"<sheets>{listed}</sheets></workbook>",
        "xl/_rels/workbook.xml.rels": f'<Relationships xmlns="{_PACKAGE}/relationships">'
        f'{links}<Relationship Id="rId{len(sheets) + 1}" Type="{_OFFICE}/styles"'
        f' Target="styles.xml"/><Relationship Id="rId{len(sheets) + 2}"'
        f' Type="{_OFFICE}/sharedStrings" Target="sharedStrings.xml"/></Relationships>',
        "xl/styles.xml": f'<styleSheet xmlns="{_MAIN}">'
        '<fonts count="1"><font><sz val="11"/><name val="Calibri"/></font></fonts>'
        '<fills count="2"><fill><patternFill patternType="none"/></fill>'
        '<fill><patternFill patternType="gray125"/></fill></fills>'
        '<borders count="1"><border><left/><right/><top/><bottom/><diagonal/></border></borders>'
        '<cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/>'
        '</cellStyleXfs><cellXfs count="2">'
        '<xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/>'
        '<xf numFmtId="14" fontId="0" fillId="0" borderId="0" xfId="0" applyNumberFormat="1"/>'
        '</cellXfs><cellStyles count="1"><cellStyle name="Normal" xfId="0" builtinId="0"/>'
        "</cellStyles></styleSheet>",
        "xl/sharedStrings.xml": f'<sst xmlns="{_MAIN}">'
        + "".join(f"<si>{item}</si>" for item in strings)
        + "</sst>",
        **parts,
    }
    return zip_file(
        [
            Entry(name.encode(), (_HEAD + xml).encode())
            for name, xml in parts.items()
            if name not in leave_out
        ]
    )


def _sheet(sheet: Sheet, strings: dict[str, int]) -> str:
    rows = ""
    for r, row in enumerate(sheet.rows, sheet.first_row):
        cells = ""
        for c, value in enumerate(row, sheet.first_column):
            if value is None:
                continue
            if isinstance(value, str):
                index = strings.setdefault(text_item(value), len(strings))
                value = Cell(f"<v>{index}</v>", "s")
            elif not isinstance(value, Cell):
                value = Cell(f"<v>{value!r}</v>")
            # Only the first 26 columns can be used.
            cells += f'<c r="{chr(64 + c)}{r}" s="{value.style}" t="{value.type}">{value.xml}</c>'
        rows += f'<row r="{r}">{cells}</row>'
    dimension = f'<dimension ref="{sheet.dimension}"/>' if sheet.dimension else ""
    return (
        f'<worksheet xmlns="{_MAIN}">{dimension}<sheetData>{rows}</sheetData>'
        f"{sheet.after}</worksheet>"
    )
