"""Keep the email address out of the page source.

The page carries the address base64-encoded and reversed; site.js turns it into a normal mailto link.
Without JavaScript the address is shown as an inline SVG drawn from the font's own glyph outlines:
it looks like text and follows the colour theme, but there is no text in it for a harvester to read.
"""
import base64
import functools
from pathlib import Path

from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont
from markupsafe import Markup, escape

FONTS = Path(__file__).resolve().parents[2] / "static" / "assets" / "fonts"
FACES = {"label": "news-cycle-latin-400-normal.woff2", "text": "ibm-plex-serif-latin-400-normal.woff2"}


@functools.cache
def outline_svg(text: str, face: str, fill: str = "currentColor") -> str:
    """The text as one SVG path in the given face, sized to 1em and sitting on the baseline."""
    font = TTFont(FONTS / FACES[face])
    cmap, glyphs, hmtx = font.getBestCmap(), font.getGlyphSet(), font["hmtx"]
    upem = font["head"].unitsPerEm
    asc, desc = font["hhea"].ascent, font["hhea"].descent   # desc is negative
    pen, x = SVGPathPen(glyphs), 0
    for ch in text:
        name = cmap.get(ord(ch))
        if name is None:
            raise ValueError(f"{ch!r} is missing from {FACES[face]}")
        glyphs[name].draw(TransformPen(pen, (1, 0, 0, -1, x, 0)))   # flip: font y goes up, SVG y goes down
        x += hmtx[name][0]
    height = asc - desc
    # Size via presentation attributes and a CSS class, not a style attribute: the site's CSP forbids inline styles.
    return (f'<svg class="em-img em-{face}" viewBox="0 {-asc} {x} {height}" height="{height / upem:.3f}em" '
            f'width="{x / upem:.3f}em" data-baseline="{desc / upem:.3f}" '
            f'role="img" aria-label="Email address (shown as an image without JavaScript)" focusable="false">'
            f'<path fill="{fill}" d="{pen.getCommands()}"/></svg>')


def encode(address: str) -> str:
    return base64.b64encode(address[::-1].encode()).decode()


def protected(address: str, face: str = "label") -> Markup:
    return Markup(f'<span class="em" data-e="{escape(encode(address))}">{outline_svg(address, face)}</span>')


def protect_in_html(html: str, address: str, face: str = "text") -> str:
    """Replace every plain or mailto occurrence of the address in rendered HTML."""
    html = html.replace(f'<a href="mailto:{address}">{address}</a>', str(protected(address, face)))
    return html.replace(address, str(protected(address, face)))
