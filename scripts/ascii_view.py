# -*- coding: utf-8 -*-
"""ascii_view.py — Aperçu texte d'une image (luminance + teintes + couleurs moyennes).

Outil de contrôle qualité rapide en environnement sans affichage graphique.
Usage : python scripts/ascii_view.py image.png [largeur=96]
"""
import colorsys
import sys

from PIL import Image


def main():
    path = sys.argv[1]
    W = int(sys.argv[2]) if len(sys.argv) > 2 else 96
    im = Image.open(path).convert("RGB")
    w, h = im.size
    H = max(8, int(W * h / w * 0.45))
    sm = im.resize((W, H), Image.LANCZOS)
    px = sm.load()
    chars = " .:-=+*#%@"
    print(f"== {path} {w}x{h}  LUMINANCE")
    for y in range(H):
        print("".join(chars[min(9, int((sum(px[x, y]) / 3) / 256 * 10))] for x in range(W)))
    print("\nHUE MAP (r red/orange, y yellow, g green, c cyan, b blue, m magenta, w white, . grey/black)")

    def huechar(r, g, b):
        mx, mn = max(r, g, b), min(r, g, b)
        if mx < 22:
            return " "
        s = (mx - mn) / mx if mx else 0
        if s < 0.15:
            return "w" if mx > 180 else "."
        hh = colorsys.rgb_to_hsv(r / 255, g / 255, b / 255)[0] * 360
        if hh < 25 or hh >= 330:
            return "r"
        if hh < 70:
            return "y"
        if hh < 160:
            return "g"
        if hh < 200:
            return "c"
        if hh < 260:
            return "b"
        return "m"

    for y in range(H):
        print("".join(huechar(*px[x, y]) for x in range(W)))
    print("\nRegion mean RGB (grille 4x3) :")
    for j in range(3):
        row = []
        for i in range(4):
            box = (i * w // 4, j * h // 3, (i + 1) * w // 4, (j + 1) * h // 3)
            row.append(str(im.crop(box).resize((1, 1), Image.BOX).getpixel((0, 0))))
        print(" | ".join(row))


if __name__ == "__main__":
    main()
