"""Writing the spreadsheet as an .xlsx file, and reading it as any program saves it.

It is made without a library, because it needs only texts, and Artwall has none for it.
The texts are shared strings, because not every program reads them in the cells.
"""

from __future__ import annotations

import re
import zipfile
from collections.abc import Iterator
from dataclasses import astuple, dataclass
from pathlib import Path
from xml.etree import ElementTree
from xml.sax.saxutils import escape, quoteattr

NOT_READ = "Not yet"


@dataclass(frozen=True)
class Row:
    """A text with what somebody can say about it, in the order of the columns."""

    read: str
    where: str
    about: str
    english: str
    translation: str
    # What the reader wrote: a better translation, or a remark.
    answer: str
    message: str
    version: str


# The heading of each column with its width, in characters.
COLUMNS = {
    "read": ("Read", 9),
    "where": ("Where", 34),
    "about": ("About", 34),
    "english": ("English", 60),
    "translation": ("Translation", 60),
    "answer": ("Better one", 60),
    "message": ("Message", 40),
    "version": ("Version", 14),
}
# A program or a reader can take the others out.
NEEDED = ("english", "translation", "answer", "message", "version")


class SpreadsheetError(Exception):
    """A file that cannot be used, with words for whoever named it."""


_MAIN = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
_PACKAGE = "http://schemas.openxmlformats.org/package/2006"
_OFFICE = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
_TYPE = "application/vnd.openxmlformats-officedocument.spreadsheetml"
_START = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'

_CONTENT_TYPES = f"""{_START}<Types xmlns="{_PACKAGE}/content-types">\
<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>\
<Default Extension="xml" ContentType="application/xml"/>\
<Override PartName="/xl/workbook.xml" ContentType="{_TYPE}.sheet.main+xml"/>\
<Override PartName="/xl/worksheets/sheet1.xml" ContentType="{_TYPE}.worksheet+xml"/>\
<Override PartName="/xl/styles.xml" ContentType="{_TYPE}.styles+xml"/>\
<Override PartName="/xl/sharedStrings.xml" ContentType="{_TYPE}.sharedStrings+xml"/>\
</Types>"""

_RELATIONS = f"""{_START}<Relationships xmlns="{_PACKAGE}/relationships">\
<Relationship Id="rId1" Type="{_OFFICE}/officeDocument" Target="xl/workbook.xml"/>\
</Relationships>"""

_WORKBOOK_RELATIONS = f"""{_START}<Relationships xmlns="{_PACKAGE}/relationships">\
<Relationship Id="rId1" Type="{_OFFICE}/worksheet" Target="worksheets/sheet1.xml"/>\
<Relationship Id="rId2" Type="{_OFFICE}/styles" Target="styles.xml"/>\
<Relationship Id="rId3" Type="{_OFFICE}/sharedStrings" Target="sharedStrings.xml"/>\
</Relationships>"""

# The looks of cells by their place in cellXfs below.
_USUAL, _HEADING, _UNREAD = 0, 1, 2

_STYLES = f"""{_START}<styleSheet xmlns="{_MAIN}">\
<fonts count="2"><font><sz val="12"/><name val="Arial"/></font>\
<font><b/><sz val="12"/><name val="Arial"/></font></fonts>\
<fills count="4"><fill><patternFill patternType="none"/></fill>\
<fill><patternFill patternType="gray125"/></fill>\
<fill><patternFill patternType="solid"><fgColor rgb="FFE7E3DA"/></patternFill></fill>\
<fill><patternFill patternType="solid"><fgColor rgb="FFFFF2CC"/></patternFill></fill></fills>\
<borders count="1"><border><left/><right/><top/><bottom/><diagonal/></border></borders>\
<cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs>\
<cellXfs count="3">\
{
    "".join(
        f'<xf numFmtId="0" fontId="{font}" fillId="{fill}" borderId="0" xfId="0"'
        ' applyFont="1" applyFill="1" applyAlignment="1">'
        '<alignment vertical="top" wrapText="1"/></xf>'
        for font, fill in ((0, 0), (1, 2), (0, 3))
    )
}</cellXfs>\
<cellStyles count="1"><cellStyle name="Normal" xfId="0" builtinId="0"/></cellStyles>\
</styleSheet>"""


def write(path: Path, title: str, rows: list[Row]) -> None:
    """Write the rows below the names of their columns. Those that nobody has read have
    a color."""
    places: dict[str, int] = {}
    lines = []
    headings = Row(**{name: heading for name, (heading, _) in COLUMNS.items()})
    for number, row in enumerate([headings, *rows], 1):
        look = _HEADING if number == 1 else _UNREAD if row.read == NOT_READ else _USUAL
        cells = []
        for column, text in enumerate(astuple(row)):
            cell = f'<c r="{chr(ord("A") + column)}{number}" s="{look}"'
            if text:
                place = places.setdefault(text, len(places))
                cells.append(f'{cell} t="s"><v>{place}</v></c>')
            else:
                cells.append(f"{cell}/>")
        lines.append(f'<row r="{number}">{"".join(cells)}</row>')

    area = f"A1:{chr(ord('A') + len(COLUMNS) - 1)}{len(lines)}"
    widths = "".join(
        f'<col min="{at}" max="{at}" width="{width}" customWidth="1"/>'
        for at, (_, width) in enumerate(COLUMNS.values(), 1)
    )
    sheet = (
        f'{_START}<worksheet xmlns="{_MAIN}"><dimension ref="{area}"/>'
        '<sheetViews><sheetView workbookViewId="0"><pane ySplit="1" topLeftCell="A2"'
        ' activePane="bottomLeft" state="frozen"/></sheetView></sheetViews>'
        f"<cols>{widths}</cols><sheetData>{''.join(lines)}</sheetData>"
        f'<autoFilter ref="{area}"/></worksheet>'
    )
    texts = "".join(
        f'<si><t xml:space="preserve">{escape(text)}</t></si>' for text in places
    )
    workbook = (
        f'{_START}<workbook xmlns="{_MAIN}" xmlns:r="{_OFFICE}"><sheets>'
        f'<sheet name={quoteattr(title)} sheetId="1" r:id="rId1"/></sheets></workbook>'
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("[Content_Types].xml", _CONTENT_TYPES)
        archive.writestr("_rels/.rels", _RELATIONS)
        archive.writestr("xl/workbook.xml", workbook)
        archive.writestr("xl/_rels/workbook.xml.rels", _WORKBOOK_RELATIONS)
        archive.writestr("xl/styles.xml", _STYLES)
        archive.writestr(
            "xl/sharedStrings.xml",
            f'{_START}<sst xmlns="{_MAIN}" uniqueCount="{len(places)}">{texts}</sst>',
        )
        archive.writestr("xl/worksheets/sheet1.xml", sheet)


def read(path: Path) -> list[Row]:
    """Return the rows of the first table with the columns of the spreadsheet, wherever
    a program put it."""
    try:
        with zipfile.ZipFile(path) as archive:
            names = archive.namelist()
            texts: list[str] = []
            if "xl/sharedStrings.xml" in names:
                shared = ElementTree.fromstring(archive.read("xl/sharedStrings.xml"))
                texts = [_text_in(one) for one in shared.iter(f"{{{_MAIN}}}si")]
            sheets = [
                ElementTree.fromstring(archive.read(name))
                for name in sorted(names)
                if re.fullmatch(r"xl/worksheets/[^/]+\.xml", name)
            ]
    except OSError as error:
        raise SpreadsheetError(f"{path} cannot be read: {error.strerror}.") from error
    except (zipfile.BadZipFile, ElementTree.ParseError) as error:
        raise SpreadsheetError(
            f"{path} is not an .xlsx file. Export or save it as one."
        ) from error

    needed = {COLUMNS[name][0] for name in NEEDED}
    for sheet in sheets:
        lines = _lines(sheet, texts)
        for line in lines:
            if needed <= set(line.values()):
                columns = {heading: column for column, heading in line.items()}
                places = {
                    name: columns.get(heading, -1)
                    for name, (heading, _) in COLUMNS.items()
                }
                return [
                    Row(**{name: row.get(at, "") for name, at in places.items()})
                    for row in lines
                ]
    raise SpreadsheetError(
        f"{path} does not have the columns {', '.join(sorted(needed))}."
    )


def _lines(sheet: ElementTree.Element, texts: list[str]) -> Iterator[dict[int, str]]:
    """Read the cells of each row by the number of their column."""
    for row in sheet.iter(f"{{{_MAIN}}}row"):
        cells: dict[int, str] = {}
        column = -1
        for cell in row.iter(f"{{{_MAIN}}}c"):
            letters = cell.get("r", "").rstrip("0123456789")
            column = _column(letters) if letters else column + 1
            value = cell.findtext(f"{{{_MAIN}}}v", "")
            if cell.get("t") == "s" and value:
                value = texts[int(value)]
            inside = cell.find(f"{{{_MAIN}}}is")
            cells[column] = value if inside is None else _text_in(inside)
        yield cells


def _column(letters: str) -> int:
    number = 0
    for letter in letters:
        number = number * 26 + ord(letter) - ord("A") + 1
    return number - 1


def _text_in(element: ElementTree.Element) -> str:
    """Join the pieces of a text, each with its own looks, without the readings that
    Japanese has beside it."""
    pieces = [
        *element.findall(f"{{{_MAIN}}}t"),
        *element.findall(f"{{{_MAIN}}}r/{{{_MAIN}}}t"),
    ]
    return "".join(piece.text or "" for piece in pieces)
