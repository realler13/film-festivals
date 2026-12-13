#!/usr/bin/env python3
"""Check the festival data and each planned entry before anything is submitted: what is missing for a festival
(an eligibility gap), and what in the data cannot be trusted.

Eligibility gaps come from each festival's "requirements" (in its festivals.json record, or in the overlay named by
film.json data.requirements, keyed by festival id), compared with what the film has (film.json "film" facts,
"deliverables", "images", "captions", "links", "ai_profile"). Requirement kinds (templates/festival.json):
  subtitles     {"required_langs": ["es"], "exempt_music_video": false}   needs a caption file in each language
  images        {"stills_n": 3, "min_wh": [1920, 1080], "dpi": 300, "max_mb": 3}   needs a matching image set
  premiere      {"online_ok": false} or {"premiere": "world"}   against film.release.public_date and the deadline
  link          {"visibility": ["password", "private"], "live_until": "2027-06-05"}   needs such a link that lasts
  ai            {"banned": ["ai vocals"], "required_tools": [], "min_tools": 2, "fully_ai_banned": true}
                against ai_profile.tools and ai_profile.fully_ai
  runtime       {"max_s": 600}
  deliverable   {"needs": ["dialogue_list", "poster", "trailer", "signed_form", "dcp"]}
Each requirement carries "source" (the festival's own page) and "read_on"; one without a source is a warning.

Data checks (every run): an absolute path anywhere in the data (paths are relative: the data must move between
machines), a status "submitted" without filmmaker or platform confirmation, a missing reference number,
a paid entry whose receipt is not checked, a planned festival whose
deadline has passed and is not submitted; a festival without sources; a fee with no price steps and no "unknown".

  python3 check_entry.py 13-final/launch/festivals/film.json                  # every planned festival
  python3 check_entry.py <film.json> --festival <festival-id> --today <YYYY-MM-DD>    # one festival
  python3 check_entry.py <film.json> --json entry-check.json
Exit 0 when there are no failures, 1 otherwise. Reads only.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import sys
sys.dont_write_bytecode = True   # leave no __pycache__ in the skills
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from festlib import ABS_PATH, Film, strings, confirmed, fee_today, payment  # noqa: E402


def gaps_for(film: Film, f: dict, reqs: list, today: str):
    """[(level, text)] for one festival's requirements against the film."""
    out = []
    facts = film.film
    have_langs = {c.get("lang") for c in film.cfg.get("captions", []) if c.get("lang")} | set(facts.get("subtitle_langs", []))
    deliv = film.cfg.get("deliverables", {})
    images = film.cfg.get("images", [])
    links = film.cfg.get("links", [])
    tools = [t["name"].lower() for t in film.cfg.get("ai_profile", {}).get("tools", [])]
    release = (facts.get("release") or {}).get("public_date")
    deadline = f.get("deadline", "")[:10]
    for r in reqs:
        k, rule = r.get("kind"), r.get("rule", {})
        src = "" if r.get("source") else " (no source recorded)"
        if k == "subtitles":
            if rule.get("exempt_music_video") and facts.get("form") == "music video":
                continue
            miss = [x for x in rule.get("required_langs", []) if x not in have_langs]
            if miss:
                out.append(("gap", f"subtitles in {', '.join(miss)} are required; the film has {', '.join(sorted(have_langs)) or 'none'}{src}"))
        elif k == "images":
            ok = [im for im in images
                  if im.get("count", 1) >= rule.get("stills_n", 1)
                  and all(a >= b for a, b in zip(im.get("wh", [0, 0]), rule.get("min_wh", [0, 0])))
                  and (not rule.get("dpi") or (im.get("dpi") or 0) >= rule["dpi"])
                  and (not rule.get("max_mb") or (im.get("max_mb") or 1e9) <= rule["max_mb"])]
            if not ok:
                need = ", ".join(f"{a} {b}" for a, b in (("stills", rule.get("stills_n")), ("at least", "x".join(map(str, rule["min_wh"])) if rule.get("min_wh") else None),
                                                          ("dpi", rule.get("dpi")), ("at most MB", rule.get("max_mb"))) if b)
                out.append(("gap", f"no image set meets {need}{src}"))
        elif k == "premiere":
            if rule.get("online_ok") is False and release and release <= (deadline or release):
                out.append(("risk", f"the rules want films not online before the festival; the film is public from {release}{src}"))
            if rule.get("premiere") in ("world", "international", "national") and release:
                out.append(("risk", f"{rule['premiere']} premiere required; the film is public from {release}{src}"))
        elif k == "link":
            vis = set(rule.get("visibility", []))
            until = rule.get("live_until")
            ok = [l for l in links if (not vis or l.get("visibility") in vis)
                  and (not until or not l.get("live_until") or l["live_until"] >= until)
                  and (not l.get("from") or l["from"] <= (deadline or l["from"]))]
            if not ok:
                out.append(("gap", f"no {'/'.join(sorted(vis)) or ''} link {'live to ' + until if until else ''} before the deadline{src}".replace("  ", " ")))
        elif k == "ai":
            banned = [b for b in rule.get("banned", []) if any(b.lower() in t for t in tools)]
            if banned:
                out.append(("gap", f"the rules ban {', '.join(banned)}; the film's tools include it{src}"))
            req = [t for t in rule.get("required_tools", []) if not any(t.lower() in x for x in tools)]
            if req:
                out.append(("gap", f"open only to films made with {', '.join(req)}{src}"))
            if rule.get("fully_ai_banned") and film.cfg.get("ai_profile", {}).get("fully_ai"):
                out.append(("risk", f"fully AI-generated work is excluded; the film's picture is recorded as fully AI-generated{src}"))
            if rule.get("min_tools") and len(tools) < rule["min_tools"]:
                out.append(("gap", f"at least {rule['min_tools']} AI tools; the film lists {len(tools)}{src}"))
        elif k == "runtime":
            s = facts.get("seconds")
            lo = rule.get("min_s", rule.get("min_seconds"))
            hi = rule.get("max_s", rule.get("max_seconds"))
            if not s:
                out.append(("gap", f"runtime unknown{src}"))
            elif hi is not None and s > hi:
                out.append(("gap", f"runtime {s} s is over the {hi} s limit{src}"))
            elif lo is not None and s < lo:
                out.append(("gap", f"runtime {s} s is under the {lo} s minimum{src}"))
        elif k == "deliverable":
            needs = rule.get("needs") or ([rule["name"]] if rule.get("name") else [])
            miss = [n for n in needs if not deliv.get(n)]
            if miss:
                out.append(("gap", f"needs {', '.join(miss)}, which the film does not have yet{src}"))
        else:
            out.append(("warn", f"unknown requirement kind '{k}'"))
        if not r.get("source"):
            out.append(("warn", f"a {k} requirement without a source"))
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("film")
    ap.add_argument("--festival", help="one festival id")
    ap.add_argument("--today", default=dt.date.today().isoformat())
    ap.add_argument("--json", type=Path)
    a = ap.parse_args()
    film = Film(a.film)
    fj = film.J("festivals"); byid = {f["id"]: f for f in fj["festivals"]}
    sj = film.J("plan")
    fees = film.J("fees", {"festivals": {}})["festivals"]
    overlay = film.J("requirements", {}) if film.data.get("requirements") else {}
    report = {"data": [], "festivals": {}}

    for role in ("festivals", "plan", "fees", "answers", "form_answers", "skips", "requirements"):
        if film.data.get(role) and film.has(role):
            for where, s in strings(film.J(role)):
                if ABS_PATH.search(s):
                    report["data"].append(("fail", f"{film.data[role]}: {where}: an absolute path: {s[:100]}"))
    for where, s in strings({k: v for k, v in film.cfg.items() if k != "_about"}):
        if ABS_PATH.search(s):
            report["data"].append(("fail", f"film.json: {where}: an absolute path: {s[:100]}"))

    entries = list(sj["festivals"])
    if a.festival and a.festival not in {e["id"] for e in entries}:
        if a.festival not in byid:
            sys.exit(f"no festival '{a.festival}' in festivals.json")
        entries.append({"id": a.festival, "when": "unplanned"})
    for e in entries:
        fid = e["id"]
        if a.festival and fid != a.festival:
            continue
        f = byid.get(fid, {})
        out = []
        st = film.stages.get(e["when"], {}).get("status", e["when"])
        sub = e.get("submission") or f.get("submitted")
        if st == "submitted":
            if not confirmed(sub):
                out.append(("fail", "submitted without filmmaker or platform confirmation"))
            elif not any(re.search(r"\d{3,}", str(sub.get(k, ""))) for k in ("confirmation", "tracking", "order", "receipt")):
                out.append(("warn", "confirmation recorded without a reference number"))
            sub = sub if isinstance(sub, dict) else {}
            amount, _ = payment(sub.get("fee"))
            if amount is None:
                out.append(("warn", "entry fee unknown, check the receipt"))
            if (amount or sub.get("paid")) and sub.get("receipt_checked") is not True:
                out.append(("warn", "paid entry, receipt not checked"))
            if amount == 0 and sub.get("paid"):
                out.append(("warn", "payment marked paid with a zero fee, verify the record"))
        elif f.get("deadline", "")[:10] and re.match(r"\d{4}-\d{2}-\d{2}$", f["deadline"][:10]) and f["deadline"][:10] < a.today:
            out.append(("warn", f"deadline {f['deadline'][:10]} has passed and the entry is not submitted"))
        if not f.get("sources"):
            out.append(("warn", "no sources recorded for this festival"))
        fee = fees.get(fid)
        if fee is None or not (fee.get("free") or fee.get("steps") or fee.get("unknown")):
            out.append(("warn", "fee not recorded as price steps (fees.json)"))
        elif st != "submitted" and fee_today(fee, a.today)[0] is None:
            out.append(("warn", "no applicable fee, check the current form"))
        reqs = f.get("requirements", []) + overlay.get(fid, [])
        out += gaps_for(film, f, reqs, a.today)
        if not reqs:
            out.append(("info", "no structured requirements recorded: eligibility not checked"))
        report["festivals"][fid] = out

    nfail = sum(1 for lvl, _ in report["data"] if lvl == "fail") + sum(1 for o in report["festivals"].values() for lvl, _ in o if lvl == "fail")
    for lvl, t in report["data"]:
        print(lvl.upper(), t)
    for fid, out in report["festivals"].items():
        shown = [(l, t) for l, t in out if l != "info"]
        if shown:
            print(f"{fid}:")
            for lvl, t in shown:
                print(f"  {lvl.upper():4} {t}")
    n_unchecked = sum(1 for o in report["festivals"].values() if any(l == "info" for l, _ in o))
    gaps = sum(1 for o in report["festivals"].values() for l, _ in o if l in ("gap", "risk"))
    print(f"{len(report['festivals'])} entries checked: {nfail} failures, {gaps} eligibility gaps or risks, "
          f"{n_unchecked} without structured requirements; {sum(1 for l, _ in report['data'] if l == 'fail')} absolute paths in the data")
    if a.json:
        a.json.write_text(json.dumps(report, indent=1, ensure_ascii=False))
    sys.exit(1 if nfail else 0)


if __name__ == "__main__":
    main()
