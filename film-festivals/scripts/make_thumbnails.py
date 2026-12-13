#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# dependencies = ["numpy<2.2", "opencv-python-headless", "pillow"]
# ///
"""Festival thumbnails (and logo versions for YouTube) from exact frames of the master: no generated pixels.

Every picture is one real frame of the master, decoded exactly (BT.709 TV range, accurate scaling flags), cropped
to 16:9 and resized to the master's size. A variant may add words in the film's own type, fitted into a box, over a
soft dark gradient on the words' side, with a soft shadow: a line or lines of text in a font file, or a wordmark
from an image (PNG with alpha, or SVG through rsvg-convert). "none" is the clean picture.

  python3 make_thumbnails.py thumbnails.json --out 13-final/launch/out/festival/thumbs
      clean festival versions by default, add words with --variants KEY: <slug>-festival-thumb-<n>-<shot>-<clean|variant>-<W>x<H>.jpg at every size in
      "festival_sizes" (default 1920x1080 and the master's size), JPEG quality 92 (--quality)
  python3 make_thumbnails.py thumbnails.json --out 13-final/launch/out/thumbs --youtube --ver v01
      YouTube versions with the logo: thumb-<n>-<shot>-<variant>-<ver>.jpg (1280x720, under 2 MB) and .png (full size)
  --only 1 3      only those options;   --variants none en   only those variants

Data (templates/thumbnails.json): master (relative to the data file), fps, colour, variants (key, and either
"text"/"lines" with "font" and "pitch", or "image"), options (n, shot, frame (zero-based film frame), crop
[x, y, width] in master pixels (height = width x 9/16), words [x0, y0, x1, y1] in output pixels, shade [side,
strength], logo [x, y, width] for --youtube). Choose frames by looking at 1:1 face crops: eyes open, no blink, no
mid-word mouth, no motion blur.

Never replaces a file. Writes a record beside the files (<out>/thumbs-record.json, or thumbs-<ver>.json) with every
file's SHA-256, the data file's and the master's. Needs ffmpeg, ffprobe, numpy,
opencv-python-headless and pillow (or `uv run`); rsvg-convert for an SVG wordmark or logo.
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
W = H = 0


def probe(path: Path):
    out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height",
                          "-of", "json", str(path)], capture_output=True, text=True, check=True).stdout
    s = json.loads(out)["streams"][0]
    return s["width"], s["height"]


@lru_cache(maxsize=8)
def frame(n: int) -> np.ndarray:
    """Film frame n (zero-based) of the master, RGB uint8, decoded exactly (input seek to the frame's middle)."""
    fps = D.get("fps", 30)
    raw = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{(n - 0.5) / fps:.6f}", "-i", str(BASE / D["master"]),
                          "-frames:v", "1", "-vf", f"scale={HI_RGB},format=rgb24", "-f", "rawvideo",
                          "-pix_fmt", "rgb24", "-"], capture_output=True, check=True).stdout
    if len(raw) != W * H * 3:
        raise SystemExit(f"frame {n}: {len(raw)} bytes, not a {W}x{H} frame")
    return np.frombuffer(raw, np.uint8).reshape(H, W, 3)


def picture(o: dict) -> np.ndarray:
    x, y, w = o["crop"]; h = w * 9 // 16
    if w * 9 % 16 or x + w > W or y + h > H:
        raise SystemExit(f"option {o['n']}: crop {o['crop']} is not a 16:9 box inside the frame")
    img = frame(o["frame"])[y:y + h, x:x + w].astype(np.float32)
    if w != W:
        img = cv2.resize(img, (W, H), interpolation=cv2.INTER_LANCZOS4 if w < W else cv2.INTER_AREA)
    return np.clip(img, 0, 255)


def shade(img: np.ndarray, o: dict) -> np.ndarray:
    side, k = o["shade"]
    x0, y0, x1, y1 = o["words"]
    xs = np.arange(W, dtype=np.float32)[None, :]; ys = np.arange(H, dtype=np.float32)[:, None]
    if side == "left":
        g = np.clip(1 - xs / (x1 + 450), 0, 1) ** 1.3 * np.ones_like(ys)
    elif side == "right":
        g = np.clip(1 - (W - xs) / (W - x0 + 450), 0, 1) ** 1.3 * np.ones_like(ys)
    else:                                       # an ellipse round the words' box
        cx, cy, rx, ry = (x0 + x1) / 2, (y0 + y1) / 2, (x1 - x0) / 2 + 420, (y1 - y0) / 2 + 380
        g = np.clip(1 - np.sqrt(((xs - cx) / rx) ** 2 + ((ys - cy) / ry) ** 2), 0, 1) ** 0.8
    return img * (1 - k * g)[..., None]


def _fit(a: np.ndarray, box) -> np.ndarray:
    """Coverage `a` centred in box on a full-size canvas."""
    x0, y0, x1, y1 = box
    h, w = a.shape
    cx, cy = int(round((x0 + x1) / 2 - w / 2)), int(round((y0 + y1) / 2 - h / 2))
    A = np.zeros((H, W), np.float32)
    A[cy:cy + h, cx:cx + w] = a
    return A


def _draw(lines, font, pitch: float, ss: int = 2) -> np.ndarray:
    """Lines of text (top to bottom) as tight coverage, drawn at ss x and reduced."""
    asc, desc = font.getmetrics()
    lh = int(round(font.size * pitch))
    w = int(max(font.getlength(s) for s in lines)) + font.size
    h = lh * (len(lines) - 1) + asc + desc + font.size
    im = Image.new("L", (w, h), 0); d = ImageDraw.Draw(im)
    for i, s in enumerate(lines):
        d.text((font.size // 2, font.size // 2 + i * lh), s, font=font, fill=255)
    a = np.asarray(im, np.float32) / 255
    ys, xs = np.nonzero(a > 0.01)
    a = a[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
    return cv2.resize(a, (max(1, round(a.shape[1] / ss)), max(1, round(a.shape[0] / ss))), interpolation=cv2.INTER_AREA)


def _fitted(make, box) -> np.ndarray:
    """make(size) -> coverage; the largest size whose ink fits the box."""
    bw, bh = box[2] - box[0], box[3] - box[1]
    a = make(400)
    s = 400 * min(bw / a.shape[1], bh / a.shape[0])
    a = make(int(s))
    while a.shape[1] > bw or a.shape[0] > bh:
        s *= 0.98; a = make(int(s))
    return _fit(a, box)


@lru_cache(maxsize=4)
def image_alpha(path: str) -> np.ndarray:
    """A wordmark's coverage (0..1) at its own size: the alpha of a PNG, or of an SVG rendered 4000 px wide."""
    p = BASE / path
    if p.suffix.lower() == ".svg":
        with tempfile.TemporaryDirectory() as t:
            png = Path(t) / "w.png"
            subprocess.run(["rsvg-convert", "-w", "4000", str(p), "-o", str(png)], check=True)
            im = Image.open(png).convert("RGBA")
    else:
        im = Image.open(p).convert("RGBA")
    a = np.asarray(im, np.float32)[..., 3] / 255
    ys, xs = np.nonzero(a > 0.01)
    return a[ys.min():ys.max() + 1, xs.min():xs.max() + 1]


def words(v: dict, box) -> np.ndarray:
    if "image" in v:
        M = image_alpha(v["image"])
        bw, bh = box[2] - box[0], box[3] - box[1]
        def at(width):
            h = max(1, int(round(M.shape[0] * width / M.shape[1])))
            return cv2.resize(M, (max(1, int(round(width))), h), interpolation=cv2.INTER_AREA)
        a = at(bw)
        if a.shape[0] > bh:
            a = at(bw * bh / a.shape[0])
        return _fit(a, box)
    lines = v.get("lines") or ([*v["text"]] if v.get("vertical") else [v["text"]])

    def make(size):
        return _draw(lines, ImageFont.truetype(str(BASE / v["font"]), size * 2), v.get("pitch", 1.1))
    return _fitted(make, box)


def put(img: np.ndarray, A: np.ndarray, colour) -> np.ndarray:
    """Coverage A in `colour` over img, with a soft dark shadow under it."""
    r = max(6, int(A.sum() ** 0.5 * 0.012))
    sh = cv2.GaussianBlur(A, (0, 0), r)
    sh = np.roll(sh, (r // 2, r // 3), (0, 1))
    img = img * (1 - 0.6 * np.clip(sh * 1.4, 0, 1))[..., None]
    return img * (1 - A[..., None]) + np.float32(colour) * A[..., None]


@lru_cache(maxsize=4)
def logo_rgba(width: int) -> np.ndarray:
    with tempfile.TemporaryDirectory() as t:
        p = Path(t) / "logo.png"
        subprocess.run(["rsvg-convert", "-w", str(width), str(BASE / D["logo"]), "-o", str(p)], check=True)
        return np.asarray(Image.open(p).convert("RGBA"), np.float32)


def put_logo(img: np.ndarray, spec) -> np.ndarray:
    x, y, w = spec
    L = logo_rgba(w); h = L.shape[0]
    a = L[..., 3:] / 255
    canvas = np.zeros((H, W), np.float32); canvas[y:y + h, x:x + w] = a[..., 0]
    sh = np.roll(cv2.GaussianBlur(canvas, (0, 0), 14), (10, 8), (0, 1))
    img = img * (1 - 0.5 * sh)[..., None]
    img[y:y + h, x:x + w] = img[y:y + h, x:x + w] * (1 - a) + L[..., :3] * a
    return img


def compose(o: dict, vkey: str, logo: bool) -> np.ndarray:
    img = picture(o)
    if vkey != "none":
        v = next(x for x in D["variants"] if x["key"] == vkey)
        img = shade(img, o)
        img = put(img, words(v, o["words"]), v.get("colour", D.get("colour", [255, 255, 255])))
    if logo:
        img = put_logo(img, o["logo"])
    return np.clip(img + 0.5, 0, 255).astype(np.uint8)


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def save(im: Image.Image, p: Path, **kw) -> dict:
    if p.exists():
        raise SystemExit(f"exists, not replaced: {p}")
    tmp = p.with_name(p.name + ".part")   # ends in .part, so freeze.sh skips it
    im.save(tmp, format=Image.registered_extensions()[p.suffix.lower()], **kw)
    os.replace(tmp, p)
    print(p.name, p.stat().st_size)
    return {"file": p.name, "bytes": p.stat().st_size, "sha256": sha(p)}


def main() -> None:
    global D, BASE, W, H
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("data", type=Path, help="thumbnails.json")
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--youtube", action="store_true", help="the logo versions: 1280x720 JPEG and a full-size PNG")
    ap.add_argument("--ver", default="v01", help="with --youtube: the version in the names")
    ap.add_argument("--only", type=int, nargs="*")
    ap.add_argument("--variants", nargs="*")
    ap.add_argument("--quality", type=int, default=92, help="JPEG quality (default 92)")
    a = ap.parse_args()
    if MISSING:
        raise SystemExit(f"missing Python module {MISSING}: pip install 'numpy<2.2' opencv-python-headless pillow, or run it with uv run")
    D = json.loads(a.data.read_text(encoding="utf-8"))
    BASE = a.data.resolve().parent
    W, H = probe(BASE / D["master"])
    keys = a.variants or ["none"]
    if a.youtube and not a.variants:
        keys += [v["key"] for v in D.get("variants", []) if v["key"] != "none"]
    a.out.mkdir(parents=True, exist_ok=True)
    slug = D.get("slug", "film")
    files = {}
    for o in D["options"]:
        if a.only and o["n"] not in a.only:
            continue
        for v in keys:
            img = Image.fromarray(compose(o, v, a.youtube))
            if a.youtube:
                stem = f"thumb-{o['n']}-{o['shot']}-{v}-{a.ver}"
                files[stem + ".jpg"] = save(img.resize((1280, 720), Image.LANCZOS), a.out / f"{stem}.jpg", quality=a.quality)
                if files[stem + ".jpg"]["bytes"] >= 2_000_000:
                    raise SystemExit(f"{stem}.jpg reaches the local 2 MB target")
                files[stem + ".png"] = save(img, a.out / f"{stem}.png", compress_level=6)
            else:
                for w, h in [tuple(s) for s in D.get("festival_sizes", [[1920, 1080], [W, H]])]:
                    name = f"{slug}-festival-thumb-{o['n']}-{o['shot']}-{'clean' if v == 'none' else v}-{w}x{h}.jpg"
                    files[name] = save(img if (w, h) == (W, H) else img.resize((w, h), Image.LANCZOS), a.out / name, quality=a.quality)
    rec = a.out / (f"thumbs-{a.ver}.json" if a.youtube else "thumbs-record.json")
    old = json.loads(rec.read_text()) if rec.exists() else {"files": {}}
    old["files"].update(files)
    old.update({"_about": "Written by make_thumbnails.py: every file's SHA-256, the data file's and the master's.",
                "data": str(a.data.name), "dataSha256": sha(a.data), "master": D["master"],
                "masterSha256": D.get("master_sha256", "not recorded (give master_sha256 in the data to skip hashing a large file)")})
    rec.write_text(json.dumps(old, indent=1, ensure_ascii=False) + "\n")
    print(f"{len(files)} files in {a.out}; record {rec.name}")


if __name__ == "__main__":
    main()
