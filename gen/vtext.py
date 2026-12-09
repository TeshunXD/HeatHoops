# HEAT HOOPS 2K - text to vector paths (build time).
#
# Why: an SVG costume with <text> makes the Scratch renderer inline the whole font into that SVG, and the
# browser then decodes the font once per costume. With ~1,200 text costumes (team names, 300 player names,
# labels, digits) that took the project load from ~4 s to ~50 s. Outlining the glyphs here gives the same
# letters as plain vector paths: no font in the costume, nothing to decode.
#
# Glyphs come from the same font Scratch draws with (Noto Sans Medium, gen/fonts/scratch-sans-serif.woff2,
# SIL OFL). font-weight="bold" is drawn like the browser's synthetic bold (an outline stroke in the fill
# colour, Skia's width), font-style="italic" like its synthetic oblique. Letter spacing and text-anchor
# (start / middle / end) are applied as the browser does. Kerning is not applied.
import os, re, math
from fontTools.ttLib import TTFont
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen

HERE = os.path.dirname(os.path.abspath(__file__))
_F = TTFont(os.path.join(HERE, 'fonts', 'scratch-sans-serif.woff2'))
_CMAP = _F.getBestCmap(); _GS = _F.getGlyphSet(); _HM = _F['hmtx']; UPM = _F['head'].unitsPerEm

def _glyph(ch):
    g = _CMAP.get(ord(ch)) or _CMAP.get(ord('?'))
    return g, _HM[g][0]

def _fmt(v): return ('%.2f' % v).rstrip('0').rstrip('.')

class _Pen(SVGPathPen):
    def __init__(self, gs): super().__init__(gs, ntos=_fmt)

def bold_width(size):
    # Skia synthetic bold: stroke width = size x ratio, ratio from 1/24 (<= 9 px) to 1/32 (>= 36 px)
    t = max(0.0, min(1.0, (size - 9) / 27)); return size * (1 / 24 + (1 / 32 - 1 / 24) * t)

def text_path_d(text, x, y, size, anchor='start', ls=0.0, italic=False):
    """SVG path data for `text` with its baseline at y. Returns (d, width)."""
    s = size / UPM
    adv = [_glyph(c)[1] * s + ls for c in text]
    total = sum(adv)
    x0 = x - (total / 2 if anchor == 'middle' else total if anchor == 'end' else 0)
    pen = _Pen(_GS); pen_x = x0
    for c, a in zip(text, adv):
        g, _ = _glyph(c)
        # font units (y up) -> SVG (y down); fake italic shears x by 0.2 of the height
        tp = TransformPen(pen, (s, 0, 0.2 * s if italic else 0, -s, pen_x, y))
        _GS[g].draw(tp); pen_x += a
    return pen.getCommands(), total

_ATTR = re.compile(r'([\w:-]+)="([^"]*)"')
_TEXT = re.compile(r'<text\s([^>]*)>(.*?)</text>', re.S)
def _unesc(t): return t.replace('&lt;', '<').replace('&gt;', '>').replace('&quot;', '"').replace('&amp;', '&')

def outline(svg):
    """Replace every <text> element of an SVG body with equivalent <path> elements."""
    def rep(m):
        a = dict(_ATTR.findall(m.group(1))); txt = _unesc(m.group(2))
        size = float(a.get('font-size', 16)); fill = a.get('fill', '#000')
        bold = a.get('font-weight', '') in ('bold', '700', '800', '900')
        d, _ = text_path_d(txt, float(a.get('x', 0)), float(a.get('y', 0)), size, a.get('text-anchor', 'start'),
                           float(a.get('letter-spacing', 0) or 0), a.get('font-style') == 'italic')
        if not d: return ''
        op = f' opacity="{a.get("fill-opacity", a.get("opacity"))}"' if ('fill-opacity' in a or 'opacity' in a) else ''
        bw = bold_width(size) if bold else 0
        out = ''
        if 'stroke' in a:                                   # outline under the letters (paint-order stroke)
            sw = float(a.get('stroke-width', 1)) + bw
            sop = f' stroke-opacity="{a["stroke-opacity"]}"' if 'stroke-opacity' in a else ''
            out += f'<path d="{d}" fill="{a["stroke"]}" stroke="{a["stroke"]}" stroke-width="{_fmt(sw)}" stroke-linejoin="round"{sop}/>'
        bs = f' stroke="{fill}" stroke-width="{_fmt(bw)}" stroke-linejoin="round"' if bold else ''
        out += f'<path d="{d}" fill="{fill}"{bs}{op}/>'
        if 'transform' in a: out = f'<g transform="{a["transform"]}">{out}</g>'
        return out
    return _TEXT.sub(rep, svg)
