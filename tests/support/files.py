# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""Files written by hand: a PDF, with its lines, columns and tables, and a DOCX."""

import io
import re
import zipfile

W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"


def make_pdf(pages: list[list[tuple]], size=(612, 792), links=(), rotate=0) -> bytes:
    """A PDF of pages of lines (x, y, font size, text) in Helvetica, written by hand. In a line, "^{3,4}" is set as a
    superscript and "_{2}" as a subscript; "~{NP}" is set in a font of mathematical letters, which a PDF holds as
    characters beyond Unicode's first plane (its P is U+1D443), and "~{2}" is the 2 of Word's formulas, U+0B36. A line
    that begins with "|" is set sideways, as the stamp of arXiv in the margin is. `links`: (page, (left, bottom, right,
    top), where), where a link leads being an address or (page, x, y)."""
    objects: list[bytes] = []

    def add(body: bytes) -> int:
        objects.append(body)
        return len(objects)

    def shown(text: str) -> bytes:
        return ("(" + text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)") + ") Tj ").encode("cp1252")

    font = add(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>")
    letters = b"".join(
        b"<%02X> <%s>\n" % (ord(plain), chr(code).encode("utf-16-be", "surrogatepass").hex().upper().encode())
        for plain, code in (
            ("N", 0x1D441),
            ("P", 0x1D443),
            ("n", 0x1D45B),
            ("!", 0x1F600),
            ("?", 0xD835),
            ("2", 0x0B36),
            ("a", 0x0B05),
        )
    )
    cmap = (
        b"/CIDInit /ProcSet findresource begin\n12 dict begin\nbegincmap\n/CMapName /Adobe-Identity-UCS def\n"
        b"/CMapType 2 def\n1 begincodespacerange\n<00> <FF>\nendcodespacerange\n7 beginbfchar\n"
        + letters
        + b"endbfchar\nendcmap\nCMapName currentdict /CMap defineresource pop\nend\nend"
    )
    mapped = add(b"<< /Length %d >>\nstream\n" % len(cmap) + cmap + b"\nendstream")
    maths = add(
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Oblique /Encoding /WinAnsiEncoding "
        b"/ToUnicode %d 0 R >>" % mapped
    )
    first = len(objects) + 1  # of each page: its content, then itself
    tree, kids = first + 2 * len(pages), [first + 2 * n + 1 for n in range(len(pages))]
    for n, lines in enumerate(pages):
        stream = b""
        for x, y, points, text in lines:
            along = b"0 1 -1 0" if text[:1] == "|" else b"1 0 0 1"
            stream += b"BT %s %.2f %.2f Tm /F1 %.2f Tf " % (along, x, y, points)
            for piece in re.split(r"([\^_~]\{[^}]*\})", text.removeprefix("|")):
                if piece[:2] == "~{":
                    stream += b"/F2 %.2f Tf " % points + shown(piece[2:-1]) + b"/F1 %.2f Tf " % points
                elif piece[:2] in ("^{", "_{"):
                    rise = points * (0.38 if piece[0] == "^" else -0.18)
                    stream += b"/F1 %.2f Tf %.2f Ts " % (points * 0.65, rise) + shown(piece[2:-1])
                    stream += b"/F1 %.2f Tf 0 Ts " % points
                elif piece:
                    stream += shown(piece)
            stream += b"ET\n"
        content = add(b"<< /Length %d >>\nstream\n" % len(stream) + stream + b"\nendstream")
        marks = b"".join(
            b"<< /Type /Annot /Subtype /Link /Rect [%.1f %.1f %.1f %.1f] %s >> "
            % (
                *box,
                (b"/A << /S /URI /URI (%s) >>" % where.encode())
                if isinstance(where, str)
                else b"/Dest [%d 0 R /XYZ %.1f %.1f null]" % (kids[where[0]], where[1], where[2]),
            )
            for page, box, where in links
            if page == n
        )
        add(
            b"<< /Type /Page /Parent %d 0 R /MediaBox [0 0 %d %d] /Rotate %d /Contents %d 0 R /Annots [%s] "
            b"/Resources << /Font << /F1 %d 0 R /F2 %d 0 R >> >> >>"
            % (tree, size[0], size[1], rotate, content, marks, font, maths)
        )
    assert add(b"<< /Type /Pages /Kids [%s] /Count %d >>" % (b" ".join(b"%d 0 R" % k for k in kids), len(kids))) == tree
    catalog = add(b"<< /Type /Catalog /Pages %d 0 R >>" % tree)
    out, offsets = bytearray(b"%PDF-1.4\n"), []
    for number, body in enumerate(objects, 1):
        offsets.append(len(out))
        out += b"%d 0 obj\n" % number + body + b"\nendobj\n"
    xref = len(out)
    out += b"xref\n0 %d\n0000000000 65535 f \n" % (len(objects) + 1) + b"".join(
        b"%010d 00000 n \n" % o for o in offsets
    )
    out += b"trailer\n<< /Size %d /Root %d 0 R >>\nstartxref\n%d\n%%%%EOF\n" % (len(objects) + 1, catalog, xref)
    return bytes(out)


def column(lines: list[str], x: float, top: float, points: float = 10.0, pitch: float = 12.0) -> list[tuple]:
    """Lines one under another from `top` down; a line that begins with ">" is moved right, as one that goes on."""
    return [
        (x + (14 if line.startswith(">") else 0), top - pitch * i, points, line.lstrip(">"))
        for i, line in enumerate(lines)
    ]


def docx(body: str, rels: str = "", **others: str) -> bytes:
    """A DOCX of paragraphs; `others` are its other parts, such as numbering="<w:num .../>"; `rels` its links."""
    data = io.BytesIO()
    with zipfile.ZipFile(data, "w") as archive:
        for part, inside in {"document": "<w:body>" + body + "</w:body>", **others}.items():
            archive.writestr(
                f"word/{part}.xml",
                f'<?xml version="1.0"?><w:{part} xmlns:w="{W}" xmlns:r="http://schemas.openxmlformats.org/'
                f'officeDocument/2006/relationships">{inside}</w:{part}>',
            )
        if rels:
            archive.writestr("word/_rels/document.xml.rels", f"<Relationships>{rels}</Relationships>")
    return data.getvalue()


def epub(chapters: list[str], lists: str = "", about: str = "", locked: str = "") -> bytes:
    """A book, a page of the web for each chapter, "text/1 one.xhtml" the first. `lists`: where the pages of the printed
    book begin, a <nav> or a <pageList>; `about`: what it says of itself; `locked`: the part that is encrypted."""
    is_new = "<nav" in lists
    kind, name = ("application/xhtml+xml", "nav.xhtml") if is_new else ("application/x-dtbncx+xml", "toc.ncx")
    names = [f"{n} one.xhtml" for n in range(1, len(chapters) + 1)]
    items = "".join(
        f'<item id="c{n}" href="text/{one.replace(" ", "%20")}" media-type="application/xhtml+xml"/>'
        for n, one in enumerate(names)
    )
    items += f'<item id="pages" href="{name}" media-type="{kind}" properties="{"nav" * is_new}"/>' * bool(lists)
    order = "".join(f'<itemref idref="c{n}"/>' for n in range(len(names)))
    parts = {
        "mimetype": "application/epub+zip",
        "META-INF/container.xml": '<container xmlns="urn:oasis:names:tc:opendocument:xmlns:container"><rootfiles>'
        '<rootfile full-path="OPS/book.opf"/></rootfiles></container>',
        "OPS/book.opf": '<package xmlns="http://www.idpf.org/2007/opf" xmlns:dc="http://purl.org/dc/elements/1.1/">'
        f"<metadata>{about}</metadata><manifest>{items}</manifest><spine>{order}</spine></package>",
        **{f"OPS/text/{one}": f"<html><body>{said}</body></html>" for one, said in zip(names, chapters, strict=True)},
        f"OPS/{name}": f'<html xmlns="http://www.w3.org/1999/xhtml" xmlns:epub="http://www.idpf.org/2007/ops">{lists}</html>',
    }
    if locked:
        parts["META-INF/encryption.xml"] = (
            '<encryption xmlns:enc="http://www.w3.org/2001/04/xmlenc#"><enc:EncryptedData><enc:CipherData>'
            f'<enc:CipherReference URI="{locked}"/></enc:CipherData></enc:EncryptedData></encryption>'
        )
    data = io.BytesIO()
    with zipfile.ZipFile(data, "w") as archive:
        for part, inside in parts.items():
            archive.writestr(part, inside)
    return data.getvalue()


def run(text: str, above: bool = False) -> str:
    text = text.replace("&", "&amp;").replace("<", "&lt;")
    return (
        "<w:r>"
        + ('<w:rPr><w:vertAlign w:val="superscript"/></w:rPr>' if above else "")
        + f'<w:t xml:space="preserve">{text}</w:t></w:r>'
    )


def paragraph(*runs: str, properties: str = "") -> str:
    return (
        "<w:p><w:pPr>"
        + properties
        + "</w:pPr>"
        + "".join(r if r.startswith("<w:") else run(r) for r in runs)
        + "</w:p>"
    )


def field(says: str, shown: str, data: str = "") -> str:
    """A field of Word, as reference managers write it: what it says, split over two runs, and what it shows."""
    says = says.replace("&", "&amp;").replace("<", "&lt;")
    half = len(says) // 2
    inside = f"<w:fldData>{data}</w:fldData>" if data else ""
    return (
        f'<w:r><w:fldChar w:fldCharType="begin">{inside}</w:fldChar></w:r><w:r><w:instrText xml:space="preserve">{says[:half]}</w:instrText></w:r>'
        f'<w:r><w:instrText xml:space="preserve">{says[half:]}</w:instrText></w:r><w:r><w:fldChar w:fldCharType="separate"/></w:r>'
        + run(shown)
        + '<w:r><w:fldChar w:fldCharType="end"/></w:r>'
    )


def table(rows: list[tuple], across=(72, 190, 330), top: float = 600.0, points: float = 10.0) -> list[tuple]:
    """The rows of a table, a line each, cell after cell, as most programs write them."""
    return [(x, top - 14 * n, points, cell) for n, row in enumerate(rows) for x, cell in zip(across, row) if cell]
