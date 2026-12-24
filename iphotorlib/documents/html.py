"""Écrivain HTML : un dossier contenant index.html et images/, sans aucune ressource distante
(ni police, ni script, ni feuille de style en ligne) ; imprimable (styles d'impression A4)."""

from __future__ import annotations

import os
import shutil
from xml.sax.saxutils import escape

from .modele import Block, Document, Image


def _e(s: str) -> str:
    return escape(s or "").replace("\n", "<br>")


CSS = """
:root { --accent: %(accent)s; --text: %(text)s; --muted: %(muted)s; }
* { box-sizing: border-box; }
body { margin: 0; background: #f4f5f7; color: var(--text);
       font: 16px/1.55 "Segoe UI", "Helvetica Neue", Arial, "Liberation Sans", sans-serif; }
main { max-width: 980px; margin: 0 auto; padding: 48px 40px 64px; background: #fff; }
header.doc { border-bottom: 4px solid var(--accent); padding-bottom: 20px; margin-bottom: 28px; }
h1 { font-size: 2.1em; margin: 0 0 6px; line-height: 1.2; }
.subtitle { color: var(--muted); font-size: 1.1em; margin: 0; }
section { margin-top: 44px; }
section > h2 { font-size: 1.55em; margin: 0 0 4px; color: var(--accent); }
section > .subtitle { margin-bottom: 18px; }
h3 { font-size: 1.15em; margin: 24px 0 8px; }
p { margin: 0 0 12px; }
.note { color: var(--muted); font-size: .92em; }
.intro { font-size: 1.08em; margin: 0 0 8px; }
.edito { margin: 0 0 40px; break-inside: avoid; }
.edito img { display: block; border-radius: 8px; height: auto; max-width: 100%%; }
.edito p { margin-top: 12px; }
.facts { border-collapse: collapse; margin: 8px 0 18px; }
.facts td { padding: 4px 18px 4px 0; vertical-align: top; }
.facts td:first-child { color: var(--muted); }
.grid { display: grid; gap: 14px; margin: 12px 0 20px; }
figure { margin: 0; break-inside: avoid; }
figure img { width: 100%%; height: auto; display: block; border-radius: 6px; background: #eee; }
figcaption { font-size: .92em; margin-top: 6px; }
figcaption .detail { display: block; color: var(--muted); font-size: .9em; }
figcaption strong { display: block; }
.grid figure img { object-fit: contain; }
.sheet { display: grid; grid-template-columns: 58%% 1fr; gap: 22px; margin: 0 0 26px; break-inside: avoid; align-items: start; }
.sheet dl { margin: 0; font-size: .95em; }
.sheet dt { color: var(--muted); font-size: .85em; }
.sheet dd { margin: 0 0 8px; }
.pagefoot { color: var(--muted); font-size: .85em; text-align: center; margin-top: 28px; }
.wide img { border-radius: 8px; }
footer { margin-top: 48px; padding-top: 14px; border-top: 1px solid #e3e6eb; color: var(--muted); font-size: .85em; }
@media (max-width: 700px) { main { padding: 24px 16px; } .grid, .sheet { grid-template-columns: 1fr !important; } }
@media print {
  body { background: #fff; } main { max-width: none; padding: 0; }
  section { break-before: page; } section:first-of-type { break-before: auto; }
  .onepage figure { page: photo; break-before: page; height: 26.5cm; display: flex; flex-direction: column;
                    justify-content: center; align-items: center; }
  .onepage img { max-height: 23.5cm !important; width: auto; max-width: 100%%; }
  @page photo { margin: 1.5cm 1cm; }
  @page { size: A4 %(orient)s; margin: 2cm; %(pagenum)s }
}
"""


def _figure(img: Image, folder: str, names: dict, max_h: float = 0.0) -> str:
    name = names[img.path]
    cap = ""
    if img.title or img.caption or img.detail:
        cap = "<figcaption>" + (f"<strong>{_e(img.title)}</strong>" if img.title else "") + _e(img.caption)
        if img.detail:
            cap += f'<span class="detail">{_e(img.detail)}</span>'
        cap += "</figcaption>"
    alt = escape(img.alt or img.caption or "", {'"': "&quot;"})
    style = f' style="max-height: {max_h:.1f}cm"' if max_h else ""
    return (f'<figure><img src="images/{name}" alt="{alt}" width="{img.width}" height="{img.height}" '
            f'loading="lazy"{style}>{cap}</figure>')


def _editorial(img: Image, folder: str, names: dict, max_h: float) -> str:
    name = names[img.path]
    alt = escape(img.alt or img.title or img.caption or "", {'"': "&quot;"})
    style = f' style="max-height: {max_h:.1f}cm; width: auto; max-width: 100%; margin: 0 auto"' if max_h else ""
    out = '<article class="edito">' + (f"<h3>{_e(img.title)}</h3>" if img.title else "")
    out += f'<img src="images/{name}" alt="{alt}" width="{img.width}" height="{img.height}" loading="lazy"{style}>'
    out += "".join(f"<p>{_e(par)}</p>" for par in img.caption.split("\n\n") if par.strip())
    if img.detail:
        out += f'<p class="note">{_e(img.detail)}</p>'
    return out + "</article>"


def _sheet(img: Image, folder: str, names: dict, max_h: float) -> str:
    name = names[img.path]
    alt = escape(img.alt or img.title or img.caption or "", {'"': "&quot;"})
    style = f' style="max-height: {max_h:.1f}cm"' if max_h else ""
    head = (f"<p><strong>{_e(img.title)}</strong></p>" if img.title else "") + \
           (f"<p>{_e(img.caption)}</p>" if img.caption else "")
    facts = "".join(f"<dt>{_e(k)}</dt><dd>{_e(v)}</dd>" for k, v in img.facts)
    return (f'<div class="sheet"><figure><img src="images/{name}" alt="{alt}" width="{img.width}" '
            f'height="{img.height}" loading="lazy"{style}></figure><div>{head}<dl>{facts}</dl></div></div>')


def _block(b: Block, folder: str, names: dict) -> str:
    if b.kind == "heading":
        return f"<h3>{_e(b.text)}</h3>"
    if b.kind == "paragraph":
        return "".join(f"<p>{_e(par)}</p>" for par in b.text.split("\n\n") if par.strip())
    if b.kind == "note":
        return f'<p class="note">{_e(b.text)}</p>'
    if b.kind == "facts":
        rows = "".join(f"<tr><td>{_e(k)}</td><td>{_e(v)}</td></tr>" for k, v in b.rows)
        return f'<table class="facts">{rows}</table>'
    if b.kind == "image" and b.images:
        return f'<div class="wide">{_figure(b.images[0], folder, names, b.max_h)}</div>'
    if b.kind == "sheet" and b.images:
        return "".join(_sheet(i, folder, names, b.max_h or 9.0) for i in b.images)
    if b.kind == "photos" and b.images and b.style == "editorial":
        return "".join(_editorial(i, folder, names, b.max_h) for i in b.images)
    if b.kind == "photos" and b.images and b.style == "page":
        figs = "".join(_figure(i, folder, names) for i in b.images)
        return f'<div class="onepage">{figs}</div>'
    if b.kind == "photos" and b.images:
        n = max(1, min(4, b.per_row))
        figs = "".join(_figure(i, folder, names, b.max_h) for i in b.images)
        return f'<div class="grid" style="grid-template-columns: repeat({n}, 1fr)">{figs}</div>'
    return ""


def write(doc: Document, dest_dir: str) -> str:
    """Écrit dest_dir/index.html et dest_dir/images/ ; renvoie le chemin de index.html."""
    img_dir = os.path.join(dest_dir, "images")
    os.makedirs(img_dir, exist_ok=True)
    names: dict = {}
    every = ([doc.cover] if doc.cover else []) + [i for s in doc.sections for b in s.blocks for i in b.images]
    for img in every:
        if img.path not in names:
            ext = os.path.splitext(img.path)[1].lower() or ".jpg"
            names[img.path] = f"image-{len(names) + 1:04d}{ext}"
            shutil.copyfile(img.path, os.path.join(img_dir, names[img.path]))
    out = ['<!DOCTYPE html>', f'<html lang="{doc.lang[:2]}">', "<head>", '<meta charset="utf-8">',
           '<meta name="viewport" content="width=device-width, initial-scale=1">',
           f"<title>{_e(doc.title)}</title>", f'<meta name="generator" content="{escape(doc.author)}">',
           "<style>" + CSS % {"accent": doc.accent, "text": doc.text_color, "muted": doc.muted,
                              "orient": "landscape" if doc.landscape else "portrait",
                              "pagenum": "@bottom-center { content: counter(page); color: #646F7F; font-size: 9pt; }"
                              if doc.page_numbers else ""} + "</style>",
           "</head>", "<body>", "<main>", '<header class="doc">', f"<h1>{_e(doc.title)}</h1>"]
    if doc.subtitle:
        out.append(f'<p class="subtitle">{_e(doc.subtitle)}</p>')
    out.append("</header>")
    if doc.cover:
        out.append(f'<div class="wide">{_figure(doc.cover, dest_dir, names)}</div>')
    if doc.intro:
        out.append('<div class="intro">' + "".join(f"<p>{_e(par)}</p>" for par in doc.intro.split("\n\n")
                                                   if par.strip()) + "</div>")
    for s in doc.sections:
        out.append("<section>")
        if s.title:
            out.append(f"<h2>{_e(s.title)}</h2>")
        if s.subtitle:
            out.append(f'<p class="subtitle">{_e(s.subtitle)}</p>')
        out += [_block(b, dest_dir, names) for b in s.blocks]
        out.append("</section>")
    if doc.page_footer:
        out.append(f'<p class="pagefoot">{_e(doc.page_footer)}</p>')
    if doc.footer:
        out.append(f"<footer>{_e(doc.footer)}</footer>")
    out += ["</main>", "</body>", "</html>", ""]
    path = os.path.join(dest_dir, "index.html")
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(out))
    return path

