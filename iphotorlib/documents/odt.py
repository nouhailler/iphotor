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

from .modele import MARGIN_CM, PHOTO_SIDE_CM, PHOTO_TOP_CM, Block, Document, Image, chunks, photo_width_cm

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
    has_footer = bool(doc.page_footer or doc.page_numbers)
    footer = _t(doc.page_footer)
    if doc.page_numbers:
        footer += (" — " if footer else "") + '<text:page-number text:select-page="current">1</text:page-number>'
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
        + p("Note", "Note", 9.5, color=doc.muted, para='fo:keep-with-next="always"')
        + p("Caption", "Caption", 9.5, para='fo:margin-top="0.1cm" fo:margin-bottom="0.3cm"')
        + p("Detail", "Detail", 8.5, color=doc.muted)
        + p("Footer", "Footer", 8.5, color=doc.muted)
        + p("Photo", "Photo", 11, para='fo:text-align="center" fo:margin-bottom="0cm" fo:keep-with-next="always"')
        + p("Caption_20_title", "Caption title", 10, bold=True, para='fo:margin-top="0.1cm" fo:margin-bottom="0cm"')
        + p("Page_20_footer", "Page footer", 8.5, color=doc.muted, para='fo:text-align="center"')
        + "</office:styles>"
        "<office:automatic-styles>"
        '<style:page-layout style:name="pm1"><style:page-layout-properties '
        f'fo:page-width="{doc.page_w}cm" fo:page-height="{doc.page_h}cm" '
        f'style:print-orientation="{"landscape" if doc.landscape else "portrait"}" '
        f'fo:margin-top="{MARGIN_CM}cm" fo:margin-bottom="{MARGIN_CM - (0.9 if has_footer else 0)}cm" '
        f'fo:margin-left="{MARGIN_CM}cm" fo:margin-right="{MARGIN_CM}cm"/>'
        + ('<style:footer-style><style:header-footer-properties fo:min-height="0.5cm" fo:margin-top="0.4cm"/>'
           "</style:footer-style>" if has_footer else "")
        + "</style:page-layout>"
        # V4 : pages « une photo par page » : marges réduites, même pied de page
        '<style:page-layout style:name="pm2"><style:page-layout-properties '
        f'fo:page-width="{doc.page_w}cm" fo:page-height="{doc.page_h}cm" '
        f'style:print-orientation="{"landscape" if doc.landscape else "portrait"}" '
        f'fo:margin-top="{PHOTO_TOP_CM}cm" fo:margin-bottom="{round(PHOTO_TOP_CM - (0.9 if has_footer else 0), 2)}cm" '
        f'fo:margin-left="{PHOTO_SIDE_CM}cm" fo:margin-right="{PHOTO_SIDE_CM}cm"/>'
        + ('<style:footer-style><style:header-footer-properties fo:min-height="0.5cm" fo:margin-top="0.4cm"/>'
           "</style:footer-style>" if has_footer else "")
        + "</style:page-layout></office:automatic-styles><office:master-styles>"
        + "".join(f'<style:master-page style:name="{name}" style:page-layout-name="{layout}">'
                  + (f'<style:footer><text:p text:style-name="Page_20_footer">{footer}</text:p></style:footer>'
                     if has_footer else "") + "</style:master-page>"
                  for name, layout in (("Standard", "pm1"), ("Photo", "pm2")))
        + "</office:master-styles></office:document-styles>")


class _Writer:
    def __init__(self, doc: Document):
        self.doc = doc
        self.pictures: dict = {}       # chemin préparé → nom dans Pictures/
        self.n_tables = 0
        self.widths: set = set()
        self.n_frames = 0
        self.tw = doc.text_w
        self.sheets = False
        self.spacers: list = []        # V4 : styles des espaces au-dessus des photos seules sur leur page

    def pic(self, img: Image) -> str:
        if img.path not in self.pictures:
            ext = os.path.splitext(img.path)[1].lower() or ".jpg"
            self.pictures[img.path] = f"Pictures/image{len(self.pictures) + 1:04d}{ext}"
        return self.pictures[img.path]

    def frame(self, img: Image, max_w: float, max_h: float = 12.0, pstyle: str = "Photo") -> str:
        w, h = img.size_cm(max_w, max_h)
        href = self.pic(img)
        self.n_frames += 1
        n = self.n_frames
        alt = f"<svg:title>{escape(img.alt or img.caption)}</svg:title>" if (img.alt or img.caption) else ""
        return (f'<text:p text:style-name="{pstyle}"><draw:frame draw:style-name="fr1" draw:name="Image{n}" '
                f'text:anchor-type="as-char" svg:width="{w}cm" svg:height="{h}cm" draw:z-index="0">'
                f'<draw:image xlink:href="{href}" xlink:type="simple" xlink:show="embed" xlink:actuate="onLoad"/>'
                f"{alt}</draw:frame></text:p>")

    def caption(self, img: Image) -> str:
        out = ""
        if img.title:
            out += f'<text:p text:style-name="Caption_20_title">{_t(img.title)}</text:p>'
        if img.caption:
            out += f'<text:p text:style-name="Caption">{_t(img.caption)}</text:p>'
        if img.detail:
            out += f'<text:p text:style-name="Detail">{_t(img.detail)}</text:p>'
        return out

    def editorial(self, img: Image, w: float, h: float) -> str:
        out = f'<text:h text:style-name="Heading_20_2" text:outline-level="2">{_t(img.title)}</text:h>' if img.title else ""
        out += self.frame(img, w, h)
        if img.caption:
            out += "".join(f'<text:p text:style-name="Text_20_body">{_t(par)}</text:p>'
                           for par in img.caption.split("\n\n") if par.strip())
        if img.detail:
            out += f'<text:p text:style-name="Detail">{_t(img.detail)}</text:p>'
        return out

    def one_per_page(self, images: list) -> str:
        """V4 : une photo par page, à la plus grande taille que permet la page (légende comprise)."""
        d = self.doc
        h = d.page_photo_h()
        out = []
        for i in images:
            _w, ph = i.size_cm(d.photo_page_w, h)
            self.spacers.append(d.photo_top_space(i, ph))
            # paragraphe vide de hauteur fixe, sur une nouvelle page de style « Photo » : centre la photo
            out.append(f'<text:p text:style-name="Sp{len(self.spacers)}"/>')
            out.append(self.frame(i, d.photo_page_w, h) + self.caption(i))
        return "".join(out)

    def grid(self, images: list, per_row: int, max_h: float = 0.0, style: str = "") -> str:
        if style == "page":
            return self.one_per_page(images)
        n = max(1, min(4, per_row))
        w = photo_width_cm(n, self.tw)
        h = self.doc.photo_h(n, max_h)
        self.widths.add(n)
        self.n_tables += 1
        rows = []
        for row in chunks(images, n):
            cells = "".join('<table:table-cell table:style-name="Cell" office:value-type="string">'
                            + (self.editorial(i, w - 0.2, h) if style == "editorial"
                               else self.frame(i, w - 0.2, h) + self.caption(i)) + "</table:table-cell>"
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

    def sheet(self, images: list, max_h: float = 0.0) -> str:
        """Fiches : la photo à gauche, ses informations à droite (une ligne de tableau par photo)."""
        self.sheets = True
        self.n_tables += 1
        pw = round(self.tw * 0.58, 2)
        h = min(max_h or 9.0, self.doc.text_h - 3.0)
        rows = []
        for i in images:
            lines = "".join(f'<text:p text:style-name="Text_20_body"><text:span text:style-name="Lbl">{_t(k)}'
                            f"</text:span><text:line-break/>{_t(v)}</text:p>" for k, v in i.facts)
            head = (f'<text:p text:style-name="Caption_20_title">{_t(i.title)}</text:p>' if i.title else "") + \
                   (f'<text:p text:style-name="Caption">{_t(i.caption)}</text:p>' if i.caption else "")
            rows.append('<table:table-row table:style-name="Row">'
                        '<table:table-cell table:style-name="Cell" office:value-type="string">'
                        + self.frame(i, pw - 0.3, h) + "</table:table-cell>"
                        '<table:table-cell table:style-name="Cell" office:value-type="string">'
                        + (head + lines or "<text:p/>") + "</table:table-cell></table:table-row>")
        return (f'<table:table table:name="Fiches{self.n_tables}" table:style-name="Tab">'
                '<table:table-column table:style-name="ColP"/><table:table-column table:style-name="ColF"/>'
                + "".join(rows) + "</table:table>")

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
            return self.frame(b.images[0], self.tw, min(b.max_h or 13.0, self.doc.text_h - 3.0)) + \
                self.caption(b.images[0])
        if b.kind == "photos" and b.images:
            return self.grid(b.images, b.per_row, b.max_h, b.style)
        if b.kind == "sheet" and b.images:
            return self.sheet(b.images, b.max_h)
        return ""

    def content(self) -> str:
        d = self.doc
        body = [f'<text:p text:style-name="Title">{_t(d.title)}</text:p>']
        if d.subtitle:
            body.append(f'<text:p text:style-name="Subtitle">{_t(d.subtitle)}</text:p>')
        if d.cover:
            body.append(self.frame(d.cover, self.tw, min(13.0, d.text_h - 5.0)))
            body.append('<text:p text:style-name="Text_20_body"/>')
        if d.intro:
            body += [f'<text:p text:style-name="Text_20_body">{_t(par)}</text:p>'
                     for par in d.intro.split("\n\n") if par.strip()]
        for i, s in enumerate(d.sections):
            brk = (s.page_break and i > 0) or (i == 0 and s.page_break and d.cover)
            if s.title:
                style = "H1Break" if brk else "Heading_20_1"
                body.append(f'<text:h text:style-name="{style}" text:outline-level="1">{_t(s.title)}</text:h>')
            elif brk:
                body.append('<text:p text:style-name="PBreak"/>')
            if s.subtitle:
                body.append(f'<text:p text:style-name="Subtitle">{_t(s.subtitle)}</text:p>')
            body += [self.block(b) for b in s.blocks]
        if d.footer:
            body.append(f'<text:p text:style-name="Footer">{_t(d.footer)}</text:p>')
        cols = "".join(f'<style:style style:name="Col{n}" style:family="table-column">'
                       f'<style:table-column-properties style:column-width="{self.tw / n:.2f}cm"/></style:style>'
                       for n in sorted(self.widths | {1}))
        pw = round(self.tw * 0.58, 2)
        cols += ('<style:style style:name="ColP" style:family="table-column"><style:table-column-properties '
                 f'style:column-width="{pw}cm"/></style:style><style:style style:name="ColF" style:family="table-column">'
                 f'<style:table-column-properties style:column-width="{round(self.tw - pw, 2)}cm"/></style:style>'
                 '<style:style style:name="Lbl" style:family="text"><style:text-properties '
                 f'fo:color="{d.muted}" fo:font-size="8.5pt"/></style:style>')
        auto = ('<office:automatic-styles>'
                '<style:style style:name="H1Break" style:family="paragraph" style:parent-style-name="Heading_20_1" '
                'style:master-page-name="Standard">'
                '<style:paragraph-properties fo:break-before="page"/></style:style>'
                '<style:style style:name="PBreak" style:family="paragraph" style:parent-style-name="Standard" '
                'style:master-page-name="Standard">'
                '<style:paragraph-properties fo:break-before="page" fo:margin-bottom="0cm"/>'
                '<style:text-properties fo:font-size="2pt"/></style:style>'
                + "".join(f'<style:style style:name="Sp{k}" style:family="paragraph" style:parent-style-name="Standard" '
                          'style:master-page-name="Photo"><style:paragraph-properties fo:break-before="page" '
                          f'fo:margin-top="0cm" fo:margin-bottom="0cm" fo:line-height="{h}cm" '
                          'fo:keep-with-next="always"/><style:text-properties fo:font-size="2pt"/></style:style>'
                          for k, h in enumerate(self.spacers, start=1)) +
                '<style:style style:name="Tab" style:family="table"><style:table-properties '
                f'style:width="{self.tw}cm" table:align="center" fo:margin-bottom="0.3cm"/></style:style>'
                + cols +
                '<style:style style:name="ColK" style:family="table-column">'
                '<style:table-column-properties style:column-width="5cm"/></style:style>'
                '<style:style style:name="ColV" style:family="table-column">'
                f'<style:table-column-properties style:column-width="{round(self.tw - 5, 2)}cm"/></style:style>'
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

