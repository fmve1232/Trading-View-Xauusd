"""Draws the launcher icon (gold clock face) at each density. Run by build.sh."""
import math, os, sys
from PIL import Image, ImageDraw
out = sys.argv[1]
for dpi, px in {"mdpi": 48, "hdpi": 72, "xhdpi": 96, "xxhdpi": 144, "xxxhdpi": 192}.items():
    S = px * 4
    im = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.ellipse((S*.04, S*.04, S*.96, S*.96), fill=(14, 14, 16, 255), outline=(232, 184, 74, 255), width=int(S*.06))
    c = S / 2
    for i in range(12):
        a = i * math.pi / 6; r1, r2 = S*.34, S*(.29 if i % 3 else .25)
        d.line((c+r1*math.sin(a), c-r1*math.cos(a), c+r2*math.sin(a), c-r2*math.cos(a)), fill=(232, 184, 74, 255), width=int(S*.025))
    for ang, ln, w in ((300, .17, .05), (60, .25, .035)):
        a = math.radians(ang)
        d.line((c, c, c+S*ln*math.sin(a), c-S*ln*math.cos(a)), fill=(242, 242, 242, 255), width=int(S*w))
    d.ellipse((c-S*.04, c-S*.04, c+S*.04, c+S*.04), fill=(232, 184, 74, 255))
    os.makedirs(f"{out}/mipmap-{dpi}", exist_ok=True)
    im.resize((px, px), Image.LANCZOS).save(f"{out}/mipmap-{dpi}/ic_launcher.png", optimize=True)
