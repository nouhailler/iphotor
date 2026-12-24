"""Écrivain ODT (OpenDocument texte 1.3), avec la seule bibliothèque standard (zipfile + XML).

Structure : mimetype (non compressé, en premier), META-INF/manifest.xml, meta.xml, styles.xml,
content.xml, Pictures/. Page A4, marges 2 cm. Grilles de photos en tableaux sans bordure ; chaque
photo est un cadre « comme caractère » suivi de sa légende.
"""

from __future__ import annotations

import datetime as _dt
import os
import zipfile
from xml.sax.saxutils import escape

from .modele import (MARGIN_CM, PAGE_H_CM, PAGE_W_CM, TEXT_W_CM, Block, Document, Image, chunks,
                     photo_width_cm)

NS = ('xmlns:office="urn:oasis:names:tc:opendocument:xmlns:office:1.0" '
      'xmlns:style="urn:oasis:names:tc:opendocument:xmlns:style:1.0" '
      'xmlns:text="urn:oasis:names:tc:opendocument:xmlns:text:1.0" '
      'xmlns:table="urn:oasis:names:tc:opendocument:xmlns:table:1.0" '
      'xmlns:draw="urn:oasis:names:tc:opendocument:xmlns:drawing:1.0" '
      'xmlns:fo="urn:oasis:names:tc:opendocument:xmlns:xsl-fo-compatible:1.0" '
      'xmlns:xlink="http://www.w3.org/1999/xlink" '
      'xmlns:dc="http://purl.org/dc/elements/1.1/" '
      'xmlns:meta="urn:oasis:names:tc:opendocument:xmlns:meta:1.0" '
      'xmlns:svg="urn:oasis:names:tc:opendocument:xmlns:svg-compatible:1.0" '
      'xmlns:loext="urn:org:documentfoundation:names:experimental:office:xmlns:loext:1.0" '
      'office:version="1.3"')

FONT = "Liberation Sans"


def _t(s: str) -> str:
    """Texte échappé ; sauts de ligne → <text:line-break/>."""
    return "<text:line-break/>".join(escape(part) for part in (s or "").split("\n"))


def _styles(doc: Document) -> str:
    p = lambda name, disp, size, extra="", parent="Standard", bold=False, color=None, nxt=None, para="": (
        f'<style:style style:name="{name}" style:display-name="{disp}" style:family="paragraph" '
        f'style:parent-style-name="{parent}"' + (f' style:next-style-name="{nxt}"' if nxt else "") + ">"
        f'<style:paragraph-properties {para}/>'
        f'<style:text-properties fo:font-size="{size}pt"' + (' fo:font-weight="bold"' if bold else "")
        + (f' fo:color="{color}"' if color else "") + f" {extra}/></style:style>")
    return (
        '<?xml version="1.0" encoding="UTF-8"?>'
        f"<office:document-styles {NS}>"
        f'<office:font-face-decls><style:font-face style:name="{FONT}" svg:font-family="&apos;{FONT}&apos;" '
        'style:font-family-generic="swiss"/></office:font-face-decls>'
        "<office:styles>"
        '<style:default-style style:family="paragraph"><style:paragraph-properties fo:margin-bottom="0.2cm"/>'
        f'<style:text-properties style:font-name="{FONT}" fo:font-size="11pt" fo:language="fr" fo:country="FR" '
        f'fo:color="{doc.text_color}"/></style:default-style>'
        '<style:style style:name="Standard" style:family="paragraph" style:class="text"/>'
        + p("Title", "Title", 24, bold=True, para='fo:margin-bottom="0.15cm"')
        + p("Subtitle", "Subtitle", 13, color=doc.muted, para='fo:margin-bottom="0.5cm"')
        + p("Heading_20_1", "Heading 1", 18, bold=True, color=doc.accent, nxt="Text_20_body",
            para='fo:margin-top="0.2cm" fo:margin-bottom="0.1cm" fo:keep-with-next="always"')
        + p("Heading_20_2", "Heading 2", 13, bold=True, nxt="Text_20_body",
            para='fo:margin-top="0.4cm" fo:margin-bottom="0.15cm" fo:keep-with-next="always"')
        + p("Text_20_body", "Text body", 11, para='fo:margin-bottom="0.25cm" fo:line-height="130%"')
        + p("Note", "Note", 9.5, color=doc.muted)
        + p("Caption", "Caption", 9.5, para='fo:margin-top="0.1cm" fo:margin-bottom="0.3cm"')
        + p("Detail", "Detail", 8.5, color=doc.muted)
        + p("Footer", "Footer", 8.5, color=doc.muted)
        + p("Photo", "Photo", 11, para='fo:text-align="center" fo:margin-bottom="0cm"')
        + "</office:styles>"
        "<office:automatic-styles>"
        '<style:page-layout style:name="pm1"><style:page-layout-properties '
        f'fo:page-width="{PAGE_W_CM}cm" fo:page-height="{PAGE_H_CM}cm" style:print-orientation="portrait" '
        f'fo:margin-top="{MARGIN_CM}cm" fo:margin-bottom="{MARGIN_CM}cm" fo:margin-left="{MARGIN_CM}cm" '
        f'fo:margin-right="{MARGIN_CM}cm"/></style:page-layout>'
        "</office:automatic-styles>"
        '<office:master-styles><style:master-page style:name="Standard" style:page-layout-name="pm1"/>'
        "</office:master-styles></office:document-styles>")


class _Writer:
    def __init__(self, doc: Document):
        self.doc = doc
        self.pictures: dict = {}       # chemin préparé → nom dans Pictures/
        self.n_tables = 0
        self.widths: set = set()
        self.n_frames = 0

    def pic(self, img: Image) -> str:
        if img.path not in self.pictures:
            ext = os.path.splitext(img.path)[1].lower() or ".jpg"
            self.pictures[img.path] = f"Pictures/image{len(self.pictures) + 1:04d}{ext}"
        return self.pictures[img.path]

    def frame(self, img: Image, max_w: float, max_h: float = 12.0) -> str:
        w, h = img.size_cm(max_w, max_h)
        href = self.pic(img)
        self.n_frames += 1
        n = self.n_frames
        alt = f"<svg:title>{escape(img.alt or img.caption)}</svg:title>" if (img.alt or img.caption) else ""
        return (f'<text:p text:style-name="Photo"><draw:frame draw:style-name="fr1" draw:name="Image{n}" '
                f'text:anchor-type="as-char" svg:width="{w}cm" svg:height="{h}cm" draw:z-index="0">'
                f'<draw:image xlink:href="{href}" xlink:type="simple" xlink:show="embed" xlink:actuate="onLoad"/>'
                f"{alt}</draw:frame></text:p>")

    def caption(self, img: Image) -> str:
        out = ""
        if img.caption:
            out += f'<text:p text:style-name="Caption">{_t(img.caption)}</text:p>'
        if img.detail:
            out += f'<text:p text:style-name="Detail">{_t(img.detail)}</text:p>'
        return out

    def grid(self, images: list, per_row: int) -> str:
        n = max(1, min(4, per_row))
        w = photo_width_cm(n)
        self.widths.add(n)
        self.n_tables += 1
        rows = []
        for row in chunks(images, n):
            cells = "".join('<table:table-cell table:style-name="Cell" office:value-type="string">'
                            + self.frame(i, w - 0.2, 9.0 if n > 1 else 12.0) + self.caption(i) + "</table:table-cell>"
                            for i in row)
            cells += '<table:table-cell table:style-name="Cell"><text:p/></table:table-cell>' * (n - len(row))
            rows.append(f'<table:table-row table:style-name="Row">{cells}</table:table-row>')
        return (f'<table:table table:name="Photos{self.n_tables}" table:style-name="Tab">'
                f'<table:table-column table:style-name="Col{n}" table:number-columns-repeated="{n}"/>'
                + "".join(rows) + "</table:table>")

    def facts(self, rows: list) -> str:
        self.n_tables += 1
        body = "".join('<table:table-row><table:table-cell table:style-name="Cell" office:value-type="string">'
                       f'<text:p text:style-name="Note">{_t(k)}</text:p></table:table-cell>'
                       '<table:table-cell table:style-name="Cell" office:value-type="string">'
                       f'<text:p text:style-name="Text_20_body">{_t(v)}</text:p></table:table-cell></table:table-row>'
                       for k, v in rows)
        return (f'<table:table table:name="Faits{self.n_tables}" table:style-name="Tab">'
                '<table:table-column table:style-name="ColK"/><table:table-column table:style-name="ColV"/>'
                + body + "</table:table>")

    def block(self, b: Block) -> str:
        if b.kind == "heading":
            return f'<text:h text:style-name="Heading_20_2" text:outline-level="2">{_t(b.text)}</text:h>'
        if b.kind == "paragraph":
            return "".join(f'<text:p text:style-name="Text_20_body">{_t(par)}</text:p>'
                           for par in b.text.split("\n\n") if par.strip())
        if b.kind == "note":
            return f'<text:p text:style-name="Note">{_t(b.text)}</text:p>'
        if b.kind == "facts":
            return self.facts(b.rows)
        if b.kind == "image" and b.images:
            return self.frame(b.images[0], TEXT_W_CM, 13.0) + self.caption(b.images[0])
        if b.kind == "photos" and b.images:
            return self.grid(b.images, b.per_row)
        return ""

    def content(self) -> str:
        d = self.doc
        body = [f'<text:p text:style-name="Title">{_t(d.title)}</text:p>']
        if d.subtitle:
            body.append(f'<text:p text:style-name="Subtitle">{_t(d.subtitle)}</text:p>')
        if d.cover:
            body.append(self.frame(d.cover, TEXT_W_CM, 13.0))
        for i, s in enumerate(d.sections):
            style = "H1Break" if (s.page_break and i > 0) or (i == 0 and s.page_break and d.cover) else "Heading_20_1"
            body.append(f'<text:h text:style-name="{style}" text:outline-level="1">{_t(s.title)}</text:h>')
            if s.subtitle:
                body.append(f'<text:p text:style-name="Subtitle">{_t(s.subtitle)}</text:p>')
            body += [self.block(b) for b in s.blocks]
        if d.footer:
            body.append(f'<text:p text:style-name="Footer">{_t(d.footer)}</text:p>')
        cols = "".join(f'<style:style style:name="Col{n}" style:family="table-column">'
                       f'<style:table-column-properties style:column-width="{TEXT_W_CM / n:.2f}cm"/></style:style>'
                       for n in sorted(self.widths | {1}))
        auto = ('<office:automatic-styles>'
                '<style:style style:name="H1Break" style:family="paragraph" style:parent-style-name="Heading_20_1">'
                '<style:paragraph-properties fo:break-before="page"/></style:style>'
                '<style:style style:name="Tab" style:family="table"><style:table-properties '
                f'style:width="{TEXT_W_CM}cm" table:align="center" fo:margin-bottom="0.3cm"/></style:style>'
                + cols +
                '<style:style style:name="ColK" style:family="table-column">'
                '<style:table-column-properties style:column-width="5cm"/></style:style>'
                '<style:style style:name="ColV" style:family="table-column">'
                f'<style:table-column-properties style:column-width="{TEXT_W_CM - 5}cm"/></style:style>'
                '<style:style style:name="Row" style:family="table-row"><style:table-row-properties '
                'fo:keep-together="always"/></style:style>'
                '<style:style style:name="Cell" style:family="table-cell"><style:table-cell-properties '
                'fo:padding="0.1cm" fo:border="none" style:vertical-align="top"/></style:style>'
                '<style:style style:name="fr1" style:family="graphic"><style:graphic-properties '
                'style:vertical-pos="top" style:vertical-rel="baseline" style:horizontal-pos="center" '
                'style:horizontal-rel="paragraph" fo:border="none" style:wrap="none"/></style:style>'
                "</office:automatic-styles>")
        return ('<?xml version="1.0" encoding="UTF-8"?>'
                f"<office:document-content {NS}>{auto}<office:body><office:text>"
                + "".join(body) + "</office:text></office:body></office:document-content>")


def write(doc: Document, path: str) -> str:
    w = _Writer(doc)
    content = w.content()             # remplit w.pictures
    now = _dt.datetime.now().strftime("%Y-%m-%dT%H:%M:%S")
    meta = ('<?xml version="1.0" encoding="UTF-8"?>'
            f"<office:document-meta {NS}><office:meta><meta:generator>{escape(doc.author)}</meta:generator>"
            f"<dc:title>{escape(doc.title)}</dc:title><dc:language>{doc.lang}</dc:language>"
            f"<meta:creation-date>{now}</meta:creation-date></office:meta></office:document-meta>")
    pics = "".join(f'<manifest:file-entry manifest:full-path="{name}" '
                   f'manifest:media-type="{"image/png" if name.endswith(".png") else "image/jpeg"}"/>'
                   for name in w.pictures.values())
    manifest = ('<?xml version="1.0" encoding="UTF-8"?>'
                '<manifest:manifest xmlns:manifest="urn:oasis:names:tc:opendocument:xmlns:manifest:1.0" '
                'manifest:version="1.3">'
                '<manifest:file-entry manifest:full-path="/" manifest:version="1.3" '
                'manifest:media-type="application/vnd.oasis.opendocument.text"/>'
                '<manifest:file-entry manifest:full-path="content.xml" manifest:media-type="text/xml"/>'
                '<manifest:file-entry manifest:full-path="styles.xml" manifest:media-type="text/xml"/>'
                '<manifest:file-entry manifest:full-path="meta.xml" manifest:media-type="text/xml"/>'
                + pics + "</manifest:manifest>")
    tmp = path + ".part"
    with zipfile.ZipFile(tmp, "w") as z:
        z.writestr(zipfile.ZipInfo("mimetype"), "application/vnd.oasis.opendocument.text",
                   compress_type=zipfile.ZIP_STORED)
        z.writestr("META-INF/manifest.xml", manifest, compress_type=zipfile.ZIP_DEFLATED)
        z.writestr("meta.xml", meta, compress_type=zipfile.ZIP_DEFLATED)
        z.writestr("styles.xml", _styles(doc), compress_type=zipfile.ZIP_DEFLATED)
        z.writestr("content.xml", content, compress_type=zipfile.ZIP_DEFLATED)
        for src, name in w.pictures.items():
            z.write(src, name, compress_type=zipfile.ZIP_STORED)      # JPEG déjà compressés
    os.replace(tmp, path)
    return path

