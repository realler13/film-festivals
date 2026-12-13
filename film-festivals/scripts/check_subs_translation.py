#!/usr/bin/env python3
"""Check a translated subtitle file against the film's own caption file before a festival gets it.

A festival may require subtitles in its own language (one platform refused an entry until a Spanish file existed).
The translation must keep the original's cues exactly, so it plays in sync and a burned-in version can be made
from it. Checks, per cue:
  - the same number of cues, and the same in and out times as the original (to the millisecond);
  - at most --max-chars characters on a line (default 42) and at most --max-lines lines (default 2);
  - no empty cue; no cue still identical to the original unless it is a sound tag like [Music] or a name
    (warned, not failed: some lines are the same in both languages);
  - reading speed: characters per second over --max-cps (default 20) is a warning.
Sound tags translated as tags ([Music] -> [Música]) are fine.

  python3 check_subs_translation.py 13-final/master/out/<slug>.en.srt 13-final/master/out/<slug>.es.srt
  python3 check_subs_translation.py original.vtt translated.srt --max-chars 37 --json report.json
Exit 0 when nothing fails, 1 on a failure. Standard library only.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

TC = re.compile(r"(?:(\d{1,2}):)?(\d{2}):(\d{2})[,.](\d{3})\s*-->\s*(?:(\d{1,2}):)?(\d{2}):(\d{2})[,.](\d{3})")  # WebVTT hours optional


def cues(path: Path):
    """[(start_ms, end_ms, [lines])] from SRT or WebVTT."""
    out = []
    for block in re.split(r"\n\s*\n", path.read_text(encoding="utf-8-sig").replace("\r\n", "\n")):
        lines = block.strip().split("\n")
        for i, ln in enumerate(lines):
            m = TC.search(ln)
            if m:
                g = [int(x or 0) for x in m.groups()]
                out.append((((g[0] * 60 + g[1]) * 60 + g[2]) * 1000 + g[3], ((g[4] * 60 + g[5]) * 60 + g[6]) * 1000 + g[7],
                            [re.sub(r"<[^>]+>", "", x).strip() for x in lines[i + 1:] if x.strip()]))
                break
    if not out:
        raise SystemExit(f"{path}: no cues found (not SRT or WebVTT?)")
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("original", type=Path)
    ap.add_argument("translation", type=Path)
    ap.add_argument("--max-chars", type=int, default=42)
    ap.add_argument("--max-lines", type=int, default=2)
    ap.add_argument("--max-cps", type=float, default=20.0)
    ap.add_argument("--json", type=Path, help="also write the findings as JSON")
    a = ap.parse_args()
    A, B = cues(a.original), cues(a.translation)
    fail, warn = [], []
    if len(A) != len(B):
        fail.append(f"cue count: {len(B)} in the translation, {len(A)} in the original")
    for i, (x, y) in enumerate(zip(A, B), 1):
        if x[:2] != y[:2]:
            fail.append(f"cue {i}: timing {x[0]}-{x[1]} ms in the original, {y[0]}-{y[1]} ms in the translation")
        if not y[2]:
            fail.append(f"cue {i}: empty")
            continue
        if len(y[2]) > a.max_lines:
            fail.append(f"cue {i}: {len(y[2])} lines (at most {a.max_lines})")
        for ln in y[2]:
            if len(ln) > a.max_chars:
                fail.append(f"cue {i}: a line of {len(ln)} characters (at most {a.max_chars}): {ln}")
        if " ".join(y[2]) == " ".join(x[2]) and not re.fullmatch(r"\[[^\]]+\]", " ".join(x[2])):
            warn.append(f"cue {i}: the same as the original: {' '.join(y[2])}")
        dur = (y[1] - y[0]) / 1000
        n = len(" ".join(y[2]))
        if dur > 0 and n / dur > a.max_cps and not re.fullmatch(r"\[[^\]]+\]", " ".join(y[2])):
            warn.append(f"cue {i}: {n / dur:.1f} characters a second (over {a.max_cps:g})")
    for f in fail:
        print("FAIL", f)
    for w in warn:
        print("WARN", w)
    longest = max((len(ln) for _, _, ls in B for ln in ls), default=0)
    most = max((len(ls) for _, _, ls in B), default=0)
    print(f"{'FAIL' if fail else 'PASS'}: {len(B)} cues ({len(A)} in the original), same timings: "
          f"{'no' if any('timing' in f or 'count' in f for f in fail) else 'yes'}, longest line {longest} characters, "
          f"most lines in a cue {most}; {len(warn)} warnings")
    if a.json:
        a.json.write_text(json.dumps({"original": a.original.name, "translation": a.translation.name, "cues": len(B),
                                      "fail": fail, "warn": warn, "longest_line": longest, "most_lines": most}, indent=1, ensure_ascii=False))
    sys.exit(1 if fail else 0)


if __name__ == "__main__":
    main()
