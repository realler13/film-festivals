#!/usr/bin/env python3
"""A festival dialogue list as a PDF, made from the film's caption file (SRT or WebVTT).

Some festivals ask for "the complete film dialogue" or a dialogue list for subtitling. This makes one from the
caption track the film already ships: a header (title, what kind of lines they are, the timecode convention, the cue
count), then one row per cue with its number, in and out timecodes and text. With --translation a second caption
file (same cues, same timings: check it first with check_subs_translation.py) adds a column, for festivals that
want the original and an English (or other) version side by side.

  python3 make_dialogue_list.py 13-final/master/out/<slug>.en.srt --title "<Title>" \
      --intro "Music video, 3:11. Original language: English (sung). No spoken dialogue." \
      --out 13-final/launch/out/festival/<slug>-dialogue-list-en.pdf
  python3 make_dialogue_list.py film.ja.srt --translation film.en.srt --lang-a Japanese --lang-b English ...
  --html-only    write the HTML beside the PDF name and stop (to look at it in a browser first)
  --skip-music   leave out cues that are only a sound tag such as [Music]

Writes the HTML beside the PDF (same name, .html) and prints the page count. Never overwrites an existing PDF.
Needs chromium (or chromium-browser, google-chrome) for the PDF; pdfinfo to count pages. Standard library otherwise.
"""
from __future__ import annotations

import argparse
import datetime as dt
import html
import re
import shutil
import subprocess
import sys
from pathlib import Path
from zoneinfo import ZoneInfo

TC = re.compile(r"(?:(\d{1,2}):)?(\d{2}):(\d{2})[,.](\d{3})\s*-->\s*(?:(\d{1,2}):)?(\d{2}):(\d{2})[,.](\d{3})")  # WebVTT hours optional


def cues(path: Path):
    """[(start_ms, end_ms, text)] from an SRT or WebVTT file (cue numbers, NOTE blocks and tags dropped)."""
    out = []
    for block in re.split(r"\n\s*\n", path.read_text(encoding="utf-8-sig").replace("\r\n", "\n")):
        lines = block.strip().split("\n")
        for i, ln in enumerate(lines):
            m = TC.search(ln)
            if m:
                g = [int(x or 0) for x in m.groups()]
                s = ((g[0] * 60 + g[1]) * 60 + g[2]) * 1000 + g[3]
                e = ((g[4] * 60 + g[5]) * 60 + g[6]) * 1000 + g[7]
                text = " ".join(re.sub(r"<[^>]+>", "", x).strip() for x in lines[i + 1:] if x.strip())
                out.append((s, e, text))
                break
    if not out:
        raise SystemExit(f"{path}: no cues found (not SRT or WebVTT?)")
    return out


def tc(ms: int) -> str:
    h, ms = divmod(ms, 3_600_000); m, ms = divmod(ms, 60_000); s, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s:02d}.{ms:03d}"


def chromium():
    for c in ("chromium", "chromium-browser", "google-chrome", "google-chrome-stable"):
        if shutil.which(c):
            return c
    sys.exit("no chromium on PATH (needed for the PDF; use --html-only to stop at the HTML)")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("captions", type=Path)
    ap.add_argument("--title", required=True)
    ap.add_argument("--intro", default="", help="one paragraph under the title: form, runtime, language, kind of lines")
    ap.add_argument("--translation", type=Path, help="a second caption file with the same cues, as a second column")
    ap.add_argument("--lang-a", default="Text"); ap.add_argument("--lang-b", default="Translation")
    ap.add_argument("--skip-music", action="store_true")
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--html-only", action="store_true")
    a = ap.parse_args()
    A = cues(a.captions)
    B = cues(a.translation) if a.translation else None
    if B is not None:
        if len(A) != len(B):
            sys.exit(f"{a.translation.name} has {len(B)} cues, {a.captions.name} has {len(A)}: run check_subs_translation.py")
        bad = [i + 1 for i, (x, y) in enumerate(zip(A, B)) if x[:2] != y[:2]]
        if bad:
            sys.exit(f"timings differ at cues {bad[:10]}: run check_subs_translation.py")
    rows = []
    for i, (s, e, t) in enumerate(A):
        if a.skip_music and re.fullmatch(r"\[[^\]]+\]", t):
            continue
        cells = [str(i + 1), tc(s), tc(e), html.escape(t)] + ([html.escape(B[i][2])] if B else [])
        rows.append("<tr>" + "".join(f"<td>{c}</td>" for c in cells) + "</tr>")
    heads = ["#", "In", "Out", html.escape(a.lang_a)] + ([html.escape(a.lang_b)] if B else [])
    built = f"{dt.datetime.now(ZoneInfo('America/Los_Angeles')):%Y-%m-%d %H:%M} PT"   # in the metadata and printed
    page = f"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><meta name="built" content="{built}"><meta name="audience" content="print"><title>{html.escape(a.title)}: dialogue list</title><style>
@page{{size:A4;margin:16mm 15mm}}body{{font:10.5pt/1.4 "Helvetica Neue",Arial,"Noto Sans",sans-serif;color:#111}}
h1{{font-size:18pt;margin:0 0 3mm}}p{{margin:0 0 6mm;color:#333}}table{{border-collapse:collapse;width:100%}}
th{{text-align:left;font-size:9pt;color:#555;border-bottom:1px solid #999;padding:1.5mm 3mm 1.5mm 0}}
td{{padding:1.2mm 3mm 1.2mm 0;vertical-align:top;border-bottom:1px solid #e3e3e3}}td:nth-child(-n+3){{white-space:nowrap;font-variant-numeric:tabular-nums}}
tr{{break-inside:avoid}}thead{{display:table-header-group}}{'th:nth-child(n+4){{width:37%}}' if B else ''}</style></head><body>
<h1>{html.escape(a.title)}: dialogue list</h1>
<p class="built">built {built}</p>
<p>{html.escape(a.intro)}{' ' if a.intro else ''}Timecodes are from the start of the film (hh:mm:ss.mmm). {len(rows)} cues.</p>
<table><thead><tr>{''.join(f'<th>{h}</th>' for h in heads)}</tr></thead><tbody>
{chr(10).join(rows)}
</tbody></table></body></html>"""
    hp = a.out.with_suffix(".html")
    if a.out.exists():   # before writing anything: the HTML beside a finished PDF is its pair
        sys.exit(f"{a.out} exists: give the new list a new name (files are never overwritten)")
    hp.parent.mkdir(parents=True, exist_ok=True)
    hp.with_name(hp.name + ".part").write_text(page, encoding="utf-8")
    hp.with_name(hp.name + ".part").replace(hp)
    if a.html_only:
        print(f"wrote {hp}: {len(rows)} cues"); return
    tmp = a.out.with_name(a.out.name + ".part")   # ends in .part, so freeze.sh skips it
    subprocess.run([chromium(), "--headless=new", "--no-sandbox", "--disable-gpu", "--no-pdf-header-footer",
                    f"--print-to-pdf={tmp}", hp.resolve().as_uri()], capture_output=True, check=True)
    tmp.replace(a.out)
    pages = "?"
    if shutil.which("pdfinfo"):
        m = re.search(r"^Pages:\s+(\d+)", subprocess.run(["pdfinfo", str(a.out)], capture_output=True, text=True).stdout, re.M)
        pages = m.group(1) if m else "?"
    print(f"wrote {a.out}: {len(rows)} cues, {pages} pages (and {hp.name})")


if __name__ == "__main__":
    main()
