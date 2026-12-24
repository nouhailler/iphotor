"""Écrivain DOCX (Office Open XML, WordprocessingML), avec la seule bibliothèque standard.

Parties : [Content_Types].xml, _rels/.rels, docProps/core.xml et app.xml, word/document.xml,
word/styles.xml, word/_rels/document.xml.rels, word/media/. Page A4, marges 2 cm. Images en ligne
(DrawingML), grilles de photos en tableaux sans bordure.
"""

from __future__ import annotations

import datetime as _dt
import os
import zipfile
from xml.sax.saxutils import escape

from .modele import MARGIN_CM, PAGE_H_CM, PAGE_W_CM, TEXT_W_CM, Block, Document, Image, chunks, photo_width_cm

W_NS = ('xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main" '
        'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" '
        'xmlns:wp="http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing" '
        'xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
        'xmlns:pic="http://schemas.openxmlformats.org/drawingml/2006/picture"')
EMU_CM = 360000
TWIP_CM = 566.929
FONT = "Liberation Sans"


def _tw(cm: float) -> int:
    return int(round(cm * TWIP_CM))


def _color(c: str) -> str:
    return c.lstrip("#").upper()


def _run(text: str, rpr: str = "") -> str:
    parts = (text or "").split("\n")
    out = []
    for i, part in enumerate(parts):
        if i:
            out.append("<w:br/>")
        out.append(f'<w:t xml:space="preserve">{escape(part)}</w:t>')
    return f"<w:r>{rpr}{''.join(out)}</w:r>"


def _p(text: str, style: str = "", extra_ppr: str = "") -> str:
    pstyle = '<w:pStyle w:val="%s"/>' % style if style else ""
    ppr = f"<w:pPr>{pstyle}{extra_ppr}</w:pPr>" if (style or extra_ppr) else ""
    return f"<w:p>{ppr}{_run(text)}</w:p>"


class _Writer:
    def __init__(self, doc: Document):
        self.doc = doc
        self.media: dict = {}       # chemin préparé → (rId, nom)
        self.n_pic = 0

    def rel(self, img: Image) -> str:
        if img.path not in self.media:
            ext = os.path.splitext(img.path)[1].lower() or ".jpg"
            n = len(self.media) + 1
            self.media[img.path] = (f"rIdImg{n}", f"image{n:04d}{ext}")
        return self.media[img.path][0]

    def picture(self, img: Image, max_w: float, max_h: float = 12.0, center: bool = True) -> str:
        w, h = img.size_cm(max_w, max_h)
        cx, cy = int(w * EMU_CM), int(h * EMU_CM)
        rid = self.rel(img)
        self.n_pic += 1
        n = self.n_pic
        descr = escape(img.alt or img.caption or "", {'"': "&quot;"})
        drawing = (
            '<w:r><w:drawing><wp:inline distT="0" distB="0" distL="0" distR="0">'
            f'<wp:extent cx="{cx}" cy="{cy}"/><wp:effectExtent l="0" t="0" r="0" b="0"/>'
            f'<wp:docPr id="{n}" name="Image {n}" descr="{descr}"/>'
            '<wp:cNvGraphicFramePr><a:graphicFrameLocks noChangeAspect="1"/></wp:cNvGraphicFramePr>'
            '<a:graphic><a:graphicData uri="http://schemas.openxmlformats.org/drawingml/2006/picture">'
            f'<pic:pic><pic:nvPicPr><pic:cNvPr id="{n}" name="image{n}"/><pic:cNvPicPr/></pic:nvPicPr>'
            f'<pic:blipFill><a:blip r:embed="{rid}"/><a:stretch><a:fillRect/></a:stretch></pic:blipFill>'
            f'<pic:spPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="{cx}" cy="{cy}"/></a:xfrm>'
            '<a:prstGeom prst="rect"><a:avLst/></a:prstGeom></pic:spPr></pic:pic>'
            "</a:graphicData></a:graphic></wp:inline></w:drawing></w:r>")
        jc = '<w:jc w:val="center"/>' if center else ""
        return f'<w:p><w:pPr><w:pStyle w:val="Photo"/>{jc}</w:pPr>{drawing}</w:p>'

    def caption(self, img: Image) -> str:
        out = ""
        if img.caption:
            out += _p(img.caption, "Caption")
        if img.detail:
            out += _p(img.detail, "Detail")
        return out

    @staticmethod
    def _table(cols_cm: list, rows_xml: list) -> str:
        grid = "".join(f'<w:gridCol w:w="{_tw(c)}"/>' for c in cols_cm)
        borders = "".join(f'<w:{b} w:val="nil"/>' for b in ("top", "left", "bottom", "right", "insideH", "insideV"))
        return ('<w:tbl><w:tblPr><w:tblW w:w="0" w:type="auto"/><w:jc w:val="center"/>'
                f'<w:tblBorders>{borders}</w:tblBorders><w:tblLayout w:type="fixed"/>'
                '<w:tblCellMar><w:left w:w="57" w:type="dxa"/><w:right w:w="57" w:type="dxa"/></w:tblCellMar>'
                f"</w:tblPr><w:tblGrid>{grid}</w:tblGrid>" + "".join(rows_xml) + "</w:tbl>"
                + '<w:p><w:pPr><w:spacing w:after="60"/></w:pPr></w:p>')

    @staticmethod
    def _cell(width_cm: float, inner: str) -> str:
        return (f'<w:tc><w:tcPr><w:tcW w:w="{_tw(width_cm)}" w:type="dxa"/></w:tcPr>'
                + (inner or "<w:p/>") + "</w:tc>")

    def grid(self, images: list, per_row: int) -> str:
        n = max(1, min(4, per_row))
        w = photo_width_cm(n)
        col = TEXT_W_CM / n
        rows = []
        for row in chunks(images, n):
            cells = [self._cell(col, self.picture(i, w - 0.3, 9.0 if n > 1 else 12.0) + self.caption(i)) for i in row]
            cells += [self._cell(col, "") for _ in range(n - len(row))]
            rows.append('<w:tr><w:trPr><w:cantSplit/></w:trPr>' + "".join(cells) + "</w:tr>")
        return self._table([col] * n, rows)

    def facts(self, rows: list) -> str:
        body = ["<w:tr>" + self._cell(5.0, _p(k, "Note")) + self._cell(TEXT_W_CM - 5.0, _p(v)) + "</w:tr>"
                for k, v in rows]
        return self._table([5.0, TEXT_W_CM - 5.0], body)

    def block(self, b: Block) -> str:
        if b.kind == "heading":
            return _p(b.text, "Heading2")
        if b.kind == "paragraph":
            return "".join(_p(par, "BodyText") for par in b.text.split("\n\n") if par.strip())
        if b.kind == "note":
            return _p(b.text, "Note")
        if b.kind == "facts":
            return self.facts(b.rows)
        if b.kind == "image" and b.images:
            return self.picture(b.images[0], TEXT_W_CM, 13.0) + self.caption(b.images[0])
        if b.kind == "photos" and b.images:
            return self.grid(b.images, b.per_row)
        return ""

    def document(self) -> str:
        d = self.doc
        body = [_p(d.title, "Title")]
        if d.subtitle:
            body.append(_p(d.subtitle, "Subtitle"))
        if d.cover:
            body.append(self.picture(d.cover, TEXT_W_CM, 13.0))
        for i, s in enumerate(d.sections):
            brk = (s.page_break and i > 0) or (i == 0 and s.page_break and d.cover is not None)
            body.append(_p(s.title, "Heading1", "<w:pageBreakBefore/>" if brk else ""))
            if s.subtitle:
                body.append(_p(s.subtitle, "Subtitle"))
            body += [self.block(b) for b in s.blocks]
        if d.footer:
            body.append(_p(d.footer, "Footer"))
        m = _tw(MARGIN_CM)
        sect = (f'<w:sectPr><w:pgSz w:w="{_tw(PAGE_W_CM)}" w:h="{_tw(PAGE_H_CM)}"/>'
                f'<w:pgMar w:top="{m}" w:right="{m}" w:bottom="{m}" w:left="{m}" w:header="709" w:footer="709" '
                'w:gutter="0"/></w:sectPr>')
        return ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                f"<w:document {W_NS}><w:body>" + "".join(body) + sect + "</w:body></w:document>")


def _styles(doc: Document) -> str:
    def st(sid, name, size, bold=False, color=None, before=0, after=120, keep=False, align=None, based="Normal"):
        ppr = f'<w:spacing w:before="{before}" w:after="{after}"/>' + ("<w:keepNext/>" if keep else "") + \
              (f'<w:jc w:val="{align}"/>' if align else "")
        rpr = ("<w:b/>" if bold else "") + (f'<w:color w:val="{_color(color)}"/>' if color else "") + \
              f'<w:sz w:val="{int(size * 2)}"/><w:szCs w:val="{int(size * 2)}"/>'
        return (f'<w:style w:type="paragraph" w:styleId="{sid}"><w:name w:val="{name}"/>'
                f'<w:basedOn w:val="{based}"/><w:qFormat/><w:pPr>{ppr}</w:pPr><w:rPr>{rpr}</w:rPr></w:style>')
    return ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<w:styles xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
            '<w:docDefaults><w:rPrDefault><w:rPr>'
            f'<w:rFonts w:ascii="{FONT}" w:hAnsi="{FONT}" w:cs="{FONT}" w:eastAsia="{FONT}"/>'
            f'<w:sz w:val="22"/><w:szCs w:val="22"/><w:color w:val="{_color(doc.text_color)}"/>'
            '<w:lang w:val="fr-FR"/></w:rPr></w:rPrDefault>'
            '<w:pPrDefault><w:pPr><w:spacing w:after="120" w:line="276" w:lineRule="auto"/></w:pPr></w:pPrDefault>'
            "</w:docDefaults>"
            '<w:style w:type="paragraph" w:default="1" w:styleId="Normal"><w:name w:val="Normal"/><w:qFormat/></w:style>'
            + st("Title", "Title", 24, bold=True, after=60)
            + st("Subtitle", "Subtitle", 13, color=doc.muted, after=240)
            + st("Heading1", "heading 1", 18, bold=True, color=doc.accent, before=120, after=60, keep=True)
            + st("Heading2", "heading 2", 13, bold=True, before=200, after=80, keep=True)
            + st("BodyText", "Body Text", 11, after=140)
            + st("Note", "Note", 9.5, color=doc.muted, after=60)
            + st("Caption", "caption", 9.5, before=40, after=20)
            + st("Detail", "Detail", 8.5, color=doc.muted, after=160)
            + st("Footer", "Footer", 8.5, color=doc.muted, before=400)
            + st("Photo", "Photo", 11, after=0, align="center")
            + '<w:style w:type="table" w:default="1" w:styleId="TableNormal"><w:name w:val="Normal Table"/>'
            '<w:tblPr><w:tblInd w:w="0" w:type="dxa"/><w:tblCellMar><w:top w:w="0" w:type="dxa"/>'
            '<w:left w:w="108" w:type="dxa"/><w:bottom w:w="0" w:type="dxa"/><w:right w:w="108" w:type="dxa"/>'
            "</w:tblCellMar></w:tblPr></w:style></w:styles>")


def write(doc: Document, path: str) -> str:
    w = _Writer(doc)
    document = w.document()          # remplit w.media
    rels_doc = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                '<Relationship Id="rIdStyles" Type="http://schemas.openxmlformats.org/officeDocument/2006/'
                'relationships/styles" Target="styles.xml"/>'
                + "".join(f'<Relationship Id="{rid}" Type="http://schemas.openxmlformats.org/officeDocument/2006/'
                          f'relationships/image" Target="media/{name}"/>' for rid, name in w.media.values())
                + "</Relationships>")
    rels = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/'
            'officeDocument" Target="word/document.xml"/>'
            '<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/package/2006/relationships/metadata/'
            'core-properties" Target="docProps/core.xml"/>'
            '<Relationship Id="rId3" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/'
            'extended-properties" Target="docProps/app.xml"/></Relationships>')
    types = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
             '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
             '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
             '<Default Extension="xml" ContentType="application/xml"/>'
             '<Default Extension="jpg" ContentType="image/jpeg"/>'
             '<Default Extension="jpeg" ContentType="image/jpeg"/>'
             '<Default Extension="png" ContentType="image/png"/>'
             '<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.'
             'wordprocessingml.document.main+xml"/>'
             '<Override PartName="/word/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.'
             'wordprocessingml.styles+xml"/>'
             '<Override PartName="/docProps/core.xml" ContentType="application/vnd.openxmlformats-package.'
             'core-properties+xml"/>'
             '<Override PartName="/docProps/app.xml" ContentType="application/vnd.openxmlformats-officedocument.'
             'extended-properties+xml"/></Types>')
    now = _dt.datetime.now(_dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    core = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<cp:coreProperties xmlns:cp="http://schemas.openxmlformats.org/package/2006/metadata/core-properties" '
            'xmlns:dc="http://purl.org/dc/elements/1.1/" xmlns:dcterms="http://purl.org/dc/terms/" '
            'xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">'
            f"<dc:title>{escape(doc.title)}</dc:title><dc:creator>{escape(doc.author)}</dc:creator>"
            f"<dc:language>{doc.lang}</dc:language>"
            f'<dcterms:created xsi:type="dcterms:W3CDTF">{now}</dcterms:created></cp:coreProperties>')
    app = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
           '<Properties xmlns="http://schemas.openxmlformats.org/officeDocument/2006/extended-properties">'
           f"<Application>{escape(doc.author)}</Application></Properties>")
    tmp = path + ".part"
    with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", types)
        z.writestr("_rels/.rels", rels)
        z.writestr("docProps/core.xml", core)
        z.writestr("docProps/app.xml", app)
        z.writestr("word/document.xml", document)
        z.writestr("word/styles.xml", _styles(doc))
        z.writestr("word/_rels/document.xml.rels", rels_doc)
        for src, (_rid, name) in w.media.items():
            z.write(src, f"word/media/{name}", compress_type=zipfile.ZIP_STORED)
    os.replace(tmp, path)
    return path
