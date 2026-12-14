"""Cut a cartoon character out of a plain white background.

usage: python cutout.py in.png out.png [--holes 2000]

Works on images with a thick dark outline (the style the skill's prompt asks for).
The white around the figure is removed by growing from the image edges. White
areas fully inside the outline stay (eyes, shoe soles), except ones larger than
--holes pixels, which are gaps such as the space between an arm and the body.
Check the result on footage: raise --holes if a shoe or eye goes clear, lower it
if a gap stays white.
"""
import sys
import numpy as np
from PIL import Image, ImageFilter


def grow(seed, allowed):
    while True:
        g = seed.copy()
        g[1:] |= seed[:-1]; g[:-1] |= seed[1:]; g[:, 1:] |= seed[:, :-1]; g[:, :-1] |= seed[:, 1:]
        g &= allowed
        if (g == seed).all():
            return seed
        seed = g


argv = sys.argv[1:]
src, dst = argv[0], argv[1]
holes = int(argv[argv.index("--holes") + 1]) if "--holes" in argv else 2000
im = Image.open(src).convert("RGB")
a = np.asarray(im).astype(int)
light = (a.min(axis=2) > 225) & (a.max(axis=2) - a.min(axis=2) < 25)
bg = np.zeros_like(light)
bg[0], bg[-1], bg[:, 0], bg[:, -1] = light[0], light[-1], light[:, 0], light[:, -1]
bg = grow(bg, light)
rest = light & ~bg
while rest.any():
    y, x = np.argwhere(rest)[0]
    seed = np.zeros_like(rest)
    seed[y, x] = True
    part = grow(seed, light)
    rest &= ~part
    if part.sum() > holes:
        bg |= part
alpha = Image.fromarray(np.where(bg, 0, 255).astype(np.uint8))
alpha = alpha.filter(ImageFilter.MinFilter(3)).filter(ImageFilter.GaussianBlur(0.8))
out = im.convert("RGBA")
out.putalpha(alpha)
out = out.crop(alpha.point(lambda v: 255 if v > 20 else 0).getbbox())
out.save(dst)
print(dst, out.size)
