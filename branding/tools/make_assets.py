#!/usr/bin/env python3
"""
Sinh toan bo hinh anh thuong hieu 9Office cho ban build LibreOffice.

Ket qua (da commit san trong repo, may build Windows KHONG can chay lai):
  branding/brand/                 -> thu muc cho --with-branding cua LibreOffice
                                     (intro.png, intro-highres.png, logo*.svg, about.svg,
                                      donate1.png, donate2.png, progress.conf)
  branding/overlay/<duong-dan>    -> file chep de len ma nguon LibreOffice
                                     (icon .ico cua ung dung/tai lieu, anh bo cai MSI)
  branding/installer/             -> icon + anh cho bo cai 9Office_Setup.exe (Inno)
  docs/img/                       -> anh xem truoc

Can: python3, fonttools, Pillow, rsvg-convert (goi librsvg2-bin).
Chu duoc doi thanh duong path nen khong phu thuoc font tren may build.

Chay:  python3 branding/tools/make_assets.py
"""
import json
import os
import shutil
import subprocess
import tempfile

from fontTools.pens.boundsPen import BoundsPen
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont
from PIL import Image

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
CFG = json.load(open(os.path.join(ROOT, "branding", "branding.json"), encoding="utf-8"))
C = CFG["colors"]
APPS = CFG["apps"]
BRAND = os.path.join(ROOT, "branding", "brand")
OVL = os.path.join(ROOT, "branding", "overlay")
INST = os.path.join(ROOT, "branding", "installer")
DOCS = os.path.join(ROOT, "docs", "img")

ICO_SIZES = [16, 20, 24, 30, 32, 36, 48, 60, 64, 72, 96, 128, 256]

_fonts = {}
_uid = [0]


def uid(p="g"):
    _uid[0] += 1
    return "%s%d" % (p, _uid[0])


def font(key):
    path = CFG["fonts"][key]
    if path not in _fonts:
        _fonts[path] = TTFont(path)
    return _fonts[path]


def text_path(text, key, size, x=0.0, y=0.0, anchor="start", spacing=0.0):
    """(svg path d, width). y = baseline."""
    f = font(key)
    gs = f.getGlyphSet()
    cmap = f.getBestCmap()
    s = size / f["head"].unitsPerEm
    names = []
    for ch in text:
        g = cmap.get(ord(ch))
        if g is None:
            raise SystemExit("Font %s thieu ky tu %r" % (CFG["fonts"][key], ch))
        names.append(g)
    width = sum(gs[n].width for n in names) * s + spacing * max(len(names) - 1, 0)
    if anchor == "middle":
        x -= width / 2
    elif anchor == "end":
        x -= width
    pen = SVGPathPen(gs)
    cx = x
    for n in names:
        gs[n].draw(TransformPen(pen, (s, 0, 0, -s, cx, y)))
        cx += gs[n].width * s + spacing
    return pen.getCommands(), width


def glyph_bounds(ch, key, size):
    f = font(key)
    gs = f.getGlyphSet()
    n = f.getBestCmap()[ord(ch)]
    bp = BoundsPen(gs)
    gs[n].draw(bp)
    s = size / f["head"].unitsPerEm
    xmin, ymin, xmax, ymax = bp.bounds
    return xmin * s, ymin * s, xmax * s, ymax * s


def grad(c1, c2, x1=0, y1=0, x2=1, y2=1):
    gid = uid("lg")
    return gid, (
        '<linearGradient id="%s" x1="%g" y1="%g" x2="%g" y2="%g">'
        '<stop offset="0" stop-color="%s"/><stop offset="1" stop-color="%s"/></linearGradient>'
        % (gid, x1, y1, x2, y2, c1, c2)
    )


def svg(w, h, body, defs=""):
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" width="%g" height="%g" viewBox="0 0 %g %g">'
        "<defs>%s</defs>%s</svg>\n" % (w, h, w, h, defs, body)
    )


# ------------------------------------------------------------------ logo 9Office
def nine(x, y, size, color="#FFFFFF"):
    """So 9 can giua trong o vuong (x, y, size)."""
    fs = size * 0.86
    xmin, ymin, xmax, ymax = glyph_bounds("9", "mark", fs)
    gx = x + (size - (xmax - xmin)) / 2 - xmin
    gy = y + size / 2 + (ymin + ymax) / 2
    d, _ = text_path("9", "mark", fs, gx, gy)
    return '<path d="%s" fill="%s"/>' % (d, color)


def mark(x, y, size):
    """O vuong bo goc tim chuyen sac + so 9 trang (logo 9pos). Tra ve (body, defs)."""
    gid, gdef = grad(C["gradient_start"], C["gradient_end"])
    body = '<rect x="%.3f" y="%.3f" width="%.3f" height="%.3f" rx="%.3f" fill="url(#%s)"/>' % (
        x, y, size, size, size * 0.23, gid) + nine(x, y, size)
    return body, gdef


def wordmark(x, yc, h, color):
    """[9] Office  -- doc la 9Office. Tra ve (body, defs, width)."""
    b, d = mark(x, yc - h / 2, h)
    fs = h * 0.95
    xmin, ymin, xmax, ymax = glyph_bounds("O", "wordmark", fs)
    baseline = yc + (ymin + ymax) / 2
    tx = x + h * 1.18
    p, w = text_path("Office", "wordmark", fs, tx, baseline)
    return b + '<path d="%s" fill="%s"/>' % (p, color), d, (tx - x) + w


# ------------------------------------------------------------------ app glyphs
# Glyph ve trong khung 0..100 (tam 50,50), mau trang.
def glyph(app, stroke=7.0):
    W = "#FFFFFF"
    sw = stroke
    if app == "writer":
        rows = [(22, 78), (22, 78), (22, 78), (22, 60)]
        out = ""
        for i, (a, b) in enumerate(rows):
            yy = 28 + i * 15
            out += '<rect x="%g" y="%g" width="%g" height="%g" rx="%g" fill="%s"/>' % (a, yy - sw / 2, b - a, sw, sw / 2, W)
        return out
    if app == "calc":
        x0, y0, x1, y1 = 22, 24, 78, 76
        out = '<rect x="%g" y="%g" width="%g" height="%g" rx="5" fill="none" stroke="%s" stroke-width="%g"/>' % (
            x0, y0, x1 - x0, y1 - y0, W, sw * 0.8)
        out += '<rect x="%g" y="%g" width="%g" height="%g" fill="%s"/>' % (x0, y0, x1 - x0, 15, W)
        for xx in (40.7, 59.3):
            out += '<line x1="%g" y1="%g" x2="%g" y2="%g" stroke="%s" stroke-width="%g"/>' % (xx, y0, xx, y1, W, sw * 0.6)
        for yy in (56,):
            out += '<line x1="%g" y1="%g" x2="%g" y2="%g" stroke="%s" stroke-width="%g"/>' % (x0, yy, x1, yy, W, sw * 0.6)
        return out
    if app == "impress":
        out = '<rect x="18" y="24" width="64" height="42" rx="5" fill="none" stroke="%s" stroke-width="%g"/>' % (W, sw * 0.8)
        out += '<line x1="50" y1="66" x2="50" y2="80" stroke="%s" stroke-width="%g"/>' % (W, sw * 0.8)
        out += '<line x1="38" y1="80" x2="62" y2="80" stroke="%s" stroke-width="%g" stroke-linecap="round"/>' % (W, sw * 0.8)
        # bieu do cot
        for i, hh in enumerate((10, 18, 26)):
            out += '<rect x="%g" y="%g" width="8" height="%g" rx="1.5" fill="%s"/>' % (33 + i * 13, 58 - hh, hh, W)
        return out
    if app == "draw":
        out = '<circle cx="38" cy="40" r="17" fill="none" stroke="%s" stroke-width="%g"/>' % (W, sw * 0.8)
        out += '<path d="M60 34 L80 72 L40 72 Z" fill="%s" fill-opacity="0.95"/>' % W
        out += '<rect x="20" y="62" width="20" height="16" rx="2" fill="none" stroke="%s" stroke-width="%g"/>' % (W, sw * 0.7)
        return out
    if app == "math":
        out = '<path d="M18 56 L28 52 L38 76 L52 24 L82 24" fill="none" stroke="%s" stroke-width="%g" stroke-linejoin="round" stroke-linecap="round"/>' % (W, sw)
        out += '<path d="M60 42 L78 68 M78 42 L60 68" fill="none" stroke="%s" stroke-width="%g" stroke-linecap="round"/>' % (W, sw * 0.85)
        return out
    if app == "base":
        out = ""
        for yy in (30, 46, 62):
            out += '<path d="M24 %g v12 a26 8 0 0 0 52 0 v-12" fill="none" stroke="%s" stroke-width="%g"/>' % (yy, W, sw * 0.75)
        out += '<ellipse cx="50" cy="30" rx="26" ry="8" fill="%s"/>' % W
        return out
    if app == "office":
        return ""
    if app == "web":
        out = '<circle cx="50" cy="50" r="27" fill="none" stroke="%s" stroke-width="%g"/>' % (W, sw * 0.75)
        out += '<ellipse cx="50" cy="50" rx="12" ry="27" fill="none" stroke="%s" stroke-width="%g"/>' % (W, sw * 0.6)
        out += '<line x1="23" y1="50" x2="77" y2="50" stroke="%s" stroke-width="%g"/>' % (W, sw * 0.6)
        return out
    if app == "master":
        out = '<rect x="30" y="20" width="44" height="54" rx="4" fill="none" stroke="%s" stroke-width="%g" stroke-opacity="0.75"/>' % (W, sw * 0.6)
        out += '<rect x="22" y="28" width="44" height="54" rx="4" fill="%s" fill-opacity="0.18" stroke="%s" stroke-width="%g"/>' % (W, W, sw * 0.7)
        for i in range(3):
            out += '<rect x="30" y="%g" width="28" height="5" rx="2.5" fill="%s"/>' % (42 + i * 11, W)
        return out
    if app == "extension":
        return ('<path d="M30 38 h10 a8 8 0 1 1 16 0 h10 v12 a8 8 0 1 1 0 16 v12 h-36 z" '
                'fill="none" stroke="%s" stroke-width="%g" stroke-linejoin="round"/>' % (W, sw * 0.8))
    raise KeyError(app)


def badge9(cx, cy, r):
    gid, gdef = grad(C["gradient_start"], C["gradient_end"])
    body = '<circle cx="%g" cy="%g" r="%g" fill="#FFFFFF"/>' % (cx, cy, r)
    body += '<circle cx="%g" cy="%g" r="%g" fill="url(#%s)"/>' % (cx, cy, r * 0.84, gid)
    s = r * 1.25
    body += nine(cx - s / 2, cy - s / 2, s)
    return body, gdef


def app_icon_svg(app, size):
    """Icon ung dung: o vuong bo goc mau ung dung + glyph trang (+ huy hieu 9 khi >= 48px)."""
    S = 256.0
    if app == "office":
        b, d = mark(8, 8, 240)
        return svg(S, S, b, d)
    c = APPS[app]
    gid, gdef = grad(c["from"], c["to"])
    body = '<rect x="8" y="8" width="240" height="240" rx="54" fill="url(#%s)"/>' % gid
    small = size <= 24
    k = 2.4 if not small else 2.6
    off = (S - 100 * k) / 2
    body += '<g transform="translate(%g %g) scale(%g)">%s</g>' % (off, off - (0 if small else 6), k, glyph(app, 9.0 if small else 7.0))
    defs = gdef
    if size >= 48:
        b2, d2 = badge9(206, 206, 44)
        body += b2
        defs += d2
    return svg(S, S, body, defs)


def doc_icon_svg(app, size, template=False):
    """Icon tai lieu (cung la icon cua so ung dung tren Windows): trang giay gap goc, mau ung dung."""
    S = 256.0
    c = APPS[app if app in APPS else "writer"]
    gid, gdef = grad(c["from"], c["to"], 0, 0, 0.6, 1)
    x0, y0, x1, y1, fold = 36, 12, 220, 244, 54
    page = "M%g %g H%g L%g %g V%g a14 14 0 0 1 -14 14 H%g a14 14 0 0 1 -14 -14 V%g a14 14 0 0 1 14 -14 Z" % (
        x0 + 14, y0, x1 - fold, x1, y0 + fold, y1 - 14, x0 + 14, y0 + 14)
    body = '<path d="%s" fill="url(#%s)"/>' % (page, gid)
    body += '<path d="M%g %g V%g a10 10 0 0 0 10 10 H%g Z" fill="#FFFFFF" fill-opacity="0.45"/>' % (
        x1 - fold, y0, y0 + fold - 10, x1)
    if template:
        body += '<path d="%s" fill="none" stroke="#FFFFFF" stroke-opacity="0.85" stroke-width="%g" stroke-dasharray="%s" transform="translate(128 128) scale(0.86) translate(-128 -128)"/>' % (
            page, 7 if size > 24 else 12, "18 12" if size > 24 else "28 18")
    g = {"writer": "writer", "calc": "calc", "impress": "impress", "draw": "draw", "math": "math",
         "base": "base", "web": "web", "master": "master", "extension": "extension"}[app]
    small = size <= 24
    k = 1.75 if not small else 1.95
    cx, cy = 128, 140
    body += '<g transform="translate(%g %g) scale(%g)">%s</g>' % (cx - 50 * k, cy - 50 * k, k, glyph(g, 9.5 if small else 7.0))
    return svg(S, S, body, gdef)


# ------------------------------------------------------------------ output helpers
def ensure(path):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    return path


def write(path, text):
    with open(ensure(path), "w", encoding="utf-8", newline="\n") as fh:
        fh.write(text)
    return path


def render(svg_text, w, h, path, bg=None):
    with tempfile.NamedTemporaryFile("w", suffix=".svg", delete=False, encoding="utf-8") as t:
        t.write(svg_text)
        tmp = t.name
    args = ["rsvg-convert", "-w", str(w), "-h", str(h), tmp, "-o", ensure(path)]
    if bg:
        args[1:1] = ["-b", bg]
    subprocess.check_call(args)
    os.unlink(tmp)
    return path


def ico(svg_for_size, path, sizes=ICO_SIZES):
    tmpdir = tempfile.mkdtemp()
    imgs = []
    for s in sizes:
        p = os.path.join(tmpdir, "%d.png" % s)
        render(svg_for_size(s), s, s, p)
        imgs.append(Image.open(p).convert("RGBA"))
    imgs[-1].save(ensure(path), format="ICO", sizes=[(s, s) for s in sizes], append_images=imgs[:-1])
    shutil.rmtree(tmpdir)
    return path


def bmp(svg_text, w, h, path):
    tmp = tempfile.mktemp(suffix=".png")
    render(svg_text, w, h, tmp, bg="#FFFFFF")
    Image.open(tmp).convert("RGB").save(ensure(path), format="BMP")
    os.unlink(tmp)
    return path


# ------------------------------------------------------------------ illustration
def cards(x, y, scale):
    """Cum the minh hoa (van ban / bang tinh / trinh chieu) dung cho splash, About, bo cai."""
    body, defs = "", ""
    spec = [("impress", 64, 6, -8), ("calc", 30, 34, -4), ("writer", 0, 64, 0)]
    for app, dx, dy, rot in spec:
        c = APPS[app]
        gid, gdef = grad(c["from"], c["to"])
        defs += gdef
        cx, cy = x + dx * scale, y + dy * scale
        w, h = 120 * scale, 88 * scale
        body += '<g transform="rotate(%g %g %g)">' % (rot, cx + w / 2, cy + h / 2)
        body += '<rect x="%g" y="%g" width="%g" height="%g" rx="%g" fill="#000000" fill-opacity="0.12" transform="translate(%g %g)"/>' % (
            cx, cy, w, h, 12 * scale, 3 * scale, 5 * scale)
        body += '<rect x="%g" y="%g" width="%g" height="%g" rx="%g" fill="#FFFFFF"/>' % (cx, cy, w, h, 12 * scale)
        body += '<rect x="%g" y="%g" width="%g" height="%g" rx="%g" fill="url(#%s)"/>' % (
            cx + 10 * scale, cy + 10 * scale, 36 * scale, 36 * scale, 9 * scale, gid)
        k = 0.36 * scale
        body += '<g transform="translate(%g %g) scale(%g)">%s</g>' % (cx + 10 * scale, cy + 10 * scale, k, glyph(app, 9))
        for i, ln in enumerate((52, 40, 46)):
            body += '<rect x="%g" y="%g" width="%g" height="%g" rx="%g" fill="#C9BFE3"/>' % (
                cx + 56 * scale, cy + (16 + i * 11) * scale, ln * scale, 5 * scale, 2.5 * scale)
        for i, ln in enumerate((98, 80)):
            body += '<rect x="%g" y="%g" width="%g" height="%g" rx="%g" fill="#E4DDF3"/>' % (
                cx + 10 * scale, cy + (58 + i * 11) * scale, ln * scale, 5 * scale, 2.5 * scale)
        body += "</g>"
    return body, defs


def panel(x, y, w, h, r=0):
    gid, gdef = grad(C["gradient_start"], C["gradient_end"], 0, 0, 1, 1)
    body = '<rect x="%g" y="%g" width="%g" height="%g" rx="%g" fill="url(#%s)"/>' % (x, y, w, h, r, gid)
    # vong tron trang trong suot lam nen
    body += '<circle cx="%g" cy="%g" r="%g" fill="#FFFFFF" fill-opacity="0.08"/>' % (x + w * 0.85, y + h * 0.15, h * 0.55)
    body += '<circle cx="%g" cy="%g" r="%g" fill="#FFFFFF" fill-opacity="0.06"/>' % (x + w * 0.1, y + h * 1.0, h * 0.5)
    return body, gdef


def clip_rect(x, y, w, h):
    cid = uid("cp")
    return cid, '<clipPath id="%s"><rect x="%g" y="%g" width="%g" height="%g"/></clipPath>' % (cid, x, y, w, h)


# ------------------------------------------------------------------ assets
def make_brand():
    os.makedirs(BRAND, exist_ok=True)
    tag = CFG["product"]["tagline_vi"]

    # logo (About) + logo-sc (Start Center): wordmark, nen trong suot
    for name, color in (("logo", C["text_on_light"]), ("logo_inverted", C["text_on_dark"]),
                        ("logo-sc", C["text_on_light"]), ("logo-sc_inverted", C["text_on_dark"])):
        h = 64
        b, d, w = wordmark(4, 4 + h / 2, h, color)
        write(os.path.join(BRAND, name + ".svg"), svg(w + 8, h + 8, b, d))

    # about.svg: minh hoa vuong
    W, H = 372, 354
    pb, pd = panel(0, 0, W, H, 40)
    cb, cd = cards(70, 92, 1.32)
    mb, md = mark(W - 96, 30, 62)
    write(os.path.join(BRAND, "about.svg"), svg(W, H, pb + cb + mb, pd + cd + md))

    # splash: 644x199 va 990x254 -- chua trong vung thanh tien trinh
    def splash(w, h, logo_h, logo_y, tag_size, tag_base, panel_x, card_scale, card_x, card_y):
        bx, bd = panel(panel_x, 0, w - panel_x, h)
        cid, cdef = clip_rect(panel_x, 0, w - panel_x, h)
        cb, cd = cards(card_x, card_y, card_scale)
        wb, wd, ww = wordmark(30, logo_y + logo_h / 2, logo_h, C["text_on_light"])
        tp, _ = text_path(tag, "text", tag_size, 30 + logo_h * 1.18 + 2, tag_base)
        body = '<rect width="%g" height="%g" fill="#FFFFFF"/>' % (w, h)
        body += '<g clip-path="url(#%s)">%s%s</g>' % (cid, bx, cb)
        body += wb + '<path d="%s" fill="%s"/>' % (tp, C["muted_on_light"])
        return svg(w, h, body, bd + cdef + cd + wd)

    render(splash(644, 199, 62, 30, 17, 120, 452, 0.92, 478, 26), 644, 199, os.path.join(BRAND, "intro.png"))
    render(splash(990, 254, 84, 36, 23, 164, 704, 1.18, 735, 30), 990, 254, os.path.join(BRAND, "intro-highres.png"))

    # donate*.png: khong hien (ShowDonation=false) nhung thay de khong con anh cu
    mb, md = mark(10, 10, 180)
    render(svg(200, 200, mb, md), 200, 200, os.path.join(BRAND, "donate1.png"))
    mb, md = mark(8, 8, 134)
    render(svg(150, 150, mb, md), 150, 150, os.path.join(BRAND, "donate2.png"))

    # mau thanh tien trinh splash; vi tri giu nguyen mac dinh cua LibreOffice
    write(os.path.join(BRAND, "progress.conf"),
          'PROGRESSBARCOLOR="%s"\nPROGRESSFRAMECOLOR="%s"\nPROGRESSTEXTCOLOR="%s"\n'
          'PROGRESSPOSITION="30,145"\nPROGRESSSIZE="385,8"\nPROGRESSTEXTBASELINE="170"\n'
          % (C["progress_bar"], C["progress_frame"], C["progress_text"]))


ICONS = {
    # ten file trong sysui/desktop/icons : (kieu, app, template)
    "soffice.ico": ("app", "office", False),
    "writer_app.ico": ("app", "writer", False),
    "calc_app.ico": ("app", "calc", False),
    "impress_app.ico": ("app", "impress", False),
    "draw_app.ico": ("app", "draw", False),
    "math_app.ico": ("app", "math", False),
    "base_app.ico": ("app", "base", False),
    "oasis-text.ico": ("doc", "writer", False),
    "text.ico": ("doc", "writer", False),
    "oasis-text-template.ico": ("doc", "writer", True),
    "text-template.ico": ("doc", "writer", True),
    "oasis-spreadsheet.ico": ("doc", "calc", False),
    "spreadsheet.ico": ("doc", "calc", False),
    "oasis-spreadsheet-template.ico": ("doc", "calc", True),
    "spreadsheet-template.ico": ("doc", "calc", True),
    "oasis-presentation.ico": ("doc", "impress", False),
    "presentation.ico": ("doc", "impress", False),
    "oasis-presentation-template.ico": ("doc", "impress", True),
    "presentation-template.ico": ("doc", "impress", True),
    "oasis-drawing.ico": ("doc", "draw", False),
    "drawing.ico": ("doc", "draw", False),
    "oasis-drawing-template.ico": ("doc", "draw", True),
    "drawing-template.ico": ("doc", "draw", True),
    "oasis-formula.ico": ("doc", "math", False),
    "formula.ico": ("doc", "math", False),
    "oasis-database.ico": ("doc", "base", False),
    "database.ico": ("doc", "base", False),
    "oasis-master-document.ico": ("doc", "master", False),
    "master-document.ico": ("doc", "master", False),
    "oasis-web-template.ico": ("doc", "web", True),
    "oxt-extension.ico": ("doc", "extension", False),
}


def make_icons():
    base = os.path.join(OVL, "sysui", "desktop", "icons")
    for name, (kind, app, tpl) in ICONS.items():
        if kind == "app":
            ico(lambda s, a=app: app_icon_svg(a, s), os.path.join(base, name))
        else:
            ico(lambda s, a=app, t=tpl: doc_icon_svg(a, s, t), os.path.join(base, name))
    # icon mac dinh cua cua so/hop thoai (vcl)
    ico(lambda s: app_icon_svg("office", s), os.path.join(OVL, "vcl", "win", "src", "sd.ico"), [16, 32])
    # icon cho bo cai exe
    ico(lambda s: app_icon_svg("office", s), os.path.join(INST, "setup.ico"), [16, 24, 32, 48, 64, 128, 256])


def make_msi_images():
    B = os.path.join(OVL, "instsetoo_native", "inc_common", "windows", "msi_templates", "Binary")
    # Banner 632x57: ben trai de MSI viet tieu de -> de trang; logo nho ben phai
    w, h = 632, 57
    gid, gdef = grad("#FFFFFF", C["accent_soft"], 0, 0, 1, 0)
    wb, wd, ww = wordmark(0, 0, 30, C["text_on_light"])
    body = '<rect width="%g" height="%g" fill="url(#%s)"/>' % (w, h, gid)
    body += '<g transform="translate(%g %g)">%s</g>' % (w - ww - 18, h / 2, wb)
    bmp(svg(w, h, body, gdef + wd), w, h, os.path.join(B, "Banner.bmp"))

    # Image 162x312 (trang chao/ket thuc) + Image_2 493x312
    def side(w, h):
        pb, pd = panel(0, 0, 162, h)
        cid, cdef = clip_rect(0, 0, 162, h)
        cb, cd = cards(18, 150, 0.82)
        mb, md = mark(20, 30, 40)
        tp, tw = text_path("Office", "wordmark", 26, 67, 60)
        tg, _ = text_path(CFG["product"]["tagline_vi"], "text", 11.5, 20, 96)
        body = '<rect width="%g" height="%g" fill="#FFFFFF"/>' % (w, h)
        body += '<g clip-path="url(#%s)">%s%s</g>' % (cid, pb, cb)
        body += mb + '<path d="%s" fill="#FFFFFF"/>' % tp + '<path d="%s" fill="#FFFFFF" fill-opacity="0.85"/>' % tg
        return svg(w, h, body, pd + cdef + cd + md)

    bmp(side(162, 312), 162, 312, os.path.join(B, "Image.bmp"))
    bmp(side(493, 312), 493, 312, os.path.join(B, "Image_2.bmp"))

    # anh cho trinh cai exe (Inno): 164x314 va 55x55
    os.makedirs(INST, exist_ok=True)
    render(side(162, 312), 164, 314, os.path.join(INST, "wizard.png"), bg="#FFFFFF")
    mb, md = mark(2, 2, 51)
    render(svg(55, 55, mb, md), 55, 55, os.path.join(INST, "wizard-small.png"), bg="#FFFFFF")
    for f in ("wizard.png", "wizard-small.png"):
        p = os.path.join(INST, f)
        Image.open(p).convert("RGB").save(p[:-4] + ".bmp", format="BMP")
        os.unlink(p)


def make_previews():
    os.makedirs(DOCS, exist_ok=True)
    tmp = tempfile.mkdtemp()
    tiles = []
    for name in ["soffice.ico", "writer_app.ico", "calc_app.ico", "impress_app.ico", "draw_app.ico",
                 "math_app.ico", "base_app.ico", "oasis-text.ico", "oasis-spreadsheet.ico",
                 "oasis-presentation.ico", "oasis-text-template.ico", "oxt-extension.ico"]:
        kind, app, tpl = ICONS[name]
        s = app_icon_svg(app, 128) if kind == "app" else doc_icon_svg(app, 128, tpl)
        p = render(s, 112, 112, os.path.join(tmp, name + ".png"))
        tiles.append(Image.open(p).convert("RGBA"))
    small = []
    for name in ["soffice.ico", "writer_app.ico", "calc_app.ico", "oasis-text.ico", "oasis-spreadsheet.ico", "oasis-presentation.ico"]:
        kind, app, tpl = ICONS[name]
        for sz in (16, 24, 32):
            s = app_icon_svg(app, sz) if kind == "app" else doc_icon_svg(app, sz, tpl)
            p = render(s, sz, sz, os.path.join(tmp, "%s%d.png" % (name, sz)))
            small.append(Image.open(p).convert("RGBA"))
    intro = Image.open(os.path.join(BRAND, "intro-highres.png")).convert("RGBA")
    about = os.path.join(tmp, "about.png")
    render(open(os.path.join(BRAND, "about.svg"), encoding="utf-8").read(), 280, 266, about)
    about = Image.open(about).convert("RGBA")
    sheet = Image.new("RGBA", (1010, 580), (243, 241, 248, 255))
    sheet.paste(intro, (10, 10), intro)
    sheet.paste(about, (10, 284), about)
    for i, t in enumerate(tiles):
        x = 310 + (i % 6) * 116
        y = 284 + (i // 6) * 122
        sheet.paste(t, (x, y), t)
    x = 310
    for i, t in enumerate(small):
        sheet.paste(t, (x, 540), t)
        x += t.width + (14 if (i % 3) == 2 else 6)
    sheet.convert("RGB").save(os.path.join(DOCS, "branding-preview.png"))
    shutil.rmtree(tmp)


if __name__ == "__main__":
    make_brand()
    make_icons()
    make_msi_images()
    make_previews()
    print("Da sinh xong hinh anh vao branding/brand, branding/overlay, branding/installer, docs/img")
