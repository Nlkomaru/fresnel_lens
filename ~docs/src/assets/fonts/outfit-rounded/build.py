# /// script
# requires-python = ">=3.12"
# dependencies = ["brotli==1.2.1", "certifi==2026.11.20", "fonttools==4.69.1", "shapely==2.2.0", "skia-pathops==0.9.2"]
# ///
"""Generate the Outfit Rounded files in this directory. Run with `uv run build.py`.

Outfit has no roundness axis, so its corners are rounded by shrinking and re-growing each outline.
"""

import io
import ssl
import urllib.request
from pathlib import Path

import certifi
import pathops
from fontTools.pens.recordingPen import DecomposingRecordingPen
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont
from shapely.geometry import MultiPolygon, Polygon

SOURCE = "https://cdn.jsdelivr.net/npm/@fontsource-variable/outfit@6.0.1/files/outfit-{}-wght-normal.woff2"
TLS = ssl.create_default_context(cafile=certifi.where())
OUT_DIR = Path(__file__).parent
RADIUS = {500: 0.040, 700: 0.054}  # in em


def quad(p0, p1, p2, n=10):
    return [tuple((1 - t) ** 2 * a + 2 * (1 - t) * t * b + t * t * c for a, b, c in zip(p0, p1, p2)) for t in (i / n for i in range(1, n + 1))]


def polygons(glyph_set, name):
    rec = DecomposingRecordingPen(glyph_set)
    glyph_set[name].draw(rec)
    path = pathops.Path()
    rec.replay(path.getPen())
    path.simplify(fix_winding=True)
    shape = Polygon()
    for contour in path.contours:
        pts, cur = [], None
        for verb, args in contour.segments:
            if verb in ("moveTo", "lineTo"):
                cur = args[0]
                pts.append(cur)
            elif verb == "qCurveTo":
                offs, end = list(args[:-1]), args[-1]
                if end is None:  # contour without on-curve points
                    end = cur = tuple((a + b) / 2 for a, b in zip(offs[-1], offs[0]))
                for i, c in enumerate(offs):
                    to = end if i == len(offs) - 1 else tuple((a + b) / 2 for a, b in zip(c, offs[i + 1]))
                    pts += quad(cur, c, to)
                    cur = to
        if len(pts) > 2:
            shape = shape.symmetric_difference(Polygon(pts).buffer(0))
    return shape


css = ""
for weight, frac in RADIUS.items():
    for subset in ("latin-ext", "latin"):
        font = TTFont(io.BytesIO(urllib.request.urlopen(SOURCE.format(subset), context=TLS).read()))
        font = instantiateVariableFont(font, {"wght": weight})
        gs = font.getGlyphSet()
        upm = font["head"].unitsPerEm
        r = RADIUS[weight] * upm
        new = {}
        for name in font.getGlyphOrder():
            shape = polygons(gs, name)
            if shape.is_empty:
                continue
            def opening(k):
                return shape.buffer(-k, quad_segs=10).buffer(k, quad_segs=10)

            # Strokes too thin for the full radius would vanish, so those parts use a smaller one.
            result = opening(r)
            for k in (r * 0.75, r * 0.5, r * 0.25, 1):
                finer = opening(k)
                lost = finer.difference(result.buffer(r * 0.45))
                if not lost.is_empty:
                    result = result.union(lost.buffer(r * 1.2).intersection(finer))
            # Close hairline gaps left between the merged parts, staying inside the original outline.
            result = result.buffer(3).buffer(-3).intersection(shape).simplify(upm / 2500)
            pen = TTGlyphPen(None)
            for poly in result.geoms if isinstance(result, MultiPolygon) else [result]:
                if poly.geom_type != "Polygon" or poly.area < 4:
                    continue
                for ring, ccw in [(poly.exterior, False), *((i, True) for i in poly.interiors)]:
                    pts = list(ring.coords)[:-1]
                    if ring.is_ccw != ccw:
                        pts.reverse()
                    pen.moveTo(tuple(map(round, pts[0])))
                    for p in pts[1:]:
                        pen.lineTo(tuple(map(round, p)))
                    pen.closePath()
            new[name] = pen.glyph()
        for name, glyph in new.items():
            font["glyf"][name] = glyph
            glyph.recalcBounds(font["glyf"])
            font["hmtx"][name] = (font["hmtx"][name][0], glyph.xMin if glyph.numberOfContours else 0)
        for tag in ("fpgm", "prep", "cvt ", "gasp"):
            if tag in font:
                del font[tag]
        for rec in font["name"].names:
            if rec.nameID in (1, 3, 4, 6, 16):
                rec.string = str(rec).replace("Outfit", "Outfit Rounded")
        file = f"outfit-rounded-{subset}-{weight}.woff2"
        font.flavor = "woff2"
        font.save(OUT_DIR / file)
        rng = {"latin": "U+0000-00FF,U+0131,U+0152-0153,U+02BB-02BC,U+02C6,U+02DA,U+02DC,U+0304,U+0308,U+0329,U+2000-206F,U+20AC,U+2122,U+2191,U+2193,U+2212,U+2215,U+FEFF,U+FFFD", "latin-ext": "U+0100-0130,U+0132-0151,U+0154-02BA,U+1E00-1E9F,U+1EF2-1EFF,U+20A0-20AB,U+20AD-20C0"}[subset]
        css += f"@font-face{{font-family:'Outfit Rounded';font-weight:{weight};font-display:swap;src:url(./{file}) format('woff2');unicode-range:{rng}}}\n"
        print(weight, subset, "upm", upm, "radius", round(r), (OUT_DIR / file).stat().st_size, "bytes", len(new), "glyphs")
(OUT_DIR / "index.css").write_text(css)
