"""Generate a minimal, editable Word report using only the Python standard library."""
from pathlib import Path
import re
import xml.etree.ElementTree as ET
from zipfile import ZipFile, ZIP_DEFLATED

ROOT = Path(__file__).resolve().parents[1]
W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
ET.register_namespace("w", W)


def element(parent, name, attrs=None):
    return ET.SubElement(parent, f"{{{W}}}{name}", {f"{{{W}}}{k}": str(v) for k, v in (attrs or {}).items()})


def paragraph(parent, text, style=None):
    p = element(parent, "p")
    if style:
        element(element(p, "pPr"), "pStyle", {"val": style})
    run = element(p, "r")
    t = element(run, "t")
    t.set("{http://www.w3.org/XML/1998/namespace}space", "preserve")
    t.text = text.replace("**", "").replace("`", "")


def main():
    doc = ET.Element(f"{{{W}}}document")
    body = element(doc, "body")
    lines = (ROOT / "docs/report.md").read_text().splitlines()
    code = False
    table = None
    for line in lines:
        if line.startswith("```"):
            code = not code
            table = None
            continue
        if not code and line.startswith("|"):
            cells = [c.strip() for c in line.strip().strip("|").split("|")]
            if all(re.fullmatch(r":?-+:?", c) for c in cells):
                continue
            if table is None:
                table = element(body, "tbl")
                props = element(table, "tblPr")
                element(props, "tblW", {"w": 0, "type": "auto"})
                borders = element(props, "tblBorders")
                for side in ["top", "left", "bottom", "right", "insideH", "insideV"]:
                    element(borders, side, {"val": "single", "sz": 4, "color": "BFBFBF"})
            row = element(table, "tr")
            for cell in cells:
                paragraph(element(row, "tc"), cell)
            continue
        table = None
        if not line.strip():
            continue
        match = re.match(r"^(#{1,3})\s+(.*)", line)
        if match and not code:
            paragraph(body, match[2], ["Title", "Heading1", "Heading2"][len(match[1]) - 1])
        else:
            paragraph(body, line, "Code" if code else None)
    section = element(body, "sectPr")
    element(section, "pgSz", {"w": 11906, "h": 16838})
    element(section, "pgMar", {"top": 1134, "right": 1134, "bottom": 1134, "left": 1417})
    styles = ET.Element(f"{{{W}}}styles")
    for name, size, bold, font in [("Normal", 24, False, "Times New Roman"), ("Title", 34, True, "Times New Roman"), ("Heading1", 30, True, "Times New Roman"), ("Heading2", 26, True, "Times New Roman"), ("Code", 18, False, "Courier New")]:
        style = element(styles, "style", {"type": "paragraph", "styleId": name})
        element(style, "name", {"val": name})
        if name == "Normal":
            style.set(f"{{{W}}}default", "1")
        else:
            element(style, "basedOn", {"val": "Normal"})
        props = element(style, "pPr")
        element(props, "spacing", {"after": 120, "line": 276, "lineRule": "auto"})
        if name in ["Title", "Heading1", "Heading2"]:
            element(props, "keepNext")
        rp = element(style, "rPr")
        element(rp, "rFonts", {"ascii": font, "hAnsi": font})
        element(rp, "sz", {"val": size})
        if bold:
            element(rp, "b")
    content_types = '''<?xml version="1.0" encoding="UTF-8"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
<Default Extension="xml" ContentType="application/xml"/>
<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>
<Override PartName="/word/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.styles+xml"/>
</Types>'''
    rels = '''<?xml version="1.0" encoding="UTF-8"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>
</Relationships>'''
    doc_rels = '''<?xml version="1.0" encoding="UTF-8"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/>
</Relationships>'''
    output = ROOT / "docs/BaoCao-Lab1.docx"
    with ZipFile(output, "w", ZIP_DEFLATED) as archive:
        archive.writestr("[Content_Types].xml", content_types)
        archive.writestr("_rels/.rels", rels)
        archive.writestr("word/document.xml", ET.tostring(doc, encoding="utf-8", xml_declaration=True))
        archive.writestr("word/styles.xml", ET.tostring(styles, encoding="utf-8", xml_declaration=True))
        archive.writestr("word/_rels/document.xml.rels", doc_rels)
    with ZipFile(output) as archive:
        assert archive.testzip() is None
        for name in archive.namelist():
            ET.fromstring(archive.read(name))
    print(f"Generated and checked OOXML package: {output}")


if __name__ == "__main__":
    main()
