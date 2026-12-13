#!/usr/bin/env python3
"""List every skipped festival with its recorded reason and whether that reason still holds, and say which skips
are due for a re-check. A skip is a decision like any other: its reason is written down with a source, re-read on
the festival's own pages later, and reopened when it no longer holds.

Reads film.json's data: festivals.json (each record's recommendation and its audit {date, reason_holds, why,
sources}), submit.json (the skipped lists: skipped_by_filmmaker, skipped_by_audit, skipped; renamed by film.json skip_lists), skips.json (skips the filmmaker
made on the page), and the skip-audit file named in film.json data.skip_audit (a list "rechecked" of
{id, recorded_reason, reason_holds, recommendation, why, sources}). reason_holds is one of:
  yes           the reason was re-read on the festival's own pages and still holds
  partly        part of it holds; the rest changed or was wrong
  no            the reason no longer holds: reopen the festival (the filmmaker decides)
  unverifiable  the pages do not let anyone confirm or refute it: re-check later, never treat as settled
Entries of the audit file that are not festival records (skips from the sweep) are listed too. An entry without
a date takes film.json skip_audit_date, or the date in the audit file's name.
A skip is due when it was never audited, when its reason is "no" or "unverifiable", or when its last audit is older
than --days (default 30), or when its re_audit_on date has come.

  python3 audit_skips.py 13-final/launch/festivals/film.json
  python3 audit_skips.py <film.json> --days 14 --json skip-report.json --md SKIP-AUDIT.md
Reads only; writes only the reports asked for. Exit 0 always (it reports; the filmmaker decides).
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import sys
sys.dont_write_bytecode = True   # leave no __pycache__ in the skills
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from festlib import Film  # noqa: E402

SKIP_RE = re.compile(r"^(skip|not eligible)", re.I)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("film")
    ap.add_argument("--days", type=int, default=30, help="an audit older than this is due again")
    ap.add_argument("--today", default=dt.date.today().isoformat())
    ap.add_argument("--json", type=Path); ap.add_argument("--md", type=Path)
    a = ap.parse_args()
    film = Film(a.film)
    fj = film.J("festivals"); byid = {f["id"]: f for f in fj["festivals"]}
    sj = film.J("plan")
    planned = {e["id"] for e in sj["festivals"]}
    skips = film.J("skips", {"skips": {}}).get("skips", {})
    audit = {r["id"]: r for r in film.J("skip_audit", {"rechecked": []}).get("rechecked", [])} if film.data.get("skip_audit") else {}
    by_plan = {e["id"]: who for who, e in film.skip_lists()}
    today = dt.date.fromisoformat(a.today)
    m = re.search(r"\d{4}-\d{2}-\d{2}", film.data.get("skip_audit") or "")
    audit_date = film.cfg.get("skip_audit_date") or (m.group(0) if m else None)   # the audit file's date, if its entries carry none
    rows = []
    for au in audit.values():   # skips from the sweep that never became festival records
        if au["id"] not in byid:
            byid[au["id"]] = {"id": au["id"], "name": au.get("name", au["id"]), "recommendation": au.get("recorded_reason", ""),
                              "deadline": au.get("deadline", ""), "_sweep": True}
            fj = {"festivals": fj["festivals"] + [byid[au["id"]]]}
    for f in fj["festivals"]:
        fid = f["id"]
        rec = f.get("recommendation", "")
        who = "filmmaker" if fid in skips else by_plan.get(fid) or ("sweep" if SKIP_RE.match(rec) or f.get("_sweep") else None)
        if not who or (fid in planned and fid not in skips):
            continue
        au = f.get("audit") or audit.get(fid) or {}
        last = au.get("date") or (audit_date if fid in audit else None)
        holds = au.get("reason_holds", "never audited")
        age = (today - dt.date.fromisoformat(last)).days if last else None
        reaudit = (f.get("skip") or {}).get("re_audit_on") or au.get("re_audit_on")
        due = []
        if not last:
            due.append("never audited")
        if holds in ("no", "unverifiable"):
            due.append(f"reason {holds}")
        if age is not None and age > a.days:
            due.append(f"audit {age} days old")
        if reaudit and reaudit <= a.today:
            due.append(f"re-audit date {reaudit}")
        rows.append({"id": fid, "name": f["name"], "skipped_by": who, "reason": (skips.get(fid) or {}).get("note") or (skips.get(fid) or {}).get("words") or au.get("recorded_reason") or rec, "deadline": f.get("deadline", ""),
                     "last_audit": last, "reason_holds": holds, "audit_says": au.get("recommendation", ""),
                     "why": au.get("why", ""), "due": due})
    c = Counter(r["reason_holds"] for r in rows)
    print(f"{len(rows)} skips; reason holds: " + ", ".join(f"{k} {v}" for k, v in c.most_common()))
    due = [r for r in rows if r["due"]]
    print(f"{len(due)} due for a re-check:")
    for r in sorted(due, key=lambda r: (r["reason_holds"] != "no", r["deadline"])):
        print(f"  {r['id']:28} {r['reason_holds']:13} deadline {r['deadline'][:10]:10}  {'; '.join(r['due'])}")
    reopen = [r for r in rows if r["reason_holds"] == "no"]
    if reopen:
        print("Reason no longer holds (the filmmaker decides whether to reopen): " + ", ".join(r["id"] for r in reopen))
    if a.json:
        a.json.write_text(json.dumps({"today": a.today, "counts": dict(c), "skips": rows}, indent=1, ensure_ascii=False))
    if a.md:
        md = [f"# Skip audit, {a.today}", "", f"{len(rows)} skips. Reason holds: " + ", ".join(f"{k} {v}" for k, v in c.most_common()) + ".", "",
              "| Festival | Skipped by | Reason holds | Last audit | Due | Why |", "|---|---|---|---|---|---|"]
        md += [f"| {r['name']} | {r['skipped_by']} | {r['reason_holds']} | {r['last_audit'] or 'never'} | {'; '.join(r['due']) or 'no'} | "
               f"{(r['why'] or r['reason'])[:160].replace('|', '/')} |" for r in rows]
        a.md.write_text("\n".join(md) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
