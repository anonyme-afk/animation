# -*- coding: utf-8 -*-
"""
make_contact_sheets.py — Planches-contact des images clés et de l'animation.

Usage : python scripts/make_contact_sheets.py
"""
import glob
import os
import subprocess

from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
STILLS = os.path.join(ROOT, "outputs", "stills", "heros")
CONTACT = os.path.join(ROOT, "outputs", "contact_sheets")
VIDEO = os.path.join(ROOT, "outputs", "video", "observateur_25s_1080p.mp4")
FRAMES = os.path.join(ROOT, "outputs", "frames_anim")


def _font(size):
    for name in ("segoeui.ttf", "arial.ttf", "DejaVuSans.ttf"):
        try:
            return ImageFont.truetype(name, size)
        except Exception:
            pass
    return ImageFont.load_default()


def _grid(items, cols, cell_w, cell_h, out_path, title, labels):
    rows = (len(items) + cols - 1) // cols
    pad, top = 18, 78
    W = cols * cell_w + (cols + 1) * pad
    H = top + rows * (cell_h + 40) + pad
    sheet = Image.new("RGB", (W, H), (8, 9, 16))
    d = ImageDraw.Draw(sheet)
    f_title = _font(34)
    f_lab = _font(20)
    d.text((pad, 18), title, fill=(235, 220, 255), font=f_title)
    for i, (im_path, lab) in enumerate(zip(items, labels)):
        r, c = divmod(i, cols)
        x = pad + c * (cell_w + pad)
        y = top + r * (cell_h + 40)
        im = Image.open(im_path).convert("RGB").resize((cell_w, cell_h), Image.LANCZOS)
        sheet.paste(im, (x, y))
        d.rectangle([x - 1, y - 1, x + cell_w, y + cell_h], outline=(70, 55, 110))
        d.text((x + 4, y + cell_h + 8), lab, fill=(200, 195, 225), font=f_lab)
    sheet.save(out_path, quality=92)
    print("CONTACT_OK", out_path, sheet.size)


def main():
    os.makedirs(CONTACT, exist_ok=True)
    heros = sorted(glob.glob(os.path.join(STILLS, "hero_f*.png")))
    labels = []
    for p in heros:
        fr = int(os.path.basename(p).split("_f")[1].split(".")[0])
        t = (fr - 1) / 24.0
        labels.append(f"f{fr:04d} — {t:4.1f} s")
    if heros:
        _grid(heros, 3, 620, 349, os.path.join(CONTACT, "planche_heros.jpg"),
              "L'Observateur — images clés 1920×1080 (Cycles)", labels)
    # planche de l'animation : 12 images extraites de la vidéo si ffmpeg dispo
    try:
        import imageio_ffmpeg
        ff = imageio_ffmpeg.get_ffmpeg_exe()
        if os.path.exists(VIDEO):
            tmp = os.path.join(CONTACT, "_tmp")
            os.makedirs(tmp, exist_ok=True)
            for k in range(12):
                t = k * 25.0 / 12.0 + 0.4
                outp = os.path.join(tmp, f"v_{k:02d}.jpg")
                subprocess.run([ff, "-y", "-loglevel", "error", "-ss", f"{t:.2f}", "-i", VIDEO,
                                "-frames:v", "1", "-q:v", "3", outp], check=True)
            items = [os.path.join(tmp, f"v_{k:02d}.jpg") for k in range(12)]
            labs = [f"t = {k * 25.0 / 12.0 + 0.4:4.1f} s" for k in range(12)]
            _grid(items, 4, 460, 259, os.path.join(CONTACT, "planche_animation.jpg"),
                  "L'Observateur — 25 s, 24 fps (extraits vidéo)", labs)
    except Exception as e:
        print("planche animation ignorée:", e)


if __name__ == "__main__":
    main()
