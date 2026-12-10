"""Create an editable Word report from Markdown using the Python standard library."""
from pathlib import Path
import re
import xml.etree.ElementTree as ET
from zipfile import ZipFile, ZIP_DEFLATED

ROOT = Path(__file__).resolve().parents[1]
W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
ET.register_namespace("w", W)


def add(parent, name, attributes=None):
    return ET.SubElement(parent, f"{{{W}}}{name}", {f"{{{W}}}{k}": str(v) for k, v in (attributes or {}).items()})


def paragraph(parent, text, style="Normal"):
    p = add(parent, "p")
    add(add(p, "pPr"), "pStyle", {"val": style})
    t = add(add(p, "r"), "t")
    t.set("{http://www.w3.org/XML/1998/namespace}space", "preserve")
    t.text = text.replace("**", "").replace("`", "")


def main():
    document = ET.Element(f"{{{W}}}document")
    body = add(document, "body")
    code, table = False, None
    for line in (ROOT / "docs/report.md").read_text().splitlines():
        if line.startswith("```"):
            code, table = not code, None
            continue
        if not line.strip():
            table = None
            continue
        if not code and line.startswith("|"):
            cells = [c.strip() for c in line.strip().strip("|").split("|")]
            if all(re.fullmatch(r":?-+:?", c) for c in cells):
                continue
            if table is None:
                table = add(body, "tbl")
                props = add(table, "tblPr")
                add(props, "tblW", {"type": "auto", "w": 0})
                borders = add(props, "tblBorders")
                for side in ["top", "left", "bottom", "right", "insideH", "insideV"]:
                    add(borders, side, {"val": "single", "sz": 4, "color": "BFBFBF"})
            row = add(table, "tr")
            for cell in cells:
                paragraph(add(row, "tc"), cell)
            continue
        table = None
        heading = re.match(r"^(#{1,4})\s+(.*)", line)
        if heading and not code:
            paragraph(body, heading[2], ["Title", "Heading1", "Heading2", "Heading3"][len(heading[1]) - 1])
        else:
            paragraph(body, line, "Code" if code else "Normal")
    section = add(body, "sectPr")
    add(section, "pgSz", {"w": 11906, "h": 16838})
    add(section, "pgMar", {"top": 1134, "right": 1134, "bottom": 1134, "left": 1417})
    styles = ET.Element(f"{{{W}}}styles")
    for name, size, bold, font in [("Normal", 24, False, "Times New Roman"), ("Title", 36, True, "Times New Roman"), ("Heading1", 30, True, "Times New Roman"), ("Heading2", 26, True, "Times New Roman"), ("Heading3", 24, True, "Times New Roman"), ("Code", 18, False, "Courier New")]:
        style = add(styles, "style", {"type": "paragraph", "styleId": name})
        add(style, "name", {"val": name})
        if name == "Normal":
            style.set(f"{{{W}}}default", "1")
        else:
            add(style, "basedOn", {"val": "Normal"})
        pp = add(style, "pPr")
        add(pp, "spacing", {"after": 120, "line": 276, "lineRule": "auto"})
        if name.startswith("Heading") or name == "Title":
            add(pp, "keepNext")
        if name == "Title":
            add(pp, "jc", {"val": "center"})
        rp = add(style, "rPr")
        add(rp, "rFonts", {"ascii": font, "hAnsi": font})
        add(rp, "sz", {"val": size})
        if bold:
            add(rp, "b")
    types = '''<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
<Default Extension="xml" ContentType="application/xml"/>
<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>
<Override PartName="/word/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.styles+xml"/>
</Types>'''
    rels = '''<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>
</Relationships>'''
    doc_rels = '''<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/>
</Relationships>'''
    output = ROOT / "docs/BaoCao-Lab2.docx"
    with ZipFile(output, "w", ZIP_DEFLATED) as archive:
        archive.writestr("[Content_Types].xml", types)
        archive.writestr("_rels/.rels", rels)
        archive.writestr("word/document.xml", ET.tostring(document, encoding="utf-8", xml_declaration=True))
        archive.writestr("word/styles.xml", ET.tostring(styles, encoding="utf-8", xml_declaration=True))
        archive.writestr("word/_rels/document.xml.rels", doc_rels)
    with ZipFile(output) as archive:
        assert archive.testzip() is None
        for name in archive.namelist():
            ET.fromstring(archive.read(name))
    print(f"Generated and checked: {output}")


if __name__ == "__main__":
    main()
