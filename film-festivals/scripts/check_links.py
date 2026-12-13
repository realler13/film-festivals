#!/usr/bin/env python3
"""Check that every link given to a festival lives as long as the festival needs it.

A screener link must outlive judging, and often the festival itself: one festival asks for a link "live until the
festival ends", another for a password link live until June, and a storage bucket that deletes files after 120 days
can kill a link while the jury is still watching. This lists the film's links (film.json "links": key, the answer
key or url, visibility, from, live_until (null = until the filmmaker deletes it), note), the links each entry was
given (film.json data.links_given: {festival id: [{"link": key, "given_on": date, "source": ...}]}, or a
submission's "links_given"), and the date each festival needs a link until (its "needs_link_until", or a "link"
requirement's live_until, else its deadline). Then:
  FAIL  a link given to a festival dies before the date that festival needs it until
  FAIL  a link given before its "from" date (a public link that is not public yet)
  WARN  a link that dies within --days (default 45) of today
  INFO  festivals that record no needed-until date (checked against the deadline only)
Offline by default: nothing is fetched. --online sends one HEAD request per link (no body, no login) and reports the
HTTP status; use it only when the filmmaker agrees.

  python3 check_links.py 13-final/launch/festivals/film.json
  python3 check_links.py <film.json> --today 2026-12-10 --days 60 --json links.json
Exit 0 when nothing fails, 1 otherwise.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import sys
sys.dont_write_bytecode = True   # leave no __pycache__ in the skills
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from festlib import Film  # noqa: E402


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("film")
    ap.add_argument("--today", default=dt.date.today().isoformat())
    ap.add_argument("--days", type=int, default=45)
    ap.add_argument("--online", action="store_true", help="HEAD each link once and report the status (only with the filmmaker's yes)")
    ap.add_argument("--json", type=Path)
    a = ap.parse_args()
    film = Film(a.film)
    bank = film.J("answers", {"answers": {}})["answers"]
    links = {l["key"]: dict(l) for l in film.cfg.get("links", [])}
    for l in links.values():
        if not l.get("url") and l.get("answer"):
            v = (bank.get(l["answer"]) or {}).get("value", "")
            l["url"] = next((w.rstrip(".,;)") for w in v.split() if w.startswith("http")), "")
    fj = film.J("festivals"); byid = {f["id"]: f for f in fj["festivals"]}
    plan = {e["id"]: e for e in film.J("plan")["festivals"]}
    given = film.J("links_given", {}) if film.data.get("links_given") else {}
    overlay = film.J("requirements", {}) if film.data.get("requirements") else {}
    for fid, e in plan.items():
        for g in (e.get("submission") or {}).get("links_given", []):
            given.setdefault(fid, []).append(g)
    today = a.today
    soon = (dt.date.fromisoformat(today) + dt.timedelta(days=a.days)).isoformat()
    fails, warns, infos = [], [], []

    print(f"{len(links)} links:")
    for k, l in links.items():
        life = f"until {l['live_until']}" if l.get("live_until") else "until deleted"
        print(f"  {k:20} {l.get('visibility', '?'):9} {life:17} {('from ' + l['from']) if l.get('from') else '':16} {l.get('url', '')[:60]}")
        if l.get("live_until") and l["live_until"] <= soon:
            warns.append(f"{k} dies {l['live_until']}, within {a.days} days of {today}")
        if a.online and l.get("url"):
            try:
                r = urllib.request.urlopen(urllib.request.Request(l["url"], method="HEAD", headers={"User-Agent": "film-festivals-check"}), timeout=15)
                print(f"    HEAD {r.status}")
            except Exception as ex:  # noqa: BLE001
                warns.append(f"{k}: HEAD failed: {ex}")

    for fid, gs in given.items():
        f = byid.get(fid, {"name": fid})
        reqs = f.get("requirements", []) + overlay.get(fid, [])
        need = f.get("needs_link_until") or max((r.get("rule", {}).get("live_until") or "" for r in reqs if r.get("kind") == "link"), default="")
        basis = "its recorded need" if need else "its deadline"
        need = need or f.get("deadline", "")[:10]
        if not (f.get("needs_link_until") or any(r.get("kind") == "link" and r.get("rule", {}).get("live_until") for r in reqs)):
            infos.append(f"{fid}: no needed-until date recorded; checked against the deadline {need or '(none)'}")
        for g in gs:
            l = links.get(g.get("link"))
            if not l:
                fails.append(f"{fid}: given link '{g.get('link')}' is not in film.json links")
                continue
            if l.get("live_until") and need and l["live_until"] < need:
                alt = [k for k, x in links.items() if not x.get("live_until") or x["live_until"] >= need]
                fails.append(f"{f['name']}: given {l['key']} (dies {l['live_until']}), but needs a link until {need} ({basis})"
                             + (f"; links that last: {', '.join(alt)}" if alt else ""))
            if l.get("from") and g.get("given_on") and g["given_on"] < l["from"]:
                fails.append(f"{f['name']}: given {l['key']} on {g['given_on']}, before it exists ({l['from']})")
    for x in fails:
        print("FAIL", x)
    for x in warns:
        print("WARN", x)
    for x in infos:
        print("INFO", x)
    print(f"{'FAIL' if fails else 'PASS'}: {sum(len(g) for g in given.values())} links given to {len(given)} festivals; "
          f"{len(fails)} failures, {len(warns)} warnings")
    if a.json:
        a.json.write_text(json.dumps({"today": today, "links": links, "given": given, "fail": fails, "warn": warns, "info": infos}, indent=1, ensure_ascii=False))
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
