"""Reading a spreadsheet of the translations as another program does, and saving it
again with answers in it."""

from __future__ import annotations

import zipfile
from pathlib import Path
from xml.etree import ElementTree
from xml.sax.saxutils import escape

MAIN = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"

Row = dict[str, str]


def rows_in(path: Path) -> list[Row]:
    """Return the rows of the first sheet by the names in its first row."""
    with zipfile.ZipFile(path) as archive:
        assert archive.testzip() is None
        texts = [
            "".join(text.text or "" for text in item.iter(f"{MAIN}t"))
            for item in ElementTree.fromstring(archive.read("xl/sharedStrings.xml"))
        ]
        sheet = ElementTree.fromstring(archive.read("xl/worksheets/sheet1.xml"))
    table = []
    for row in sheet.iter(f"{MAIN}row"):
        cells: dict[str, str] = {}
        for cell in row.iter(f"{MAIN}c"):
            value = cell.find(f"{MAIN}v")
            if value is not None and value.text is not None:
                column = cell.attrib["r"].rstrip("0123456789")
                cells[column] = texts[int(value.text)]
        table.append(cells)
    names = table[0]
    return [
        {name: row.get(column, "") for column, name in names.items()}
        for row in table[1:]
    ]


def save_elsewhere(path: Path, rows: list[Row]) -> None:
    """Save rows as some programs do: texts in the cells, in pieces with their own
    looks, below a title, and behind a sheet of the program itself."""
    names = list(rows[0])
    lines = [["Table 1"], names, *([row[name] for name in names] for row in rows)]
    written = []
    for number, line in enumerate(lines, start=1):
        cells = "".join(
            f'<c r="{chr(65 + at)}{number}" t="inlineStr"><is>'
            f'<r><t xml:space="preserve">{escape(text[:3])}</t></r>'
            f'<r><t xml:space="preserve">{escape(text[3:])}</t></r></is></c>'
            for at, text in enumerate(line)
            if text
        )
        written.append(f'<row r="{number}">{cells}</row>')
    start = f'<worksheet xmlns="{MAIN[1:-1]}"><sheetData>'
    end = "</sheetData></worksheet>"
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr("xl/worksheets/sheet1.xml", start + end)
        archive.writestr("xl/worksheets/sheet2.xml", start + "".join(written) + end)
