"""Render a document's text to a PNG, like a scanned paper letter (needs Pillow)."""
import io
import random
import unicodedata

try:
    from PIL import Image, ImageDraw, ImageFont, ImageFilter
except ImportError:          # level-4 images need Pillow; the server logs a warning
    Image = None

FONTS = ["/Library/Fonts/Arial Unicode.ttf", "/System/Library/Fonts/Supplemental/Arial Unicode.ttf",
         "/System/Library/Fonts/Supplemental/Arial.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
         "C:/Windows/Fonts/arial.ttf"]
MIRROR = str.maketrans("()[]<>", ")(][><")


def _cls(ch):
    b = unicodedata.bidirectional(ch)
    return "R" if b in ("R", "AL") else ("L" if b in ("L", "EN", "AN") else "N")


def visual(line):
    """Poor man's bidi (no raqm): RTL paragraph, LTR runs kept, Hebrew runs reversed."""
    if not any(_cls(c) == "R" for c in line):
        return line, False
    cl = [_cls(c) for c in line]
    for i, c in enumerate(cl):
        if c == "N":
            j = i
            while j < len(cl) and cl[j] == "N":
                j += 1
            k = i
            while k >= 0 and cl[k] == "N":
                k -= 1
            left = cl[k] if k >= 0 else "R"
            right = cl[j] if j < len(cl) else "R"
            cl[i] = "L" if left == "L" and right == "L" else "R"
    runs = []
    for ch, c in zip(line, cl):
        if runs and runs[-1][0] == c:
            runs[-1][1].append(ch)
        else:
            runs.append([c, [ch]])
    out = []
    for c, chars in reversed(runs):
        out.append("".join(reversed(chars)).translate(MIRROR) if c == "R" else "".join(chars))
    return "".join(out), True


def available():
    return Image is not None


def render(text, seed):
    font = None
    for f in FONTS:
        try:
            font = ImageFont.truetype(f, 20)
            break
        except OSError:
            continue
    if font is None:
        font = ImageFont.load_default()
    lines = [visual(l) for l in text.replace("\t", "    ").split("\n")]
    lh, pad = 28, 40
    probe = ImageDraw.Draw(Image.new("L", (10, 10)))
    w = min(1500, max([int(probe.textlength(t, font=font)) for t, _ in lines] + [500]) + 2 * pad)
    h = lh * len(lines) + 2 * pad
    r = random.Random(seed)
    img = Image.new("L", (w, h), 244)
    d = ImageDraw.Draw(img)
    for i, (t, rtl) in enumerate(lines):
        tw = probe.textlength(t, font=font)
        d.text((w - pad - tw if rtl else pad, pad + i * lh), t, font=font, fill=28)
    for _ in range(w * h // 900):                       # scanner speckle
        d.point((r.randrange(w), r.randrange(h)), fill=r.randrange(120, 215))
    img = img.rotate(r.uniform(-0.8, 0.8), fillcolor=240, resample=Image.BICUBIC)
    img = img.filter(ImageFilter.GaussianBlur(0.5))
    buf = io.BytesIO()
    img.save(buf, "PNG")
    return buf.getvalue()
