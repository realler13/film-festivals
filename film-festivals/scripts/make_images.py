#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# dependencies = ["numpy<2.2", "opencv-python-headless", "pillow"]
# ///
"""Festival stills, posters, banners and frames at each festival's spec, from exact frames of the master or from
photos in a folder the filmmaker names. Nothing is generated: every pixel comes from the film or the photo.

  python3 make_images.py images.json --out 13-final/launch/out/festival/images
  python3 make_images.py images.json --out <dir> --only stills-300dpi        # one set
  python3 make_images.py images.json --check <dir>                          # verify files against the record

Data (templates/images.json):
  master, fps          the master (relative to images.json) and its frame rate; frames are zero-based
  photo_folder         optional: a folder of the filmmaker's own photos (only this folder is read, never a photo
                       library); a source {"photo": "name.jpg"} is read from it
  sources              {"<name>": {"frame": 144} | {"photo": "x.jpg"}, optional "crop": [x, y, w, h]}
  sets                 [{"name", "size": [W, H], "dpi": 300, "max_mb": 3, "quality": 95, "fit": "cover" | "crop",
                         "sources": [names]}]: one file per source, <slug>-<source>-<W>x<H>[-<dpi>dpi].jpg
  posters              [{"name", "source", "size": [2000, 3000], "x": 1200 (left edge of a full-height crop of the
                         poster's ratio), "darken_from": 1750, "darken": 0.82, "title": {"image": "wordmark.svg" |
                         "text", "font", "width", "top", "colour"}, "lines": [{"text", "font", "size", "colour",
                         "gap"}]}]: words are the film's own type; no logo, no tool names
DPI is written into the JPEG (JFIF density) and read back; a file over max_mb is written again at a lower quality
(down to 80, then it stops). A crop smaller than the output is enlarged with Lanczos, and the factor is recorded as
enlarged_by: a festival's minimum size is then met by enlargement, and the record says so (no hidden upscaling).
Never replaces a file. The record (<out>/images-record.json) holds every file's size, dpi, quality, source frame or
photo, enlarged_by and SHA-256.
Needs ffmpeg, ffprobe, numpy, opencv-python-headless and pillow (or `uv run`); rsvg-convert for an SVG wordmark.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import tempfile
from functools import lru_cache
from pathlib import Path

try:   # needed to make pictures; --help (and --check) run without them
    import cv2
    import numpy as np
    from PIL import Image, ImageDraw, ImageFont
    MISSING = ""
except ImportError as e:
    MISSING = e.name

HI_RGB = "flags=lanczos+accurate_rnd+full_chroma_int:in_color_matrix=bt709:in_range=tv"
D: dict = {}
BASE = Path(".")


def probe(path: Path):
    out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height",
                          "-of", "json", str(path)], capture_output=True, text=True, check=True).stdout
    s = json.loads(out)["streams"][0]
    return s["width"], s["height"]


@lru_cache(maxsize=16)
def frame(n: int) -> np.ndarray:
    """Film frame n (zero-based) of the master, RGB uint8, decoded exactly."""
    m = BASE / D["master"]
    W, H = probe(m)
    raw = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{(n - 0.5) / D.get('fps', 30):.6f}", "-i", str(m),
                          "-frames:v", "1", "-vf", f"scale={HI_RGB},format=rgb24", "-f", "rawvideo", "-pix_fmt", "rgb24",
                          "-"], capture_output=True, check=True).stdout
    if len(raw) != W * H * 3:
        raise SystemExit(f"frame {n}: {len(raw)} bytes, not a {W}x{H} frame")
    return np.frombuffer(raw, np.uint8).reshape(H, W, 3)


def source(name: str):
    """(RGB array, provenance) of a named source, with its crop."""
    s = D["sources"][name]
    if "frame" in s:
        img, prov = frame(s["frame"]), {"frame": s["frame"]}
    else:
        folder = (BASE / D["photo_folder"]).resolve()
        p = (folder / s["photo"]).resolve()
        if folder not in p.parents:
            raise SystemExit(f"{name}: photos are read only from photo_folder")
        img, prov = np.asarray(Image.open(p).convert("RGB")), {"photo": s["photo"]}
    if s.get("crop"):
        x, y, w, h = s["crop"]
        img = img[y:y + h, x:x + w]
        prov["crop"] = s["crop"]
    return img, prov


def fit(img: np.ndarray, W: int, H: int, how: str):
    """Resize to W x H. 'cover' crops the centre to the target ratio first; 'crop' needs the ratio already right."""
    h, w = img.shape[:2]
    if how == "cover" and abs(w / h - W / H) > 1e-3:
        if w / h > W / H:
            nw = round(h * W / H); x = (w - nw) // 2; img = img[:, x:x + nw]
        else:
            nh = round(w * H / W); y = (h - nh) // 2; img = img[y:y + nh]
        h, w = img.shape[:2]
    elif abs(w / h - W / H) > 1e-3:
        raise SystemExit(f"a {w}x{h} crop does not have the ratio of {W}x{H}")
    k = W / w
    if (w, h) == (W, H):
        return img.astype(np.float32), 1.0
    out = cv2.resize(img.astype(np.float32), (W, H), interpolation=cv2.INTER_LANCZOS4 if k > 1 else cv2.INTER_AREA)
    return np.clip(out, 0, 255), round(k, 4)


def text_alpha(text: str, font: str, size: int) -> np.ndarray:
    f = ImageFont.truetype(str(BASE / font), size * 2)
    w = int(f.getlength(text)) + size * 2; h = size * 4
    im = Image.new("L", (w, h), 0); ImageDraw.Draw(im).text((size, size), text, font=f, fill=255)
    a = np.asarray(im, np.float32) / 255
    ys, xs = np.nonzero(a > 0.01)
    a = a[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
    return cv2.resize(a, (round(a.shape[1] / 2), round(a.shape[0] / 2)), interpolation=cv2.INTER_AREA)


def image_alpha(path: str, width: int) -> np.ndarray:
    p = BASE / path
    with tempfile.TemporaryDirectory() as t:
        if p.suffix.lower() == ".svg":
            png = Path(t) / "w.png"
            subprocess.run(["rsvg-convert", "-w", "4000", str(p), "-o", str(png)], check=True)
            p = png
        a = np.asarray(Image.open(p).convert("RGBA"), np.float32)[..., 3] / 255
    ys, xs = np.nonzero(a > 0.01)
    a = a[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
    return cv2.resize(a, (width, max(1, round(a.shape[0] * width / a.shape[1]))), interpolation=cv2.INTER_AREA)


def place(img, a, cx, top, colour, shadow=0.55):
    h, w = a.shape; x = int(cx - w / 2)
    A = np.zeros(img.shape[:2], np.float32); A[top:top + h, x:x + w] = a
    r = max(4, int(h * 0.12))
    sh = np.roll(cv2.GaussianBlur(A, (0, 0), r), (r // 2, r // 3), (0, 1))
    img = img * (1 - shadow * np.clip(sh * 1.4, 0, 1))[..., None]
    return img * (1 - A[..., None]) + np.float32(colour) * A[..., None]


def darken_bottom(img, start, k):
    ys = np.arange(img.shape[0], dtype=np.float32)
    g = np.clip((ys - start) / (img.shape[0] - start), 0, 1) ** 1.2
    return img * (1 - k * g)[:, None, None]


def poster(p: dict):
    W, H = p["size"]
    img, prov = source(p["source"])
    h = img.shape[0]; cw = round(h * W / H)
    x = p.get("x", (img.shape[1] - cw) // 2)
    img, k = fit(img[:, x:x + cw], W, H, "crop")
    prov["poster_crop_x"] = x
    if p.get("darken"):
        img = darken_bottom(img, p.get("darken_from", int(H * 0.58)), p["darken"])
    y = None
    t = p.get("title")
    if t:
        a = image_alpha(t["image"], t["width"]) if "image" in t else text_alpha(t["text"], t["font"], t["size"])
        img = place(img, a, W / 2, t["top"], t.get("colour", [255, 255, 255]))
        y = t["top"] + a.shape[0]
    for ln in p.get("lines", []):
        a = text_alpha(ln["text"], ln["font"], ln["size"])
        y = (y or int(H * 0.85)) + ln.get("gap", 60)
        img = place(img, a, W / 2, y, ln.get("colour", [239, 235, 221]), 0.5)
        y += a.shape[0]
    return img, k, prov


def save_jpeg(img: np.ndarray, path: Path, quality: int, dpi, max_mb):
    if path.exists():
        raise SystemExit(f"exists, not replaced: {path}")
    im = Image.fromarray(np.clip(img + 0.5, 0, 255).astype(np.uint8))
    q = quality
    while True:
        tmp = path.with_name(path.name + ".part")   # ends in .part, so freeze.sh skips it
        kw = {"quality": q, "format": "JPEG"}
        if dpi:
            kw["dpi"] = (dpi, dpi)
        im.save(tmp, **kw)
        if not max_mb or tmp.stat().st_size <= max_mb * 1_000_000:
            break
        if q <= 80:
            tmp.unlink()
            raise SystemExit(f"{path.name}: over {max_mb} MB even at quality 80; use a smaller size")
        q -= 3
    os.replace(tmp, path)
    got = Image.open(path).info.get("dpi")
    if dpi and (not got or round(got[0]) != dpi):
        raise SystemExit(f"{path.name}: dpi reads back as {got}, not {dpi}")
    return q


def main():
    global D, BASE
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("data", type=Path)
    ap.add_argument("--out", type=Path)
    ap.add_argument("--only", nargs="*", help="only these sets or posters, by name")
    ap.add_argument("--check", type=Path, help="verify the files in this folder against its record")
    a = ap.parse_args()
    D = json.loads(a.data.read_text(encoding="utf-8"))
    BASE = a.data.resolve().parent
    if a.check:
        rec = json.loads((a.check / "images-record.json").read_text())
        bad = [n for n, r in rec["files"].items() if hashlib.sha256((a.check / n).read_bytes()).hexdigest() != r["sha256"]]
        print("all files match their record" if not bad else f"differ from the record: {bad}")
        raise SystemExit(1 if bad else 0)
    if not a.out:
        raise SystemExit("give --out")
    if MISSING:
        raise SystemExit(f"missing Python module {MISSING}: pip install 'numpy<2.2' opencv-python-headless pillow, or run it with uv run")
    a.out.mkdir(parents=True, exist_ok=True)
    slug = D.get("slug", "film")
    recp = a.out / "images-record.json"
    rec = json.loads(recp.read_text()) if recp.exists() else {"files": {}}
    for s in D.get("sets", []):
        if a.only and s["name"] not in a.only:
            continue
        W, H = s["size"]
        for name in s["sources"]:
            img, prov = source(name)
            img, k = fit(img, W, H, s.get("fit", "cover"))
            fn = f"{slug}-{name}-{W}x{H}" + (f"-{s['dpi']}dpi" if s.get("dpi") else "") + ".jpg"
            p = a.out / s["name"] / fn
            p.parent.mkdir(parents=True, exist_ok=True)
            q = save_jpeg(img, p, s.get("quality", 92), s.get("dpi"), s.get("max_mb"))
            rec["files"][f"{s['name']}/{fn}"] = {"set": s["name"], "size": [W, H], "dpi": s.get("dpi"), "quality": q,
                                                 "bytes": p.stat().st_size, "enlarged_by": k if k > 1 else None, **prov,
                                                 "sha256": hashlib.sha256(p.read_bytes()).hexdigest()}
            print(f"{s['name']}/{fn}", p.stat().st_size, f"enlarged {k}x" if k > 1 else "")
    for pp in D.get("posters", []):
        if a.only and pp["name"] not in a.only:
            continue
        img, k, prov = poster(pp)
        W, H = pp["size"]
        fn = f"{slug}-{pp['name']}-{W}x{H}.jpg"
        p = a.out / "posters" / fn
        p.parent.mkdir(parents=True, exist_ok=True)
        q = save_jpeg(img, p, pp.get("quality", 93), pp.get("dpi"), pp.get("max_mb"))
        rec["files"][f"posters/{fn}"] = {"set": "posters", "size": [W, H], "quality": q, "bytes": p.stat().st_size,
                                         "enlarged_by": k if k > 1 else None, **prov, "sha256": hashlib.sha256(p.read_bytes()).hexdigest()}
        print(f"posters/{fn}", p.stat().st_size, f"enlarged {k}x" if k > 1 else "")
    rec["_about"] = "Written by make_images.py: every file's set, size, dpi, quality, source and SHA-256; enlarged_by when a crop was enlarged."
    rec["data"] = a.data.name
    recp.write_text(json.dumps(rec, indent=1, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    main()
