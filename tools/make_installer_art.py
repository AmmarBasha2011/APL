"""Draw the Windows installer wizard images (dark green, Arabic text baked in).

Inno Setup shows two bitmaps: a tall one on the welcome and finish pages and a
small one in the corner of the other pages. Arabic is drawn here, once, with
real shaping (Raqm), so the installer never depends on a font or on RTL support
in the wizard itself. Output goes to packaging/art/ and is committed.
Run:  python tools/make_installer_art.py   (needs Pillow with Raqm, cairosvg for the logo)
"""
import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "packaging" / "art"
FONTS = ["/usr/share/fonts/truetype/noto/NotoSansArabic-Bold.ttf",
         "C:/Windows/Fonts/segoeuib.ttf"]
BG1, BG2, ACCENT, INK, MUTED = (6, 17, 12), (20, 90, 65), (61, 220, 151), (234, 246, 240), (143, 176, 162)


def font(size):
    for path in FONTS:
        if Path(path).exists():
            return ImageFont.truetype(path, size, layout_engine=ImageFont.Layout.RAQM)
    sys.exit("no Arabic font found")


def latin(size):
    for path in ("/usr/share/fonts/truetype/noto/NotoSans-Bold.ttf", "C:/Windows/Fonts/segoeuib.ttf",
                 "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"):
        if Path(path).exists():
            return ImageFont.truetype(path, size)
    sys.exit("no Latin font found")


def logo(px):
    """The official assets/logo.svg, drawn as is. (ImageMagick's SVG renderer drops the
    gradients and washes the chevron out, so use cairosvg.)"""
    import cairosvg
    tmp = Path("/tmp/apl-logo.png")
    cairosvg.svg2png(url=str(ROOT / "assets/logo.svg"), write_to=str(tmp), output_width=px, output_height=px)
    return Image.open(tmp).convert("RGBA")


def gradient(w, h):
    img = Image.new("RGB", (w, h))
    px = img.load()
    for y in range(h):
        t = y / max(1, h - 1)
        row = tuple(int(BG2[i] * (1 - t) * 0.55 + BG1[i] * (0.45 + t * 0.55)) for i in range(3))
        for x in range(w):
            px[x, y] = row
    return img


def centered(draw, w, y, text, fnt, fill):
    box = draw.textbbox((0, 0), text, font=fnt, direction="rtl", language="ar")
    draw.text(((w - (box[2] - box[0])) // 2 - box[0], y), text, font=fnt, fill=fill,
              direction="rtl", language="ar")


def tall(scale):
    w, h = 164 * scale, 314 * scale
    img = gradient(w, h)
    mark = logo(96 * scale)
    img.paste(mark, ((w - mark.width) // 2, 40 * scale), mark)
    d = ImageDraw.Draw(img)
    d.text((w // 2, 160 * scale), "APL", font=latin(34 * scale), fill=INK, anchor="mt")
    centered(d, w, 205 * scale, "لغة عمار البرمجية", font(15 * scale), ACCENT)
    centered(d, w, 232 * scale, "برمجة بالعربي", font(12 * scale), MUTED)
    d.rectangle([w - 3 * scale, 0, w, h], fill=ACCENT)
    return img


def small(scale):
    w, h = 55 * scale, 58 * scale
    # The modern wizard draws this image on its white header: a dark tile looked like a black square.
    img = Image.new("RGB", (w, h), (255, 255, 255))
    mark = logo(48 * scale)
    img.paste(mark, ((w - mark.width) // 2, (h - mark.height) // 2), mark)
    return img


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    for scale, tag in ((1, "100"), (3 // 2 if False else 1.5, "150"), (2, "200")):
        s = scale
        w, h = int(164 * s), int(314 * s)
        big = tall(s) if float(s).is_integer() else tall(2).resize((w, h), Image.LANCZOS)
        big.save(OUT / f"wizard-{tag}.bmp")
        sw, sh = int(55 * s), int(58 * s)
        sm = small(s) if float(s).is_integer() else small(2).resize((sw, sh), Image.LANCZOS)
        sm.save(OUT / f"small-{tag}.bmp")
    print(sorted(p.name for p in OUT.iterdir()))
