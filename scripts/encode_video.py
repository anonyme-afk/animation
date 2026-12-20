# -*- coding: utf-8 -*-
"""
encode_video.py — Assemble les images rendues en vidéo 1920x1080 / 24 fps.

Étapes (ffmpeg via imageio-ffmpeg) :
  1. lecture des images f_0001.png… à `--fps-in` (12 ou 24) ;
  2. interpolation à 24 fps (minterpolate) si fps-in < 24 ;
  3. suréchantillonnage Lanczos vers 1920x1080 + léger renforcement ;
  4. encodage H.264 (yuv420p, CRF 18, faststart).

Usage :
  python scripts/encode_video.py --frames outputs/frames_anim --fps-in 12 \
      --out outputs/video/observateur_25s_1080p.mp4
"""
import argparse
import os
import shutil
import subprocess
import sys
import tempfile

import imageio_ffmpeg


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--frames", default="outputs/frames_anim")
    ap.add_argument("--fps-in", type=float, default=12.0)
    ap.add_argument("--fps-out", type=float, default=24.0)
    ap.add_argument("--out", default="outputs/video/observateur_25s_1080p.mp4")
    ap.add_argument("--width", type=int, default=1920)
    ap.add_argument("--height", type=int, default=1080)
    ap.add_argument("--crf", type=int, default=18)
    ap.add_argument("--no-interp", action="store_true")
    ap.add_argument("--sharpen", type=float, default=0.0)
    a = ap.parse_args()

    ff = imageio_ffmpeg.get_ffmpeg_exe()
    frames = os.path.abspath(a.frames)
    out = os.path.abspath(a.out)
    os.makedirs(os.path.dirname(out), exist_ok=True)
    first = os.path.join(frames, "f_0001.png")
    if not os.path.exists(first):
        sys.exit(f"Image introuvable : {first}")

    vf = []
    if not a.no_interp and a.fps_in < a.fps_out - 0.01:
        vf.append(f"minterpolate=fps={a.fps_out:g}:mi_mode=mci:mc_mode=aobmc:"
                  f"me_mode=bidir:vsbmc=1")
    else:
        vf.append(f"fps={a.fps_out:g}")
    vf.append(f"scale={a.width}:{a.height}:flags=lanczos")
    if a.sharpen > 0:
        vf.append(f"unsharp=5:5:{a.sharpen}:5:5:0.0")
    vf.append("format=yuv420p")

    cmd = [
        ff, "-y", "-hide_banner", "-loglevel", "warning",
        "-framerate", f"{a.fps_in:g}", "-start_number", "1",
        "-i", os.path.join(frames, "f_%04d.png"),
        "-vf", ",".join(vf),
        "-r", f"{a.fps_out:g}",
        "-c:v", "libx264", "-preset", "medium", "-crf", str(a.crf),
        "-profile:v", "high", "-level", "4.2", "-pix_fmt", "yuv420p",
        "-movflags", "+faststart", "-an", out,
    ]
    print(" ".join(cmd), flush=True)
    subprocess.check_call(cmd)
    print("VIDEO_OK", out, os.path.getsize(out) / 1e6, "Mo", flush=True)


if __name__ == "__main__":
    main()
