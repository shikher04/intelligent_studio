#!/usr/bin/env python3
"""Draw a Reel's title on a clear 1080x1920 picture. extras.py runs this with a Python that has Pillow."""
import json, os, sys
from PIL import Image, ImageDraw, ImageFont

job = json.load(sys.stdin)
FONTS = [(f, 0) for f in job["fonts"]] + [
    ("/System/Library/Fonts/Supplemental/PTSerif.ttc", 2), ("/System/Library/Fonts/Supplemental/Georgia Bold.ttf", 0),
    ("/System/Library/Fonts/Supplemental/Times New Roman Bold.ttf", 0), ("/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf", 0), ("C:/Windows/Fonts/georgiab.ttf", 0), ("/usr/share/fonts/truetype/liberation/LiberationSerif-Bold.ttf", 0)]
path, index = next(((p, i) for p, i in FONTS if os.path.exists(p)), (None, 0))
if not path:
    sys.exit("no serif font found. Add one to reels.fonts in studio.json")
if path.endswith("PTSerif.ttc"):  # find the bold upright face, whatever its place in the file
    for i in range(6):
        try:
            if ImageFont.truetype(path, 20, index=i).getname()[1] == "Bold":
                index = i
        except OSError:
            break

img = Image.new("RGBA", (1080, 1920), (0, 0, 0, 0)); d = ImageDraw.Draw(img)

def wrap(text, font, width):
    lines = [""]
    for w in text.split():
        trial = (lines[-1] + " " + w).strip()
        if d.textlength(trial, font=font) <= width or not lines[-1]:
            lines[-1] = trial
        else:
            lines.append(w)
    return lines

for size in range(76, 34, -4):
    font = ImageFont.truetype(path, size, index=index); small = ImageFont.truetype(path, int(size * 0.72), index=index)
    lines = wrap(job["title"], font, 940); step = int(size * 1.22)
    height = step * len(lines) + (int(size * 0.95) if job["label"] else 0)
    if len(lines) <= 2 and height <= job["bottom"] - job["top"] and max(d.textlength(l, font=font) for l in lines) <= 960:
        break
y = job["top"] + (job["bottom"] - job["top"] - height) // 2 if job["bottom"] - job["top"] < 260 else job["bottom"] - height - 30
for l in lines:
    d.text((540, y), l, font=font, fill=job["colour"], anchor="ma", stroke_width=4, stroke_fill="#14100a"); y += step
if job["label"]:
    d.text((540, y), job["label"], font=small, fill="#ffffff", anchor="ma", stroke_width=3, stroke_fill="#14100a")
img.save(job["out"])
