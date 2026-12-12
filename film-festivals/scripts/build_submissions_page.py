#!/usr/bin/env python3
"""Build the price-first festival submissions page: <upload folder>/<upload.dir>/index.html.

Price first: one compact row per festival with the fee that applies on the viewer's day (worked out in the browser
from the dated fee steps), the deadline with days left, and the status; tabs (To do, Submitted, Skipped, All),
filters (free only, hide the ones waiting for the release) and search; a side panel per festival (a full sheet on a
phone) with how to submit, a materials checklist (ticks kept in the browser) and that festival's form answers with
copy buttons; one Kit drawer for the files and texts every form reuses; a money line (the total to enter every paid
festival at today's prices, and what was spent); a Skip button that marks a festival in this browser and copies a
one-line instruction to record the skip in skips.json.

Generated, never edited by hand. Reads film.json and the data files it names: festivals.json, submit.json,
fees.json, form-answers.json, form-fields.json, answers.json, PAPERWORK.md, skips.json, the platform profiles, and
lists the files present in the upload folder. Every word that belongs to one film (title, the person's name, the
release wording, the Kit) comes from film.json "page". Personal values are never on the page: an answer marked
"own" shows as OWN, a file whose name contains a page.never_list word (default "signed") is never listed.
The details are embedded as one JSON blob and drawn when a panel opens, so the page stays light.

    python3 build_submissions_page.py 13-final/launch/festivals/film.json --dest <upload folder>
    python3 build_submissions_page.py <film.json> --dest <scratch> --paths-as <real upload folder>
build_upload_folder.py calls it last. --paths-as: a test build in another folder shows the paths of the real one.
"""
from __future__ import annotations

import argparse
import datetime as dt
import html
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from festlib import Film, die, write_text  # noqa: E402

PLATFORM_NAME = {"festhome": "Festhome", "filmfreeway": "FilmFreeway", "eventival": "Eventival", "filmchief": "FilmChief",
                 "own form": "the festival's own form"}
PAGE_DEFAULTS = {
    "title": "{title} · festival submissions", "generator": "film-festivals/scripts/build_submissions_page.py",
    "back_html": "", "store": "{slug}", "relay": "To record", "person_s": "{person}'s",
    "wait_label": "Waiting for {release_short}", "wait_note": "need the public release",
    "hide_wait_label": "Hide waiting for {release_short}", "later_note": "last year's prices",
    "held_label": "Held for the next film", "held_note": "deadlines after the hold date",
    "watch_note": "not open yet; worth a look when they open", "rates_note": "fixed rates (fees.json rates), not live",
    "skips_file": "13-final/launch/festivals/skips.json", "never_list": ["signed"], "kit": [], "shared": [],
    "nav_short": [], "caption_material": None, "answer_overrides": {},
}


def js(s: str, q: str = "'") -> str:
    """Text for inside a JS string literal: q is the quote of the literal (', \" or ` for a template)."""
    s = s.replace("\\", "\\\\").replace("</", "<\\/")
    if q == "`":
        return s.replace("`", "\\`").replace("${", "\\${")
    return s.replace(q, "\\" + q)


def build(film: Film, D: Path, PA: Path | None = None):
    """Write the page into D/<upload.dir>/index.html; paths shown are under PA (default D)."""
    PA = PA or D
    cfg = {**PAGE_DEFAULTS, **film.cfg.get("page", {})}
    up_dir = film.cfg.get("upload", {}).get("dir", "festivals")
    F3, PF3 = D / up_dir, PA / up_dir
    fj = film.J("festivals")
    sj = film.J("plan")
    plan = {e["id"]: e for e in sj["festivals"]}
    skipped_plan = {e["id"]: e for _, e in film.skip_lists()}
    fees = film.J("fees")
    bank = film.J("answers")["answers"]
    forms = film.J("form_answers", {"forms": {}})["forms"]
    ff = film.J("form_fields", {"per_festival": {}})["per_festival"]
    skips = film.J("skips", {"skips": {}}).get("skips", {})
    person = film.cfg.get("person", "the filmmaker")
    status_of = {k: s["status"] for k, s in film.stages.items()}
    byid = {f["id"]: f for f in fj["festivals"]}
    overrides = cfg["answer_overrides"]
    never = cfg["never_list"]
    T, tix = [], {}

    def tid(text):
        """Texts are stored once and referenced by index (a tools list can appear in 30 forms)."""
        if text not in tix:
            tix[text] = len(T); T.append(text)
        return tix[text]

    def absp(rel):
        return str(PA / rel)

    def shown(p: Path) -> str:
        """A path on disk under D, as shown under PA."""
        return str(PA / Path(p).relative_to(D))

    def answer(k, literal, fid):
        """(kind, value, call) for an answer key: o = own (never stored), p = a path, t = a text index."""
        b = bank.get(k) if k else None
        if k == "own" or (b and b.get("own")):
            return "o", None, False
        if b and b["value"].startswith("path:"):
            rel = b["value"][5:]
            return "p", absp(rel.rstrip("/")) + ("/" if rel.endswith("/") else ""), False
        v = b["value"] if b else (literal or "not recorded")
        ov = overrides.get(k)
        if ov:
            note = byid.get(fid, {}).get(ov.get("festival_field", ""))
            v = ov["by_form"][fid] if fid in ov.get("by_form", {}) else ov["template"].format(note=note) if note else v
        v = film.text(v)
        return "t", tid(v), bool(b and b.get("call"))

    def form_rows(fid):
        out = []
        for r in forms.get(fid, []):
            kind, val, call = answer(r.get("key") or "", r.get("literal") or "", fid)
            row = {"l": r["label"], "k": kind, "v": val}
            if str(r.get("required", "")).lower().startswith("yes"): row["r"] = 1
            if call: row["c"] = 1
            note = " · ".join(x for x in (r.get("note"), f"limit: {r['limit']}" if r.get("limit") else "") if x)
            if note: row["n"] = note
            bb = bank.get(r.get("key") or "") or {}
            if bb.get("download") and kind == "p": row["dl"] = str(Path(val).relative_to(PF3)) if val.startswith(str(PF3)) else ""
            out.append(row)
        return out

    def plan_rows(e):
        """A festival with no form-answers entry: the plan's fields."""
        return [{"l": nm, "k": "t", "v": tid(film.text(v))} for nm, v in e.get("fields", [])]

    def fname(k):
        f = film.files[k]
        return f.get("upload_outside") or f.get("upload_as")

    def prose(k):
        up = film.cfg.get("upload", {})
        if k in up.get("token_prose", {}):
            return up["token_prose"][k]
        f = film.files[k]
        return f.get("upload_prose") or (up_dir + "/" + f["upload_as"])

    video = film.video_keys()
    fests = []
    for f in fj["festivals"]:
        fid = f["id"]; e = plan.get(fid) or skipped_plan.get(fid) or {}
        fee = fees["festivals"].get(fid, {"unknown": "not recorded"})
        if fid in plan:
            st = status_of[e["when"]]
        else:
            rec = f.get("recommendation", "")
            st = "watch" if f.get("watch") else "closed" if rec.startswith("closed") else "ineligible" if rec.startswith("not eligible") else "skipped"
        sk = skips.get(fid)
        if sk and st in ("todo", "wait", "later", "blocked"):
            st = "skipped"
        sub = e.get("submission") or f.get("submitted") or None
        pf = ff.get(fid); pf = (pf[0] if isinstance(pf, list) else pf) or {}
        platform = e.get("platform") or PLATFORM_NAME.get(pf.get("uses_platform_form", ""), pf.get("uses_platform_form", "")) or "not recorded"
        mats = []
        for k in e.get("files", []):
            if not film.files[k].get("path"):
                mats.append({"l": film.file_label(k)}); continue
            rel = fname(k)
            mats.append({"l": film.file_label(k), "p": str((PF3 / rel).resolve()) if rel.startswith("..") else absp(up_dir + "/" + rel)})
        cm = cfg["caption_material"]
        if cm and any(k in video for k in e.get("files", [])):
            mats.append({"l": cm["label"], "p": absp(up_dir + "/" + cm["path"])})
        for lab, rel in e.get("package", []):   # a festival's own files (an email package)
            mats.append({"l": lab, "p": absp(up_dir + "/" + rel.rstrip("/")) + ("/" if rel.endswith("/") else ""), "rel": rel})
        steps = [film.resolve(s, prose) for s in e.get("steps", [])]
        uses = pf.get("uses_platform_form")
        risk = fee.get("risk")
        if not risk:
            lvl = f.get("red_flag_level")
            if lvl in ("hard", "soft"):
                risk = ("Premiere or online-release rule: " + (f.get("red_flag_reason") or ""))[:220]
            elif lvl == "unknown":
                risk = "Premiere or online-release rule not confirmed (rules not readable)"
        rec = {
            "id": fid, "name": f["name"], "cat": f.get("category", ""), "dl": f.get("deadline", ""), "dln": f.get("deadline_note", ""),
            "st": st, "fee": {k: v for k, v in fee.items() if k != "risk"}, "feeText": f.get("fee_applies", ""),
            "link": f.get("link", ""), "platform": platform, "steps": steps, "after": e.get("after", []),
            "unconf": e.get("unconfirmed", []), "mats": mats, "risk": risk or "", "rec": f.get("recommendation", ""),
            "prize": f.get("cash_prize", ""), "nat": f.get("nationality_note", ""),
            "rows": form_rows(fid) if fid in forms else plan_rows(e),
            "uses": uses if uses in {s["key"] for s in cfg["shared"]} else "",
            "actions": e.get("actions", []),
            "why": f.get("why_line") or "",
            "prog": e.get("progress", ""),
            "short": (lambda s: s if len(s) <= 40 else s[:40].rsplit(" ", 1)[0])(re.split(r"[,(:]", f["name"])[0].strip()),
        }
        if sub:
            rec["sub"] = {k: sub.get(k) for k in ("date", "via", "category", "fee", "confirmation") if sub.get(k)}
        if e.get("skipped"):
            rec["skip"] = e["skipped"]
        if sk and st == "skipped":
            rec["skip"] = {"by": sk.get("by", person), "date": sk.get("date", "")}
        fests.append(rec)

    # ---- the Kit: shared links, files and texts, from film.json page.kit, listed from what is on disk
    def listable(name):
        return not any(w in name for w in never)

    def files_in(rel, pat="*"):
        d = F3 / rel
        return [{"l": p.name, "p": shown(p), "rel": str(p.relative_to(F3))} for p in sorted(d.glob(pat)) if p.is_file() and listable(p.name)] if d.is_dir() else []

    def one(rel, lab):
        p = F3 / rel
        return [{"l": lab, "p": shown(p), "rel": rel}] if p.is_file() and listable(p.name) else []

    def kit_items(spec):
        if "answer_first_word" in spec:
            return [{"l": spec["l"], "k": "t", "v": tid(bank[spec["answer_first_word"]]["value"].split(" ")[0])}]
        if "text" in spec:
            return [{"l": spec["l"], "k": "t", "v": tid(film.fmt(spec["text"]))}]
        if "file" in spec:
            return one(spec["file"], spec["l"])
        if "dir" in spec:
            return files_in(spec["dir"], spec.get("glob", "*"))
        if "folder" in spec:
            return [{"l": spec["l"], "p": str(PF3 / spec["folder"]) + "/", "rel": spec["folder"]}]
        if "upload_root_file" in spec:
            return [{"l": spec["l"], "p": str(PA / spec["upload_root_file"])}]
        if "answers" in spec:
            return [{"l": lab, "k": "t", "v": answer(k, "", "")[1]} for k, lab in spec["answers"]]
        die(f"page.kit: an item of unknown kind: {spec}")

    kit = [{"t": s["t"], "items": [it for spec in s["items"] for it in kit_items(spec)]} for s in cfg["kit"]]
    kit = [s for s in kit if s["items"]]

    shared = {s["key"]: None for s in cfg["shared"]}
    # the form-based ones first, then the profiles: the order texts are numbered in (kept as the page was first built)
    for s in sorted(cfg["shared"], key=lambda s: s["from"] == "profile"):
        if s["from"] == "profile":
            prof = film.profile(s["key"]) or die(f"page.shared: no profile file for {s['key']}")
            sh = {"t": s["t"], "url": prof["url"], "items": []}
            for sec in prof["sections"]:
                for fd in sec["fields"]:
                    v = fd["value"]
                    if v.startswith("path:"):
                        rel = v[5:]
                        it = {"l": f"{sec['title']}: {fd['name']}", "k": "p", "v": absp(rel.rstrip("/"))}
                        if fd.get("download"): it["dl"] = str(Path(rel).relative_to(up_dir))
                    else:
                        it = {"l": f"{sec['title']}: {fd['name']}", "k": "t", "v": tid(film.text(v))}
                        if fd.get("call"): it["c"] = 1
                    if fd.get("note"): it["n"] = fd["note"]
                    sh["items"].append(it)
            shared[s["key"]] = sh
        else:
            shared[s["key"]] = {"t": s["t"], "url": s.get("url", ""), "items": form_rows(s.get("form", s["key"]))}

    data = {"fests": fests, "T": T, "kit": kit, "shared": shared, "rates": fees["rates"], "hold": sj.get("hold_from", {}),
            "built": dt.date.today().isoformat()}
    vals = {"person": person, **{k: film.fmt(v, slug=film.film.get("slug", "film")) if isinstance(v, str) else v for k, v in cfg.items()}}
    page = TEMPLATE
    quote = {"J": "'", "JD": '"', "JT": "`"}
    for kind, key in set(re.findall(r"__(H|J|JD|JT|RAW):([a-z_]+)__", page)):
        v = vals.get(key)
        if v is None:
            die(f"page.{key} is missing")
        page = page.replace(f"__{kind}:{key}__", html.escape(v, quote=True) if kind == "H" else v if kind == "RAW" else js(v, quote[kind]))
    page = page.replace("__SHARED_KEYS__", "[" + ",".join(f"'{js(s['key'])}'" for s in cfg["shared"]) + "]")
    page = page.replace("__NAV_SHORT__", "".join(f".replace(/{re_js(a)}/,'{js(b)}')" for a, b in cfg["nav_short"]))
    page = page.replace("__DATA__", json.dumps(data, ensure_ascii=False).replace("</", "<\\/"))
    write_text(F3 / "index.html", page)
    return len(fests), len(page)


def re_js(pattern: str) -> str:
    """A regular expression for a JS /.../ literal (only '/' needs escaping)."""
    return pattern.replace("/", "\\/")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("film", help="film.json (or the festival data folder holding it)")
    ap.add_argument("--dest", type=Path, required=True, help="the upload folder (the page goes in its festival subfolder)")
    ap.add_argument("--root", type=Path, help="the project root, if not film.json's 'root'")
    ap.add_argument("--paths-as", type=Path, help="show paths under this folder instead of --dest (a test build)")
    a = ap.parse_args()
    film = Film(a.film, a.root)
    n, size = build(film, a.dest, a.paths_as)
    print(f"built {a.dest / film.cfg.get('upload', {}).get('dir', 'festivals') / 'index.html'}: {n} festivals, {size:,} bytes")


TEMPLATE = r"""<!DOCTYPE html>
<!-- generated by __H:generator__; do not edit by hand -->
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>__H:title__</title>
<style>
:root{color-scheme:light dark;--bg:#f7f6f3;--fg:#1d1d1f;--mut:#66666c;--card:#fff;--line:#e2e0da;--free:#17692f;--freebg:#dcf1e2;--paid:#fff;--paidbg:#8f4f00;--unk:#55555d;--unkbg:#e9e9ee;--risk:#9b3b36;--red:#b3261e;--acc:#2f52cc;--sub:#1f5f9e;--subbg:#e1ecf8;--shadow:0 8px 40px rgba(0,0,0,.18);accent-color:var(--acc)}
@media (prefers-color-scheme:dark){:root{--bg:#141416;--fg:#ececef;--mut:#a3a3ab;--card:#1e1e22;--line:#303036;--free:#8be0a5;--freebg:#173322;--paid:#fff;--paidbg:#a35c00;--unk:#c6c6ce;--unkbg:#2b2b31;--risk:#e8a39e;--red:#ff8a80;--acc:#9db0ff;--sub:#a9cdf5;--subbg:#1c2b3d;--shadow:0 8px 40px rgba(0,0,0,.6)}}
*{box-sizing:border-box}html,body{margin:0}body{font:16px/1.5 system-ui,-apple-system,"Segoe UI",Roboto,sans-serif;background:var(--bg);color:var(--fg)}
a{color:var(--acc)}main{max-width:1080px;margin:0 auto;padding:18px 20px 80px}
header.top{display:flex;justify-content:space-between;align-items:baseline;gap:12px;flex-wrap:wrap}h1{font-size:22px;margin:0}.back{font-size:15px}
.money{font-size:24px;font-weight:700;margin:12px 0 6px;line-height:1.3}.money small{font-size:15px;font-weight:500;color:var(--mut)}
.spent{font-size:15px;margin:2px 0 6px;color:var(--mut)}.spent b{color:var(--fg)}.strip{display:flex;flex-wrap:wrap;gap:6px 14px;font-size:15px;margin:0 0 6px}.strip button{border:0;background:none;color:var(--fg);font:inherit;padding:2px 0;cursor:pointer;border-bottom:1px dashed var(--mut)}.strip b{font-variant-numeric:tabular-nums}
.next{font-size:15px;color:var(--mut);margin:0 0 14px}.next b{color:var(--fg)}.next .up{color:var(--red);font-weight:600}
.bar{display:flex;flex-wrap:wrap;gap:10px;align-items:center;margin-bottom:14px}.tabs{display:flex;gap:4px;background:var(--card);border:1px solid var(--line);border-radius:12px;padding:4px}
.tabs button{border:0;background:none;color:var(--fg);font:inherit;font-size:15px;padding:7px 14px;border-radius:9px;cursor:pointer}.tabs button[aria-selected=true]{background:var(--fg);color:var(--bg)}
.tog{display:flex;align-items:center;gap:6px;font-size:15px;cursor:pointer;user-select:none}.tog input{width:18px;height:18px}
#q{flex:1;min-width:150px;font:inherit;padding:8px 12px;border-radius:10px;border:1px solid var(--line);background:var(--card);color:var(--fg)}
.kitbtn,.btn{font:inherit;font-size:15px;padding:8px 14px;border-radius:10px;border:1px solid var(--line);background:var(--card);color:var(--fg);cursor:pointer;text-decoration:none;display:inline-block;margin:0 6px 6px 0}
.btn.pri{background:var(--acc);border-color:var(--acc);color:#fff}@media (prefers-color-scheme:dark){.btn.pri{color:#111}}
ul.rows{list-style:none;margin:0;padding:0;display:flex;flex-direction:column;gap:8px}
li.grp{font-size:13px;font-weight:700;letter-spacing:.06em;text-transform:uppercase;color:var(--mut);margin:14px 0 2px}li.grp:first-child{margin-top:0}li.grp span{font-weight:500;text-transform:none;letter-spacing:0}
.row{display:grid;grid-template-columns:170px 1fr auto;gap:16px;align-items:start;background:var(--card);border:1px solid var(--line);border-radius:14px;padding:14px 16px;cursor:pointer}
.row:hover,.row:focus{border-color:var(--acc);outline:none}
.price{border-radius:10px;padding:8px 10px;text-align:center;font-weight:750;font-size:26px;line-height:1.15;white-space:nowrap}.price.long{font-size:22px}
.price small{display:block;font-weight:500;font-size:12.5px;margin-top:4px;white-space:normal;line-height:1.3;opacity:.95}
.p-free{background:var(--freebg);color:var(--free)}.p-paid{background:var(--paidbg);color:var(--paid)}.p-unk{background:var(--unkbg);color:var(--unk);font-size:20px}
.p-notopen{background:transparent;color:var(--paidbg);border:2px solid var(--paidbg)}@media (prefers-color-scheme:dark){.p-notopen{color:#f0b35c;border-color:#a35c00}}
.p-muted{background:var(--unkbg)!important;color:var(--mut)!important;border-color:transparent!important;filter:grayscale(1)}
.nm{font-weight:650;font-size:17px;line-height:1.3}.ct{color:var(--mut);font-size:14px;margin-top:2px;display:-webkit-box;-webkit-line-clamp:1;-webkit-box-orient:vertical;overflow:hidden}
.why{font-size:14.5px;margin-top:3px;color:var(--fg);opacity:.85;line-height:1.4}.risk{font-size:14px;margin-top:4px;color:var(--risk)}.risk:before{content:"⚠ "}.prog{font-size:14px;margin-top:4px;font-weight:600;color:var(--fg)}.prog:before{content:"▶ "}.urg{font-size:14px;margin-top:4px;color:var(--red);font-weight:600}
.rt{text-align:right;white-space:nowrap}.dd{font-size:15px}.dd.soon{color:var(--red);font-weight:700}.dd small{display:block;color:var(--mut);font-size:13px}.dd.soon small{color:var(--red)}
.grouped .chip{display:none}.chip.local{outline:1px dashed var(--mut)}.chip{display:inline-block;font-size:13px;font-weight:600;padding:3px 10px;border-radius:99px;margin-top:6px;background:var(--unkbg);color:var(--unk)}.c-submitted{background:var(--subbg);color:var(--sub)}
.empty{background:var(--card);border:1px dashed var(--line);border-radius:14px;padding:40px;text-align:center;color:var(--mut)}
#scrim{position:fixed;inset:0;background:rgba(0,0,0,.35);display:none;z-index:10}#scrim.on{display:block}
.panel{position:fixed;top:0;right:0;bottom:0;width:min(600px,100vw);background:var(--bg);box-shadow:var(--shadow);transform:translateX(105%);transition:transform .18s;z-index:11;display:flex;flex-direction:column}
.panel.on{transform:none}.ph{display:flex;align-items:center;gap:10px;padding:10px 12px 10px 20px;border-bottom:1px solid var(--line);background:var(--card);min-height:60px}
.ph .mini{flex:none;font-weight:750;font-size:15px;padding:4px 9px;border-radius:8px;white-space:nowrap}.ph .t{flex:1;min-width:0;font-weight:650;font-size:17px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.ph .x,.ph .bk{flex:none;min-width:44px;min-height:44px;font-size:24px;line-height:1;border:0;background:none;color:var(--fg);cursor:pointer;border-radius:10px}.ph .bk{font-size:16px;border:1px solid var(--line)}
.pb{overflow:auto;padding:16px 20px 40px;flex:1}.pb h2{margin:0 0 8px;font-size:21px;line-height:1.3}.pb .price{display:inline-block;margin:4px 8px 4px 0;vertical-align:middle}
.yes{color:var(--red);font-weight:600;font-size:15px;margin-top:6px}
.pb h3{font-size:16px;margin:22px 0 8px}.pb p{margin:6px 0}.mut{color:var(--mut)}.small{font-size:14px}
ol.steps{padding-left:22px;margin:6px 0}ol.steps li{margin:6px 0;overflow-wrap:anywhere}#pb li,#pb p{overflow-wrap:anywhere}
.chk{display:flex;gap:10px;align-items:flex-start;padding:8px 0;border-bottom:1px solid var(--line)}.chk input{width:20px;height:20px;margin-top:2px;flex:none}.chk label{flex:1;min-width:0}
.pathline{font:13px/1.4 ui-monospace,SFMono-Regular,Menlo,monospace;overflow-wrap:anywhere;color:var(--mut);margin-top:2px}
.ans{padding:10px 0;border-bottom:1px solid var(--line)}.ah{display:flex;gap:10px;align-items:flex-start;justify-content:space-between}.al{font-weight:600;font-size:15px}
.req{color:var(--red);font-size:12px;font-weight:600;margin-left:6px}.call{color:#6f45c9;font-size:12px;font-weight:600;margin-left:6px}@media (prefers-color-scheme:dark){.call{color:#c3a6ff}}
.av{white-space:pre-wrap;overflow-wrap:anywhere;margin-top:6px;font-size:15px;max-height:9.5em;overflow:auto;background:var(--card);border:1px solid var(--line);border-radius:8px;padding:8px 10px}
.an{font-size:13px;color:var(--mut);margin-top:4px}.own{font-size:13px;font-weight:600;padding:2px 8px;border-radius:99px;background:var(--unkbg);color:var(--unk)}
.cp{flex:none;font:inherit;font-size:13px;padding:4px 10px;border-radius:8px;border:1px solid var(--line);background:var(--card);color:var(--fg);cursor:pointer}.cp.ok{border-color:var(--free);color:var(--free)}
.facts{display:grid;grid-template-columns:auto 1fr;gap:4px 14px;font-size:14px}.facts dt{color:var(--mut)}.facts dd{margin:0;overflow-wrap:anywhere}
.kitnav{display:flex;flex-wrap:wrap;gap:6px;margin:0 0 6px}.kitnav a{font-size:14px;padding:6px 12px;border-radius:99px;border:1px solid var(--line);text-decoration:none;color:var(--fg);background:var(--card)}
details.more summary{cursor:pointer;color:var(--mut);font-size:14px;margin-top:14px}
@media (hover:none) and (pointer:coarse){.cp[data-path],.hint-ctrl{display:none!important}}
@media (max-width:700px){main{padding:10px 12px 60px}header.top{flex-wrap:nowrap;align-items:center}h1{font-size:17px}.back{font-size:13px;white-space:nowrap}
 .money{font-size:18px;margin:6px 0 2px;line-height:1.25}.money small{display:block;font-size:13px}.strip{font-size:13.5px;gap:2px 12px;margin-bottom:8px}.strip>span{display:none}.wide{display:none}.next{display:none}
 .nm{font-size:16px;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden}.risk,.urg,.prog{display:-webkit-box;-webkit-line-clamp:1;-webkit-box-orient:vertical;overflow:hidden;font-size:13px}.ct{font-size:13px}
 .rt{display:flex;gap:8px;align-items:center;flex-wrap:wrap;margin-top:2px}.chip{margin-top:0}.dd{font-size:14px}li.grp{margin:8px 0 0}.tog{font-size:14px}
 .row{grid-template-columns:118px 1fr;gap:12px;padding:12px}.price{font-size:21px;padding:7px 4px}.price.long{font-size:17px}.price small{font-size:11.5px}.p-unk{font-size:17px}
 .rt{grid-column:2;text-align:left;white-space:normal}.dd small{display:inline;margin-left:6px}
 .panel{width:100vw}.tabs{width:100%}.tabs button{flex:1;padding:7px 4px;min-height:44px}.cp,.btn,.kitbtn{min-height:44px}.bar{gap:8px;margin-bottom:10px}#q{min-height:44px}}
</style></head><body>
<main>
<header class=top><h1>__H:title__</h1>__RAW:back_html__</header>
<div class=money id=money></div>
<div class=spent id=spent></div><div class=strip id=strip></div>
<div class=next id=next></div>
<div class=bar>
 <div class=tabs role=tablist id=tabs><button data-t=todo>To do</button><button data-t=submitted>Submitted</button><button data-t=skipped>Skipped</button><button data-t=all>All</button></div>
 <label class=tog><input type=checkbox id=free> Free only</label>
 <label class=tog><input type=checkbox id=hidewait> __H:hide_wait_label__</label>
 <input id=q type=search placeholder="Search  ( / )" autocomplete=off>
 <button class=kitbtn id=kitopen>Kit</button>
</div>
<ul class=rows id=rows></ul>
<p class="small mut" id=foot></p>
</main>
<div id=scrim></div>
<aside class=panel id=panel aria-modal=true role=dialog><div class=ph id=ph></div><div class=pb id=pb></div></aside>
<script id=data type="application/json">__DATA__</script>
<script>
const D=JSON.parse(document.getElementById('data').textContent), T=D.T, R=D.rates;
const $=s=>document.querySelector(s), esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const today=(()=>{const d=new Date();d.setHours(0,0,0,0);return d})();
const pd=s=>{const m=/^(\d{4})-(\d{2})-(\d{2})/.exec(s||'');return m?new Date(+m[1],m[2]-1,+m[3]):null};
const days=s=>{const d=pd(s);return d?Math.round((d-today)/864e5):null};
const MON=['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec'];
const fmtD=(s,full)=>{const d=pd(s);if(d) return d.getDate()+' '+MON[d.getMonth()]+(full||d.getFullYear()!==today.getFullYear()?' '+d.getFullYear():'');
  const m=/^(\d{4})-(\d{2})\s*(.*)$/.exec(s||'');return m?MON[+m[2]-1]+' '+m[1]+(m[3]?' '+m[3]:''):(s||'')};
const dayAfter=s=>{const d=pd(s);d.setDate(d.getDate()+1);return d.getFullYear()+'-'+String(d.getMonth()+1).padStart(2,'0')+'-'+String(d.getDate()).padStart(2,'0')};
const money=(a,c)=>c+' '+(Math.round(a*100)%100?a.toFixed(2):a);
const usdOf=(a,c)=>a*(R[c]||NaN);
function price(f){ // the step that applies today, and the next change
  const p=f.fee; if(p.free) return {k:'free',big:'FREE',sub:'',usd:0};
  if(!p.steps) return {k:'unk',big:'Fee ?',sub:'not known',usd:null};
  let i=p.steps.findIndex(s=>!s.until||pd(s.until)>=today); if(i<0) i=p.steps.length-1;
  const s=p.steps[i], nx=p.steps[i+1];
  const conv=s.amount&&s.cur!=='USD'?'≈ USD '+Math.round(usdOf(s.amount,s.cur)):'';
  if(s.from&&pd(s.from)>today) return {k:'notopen',big:money(s.amount,s.cur),sub:['not open yet · from '+fmtD(s.from),conv].filter(Boolean).join(' · '),usd:null};
  const parts=[]; let rise=null;
  if(nx&&s.until){parts.push('→ '+(nx.amount?money(nx.amount,nx.cur):'free')+' on '+fmtD(dayAfter(s.until))); if(nx.amount>s.amount) rise={on:dayAfter(s.until),to:money(nx.amount,nx.cur)};}
  if(conv) parts.push(conv); if(p.approx&&s.amount) parts.push('approx.');
  return {k:s.amount?'paid':'free',big:s.amount?money(s.amount,s.cur):'FREE',sub:parts.join(' · '),usd:s.amount?usdOf(s.amount,s.cur):0,rise};
}
const ST={held:'__J:held_label__',watch:'Watch list',submitted:'Submitted',todo:'Submit now',wait:'__J:wait_label__',later:'Call not open yet',blocked:'Blocked',skipped:'Skipped',closed:'Closed',ineligible:'Not eligible'};
const OPEN=new Set(['todo','wait','later','blocked']), SKIP=new Set(['skipped','closed','ineligible']);
const paidAs=f=>{const s=f.sub&&f.sub.fee||''; if(f.st!=='submitted') return price(f);
  if(/^(free|0\b)/i.test(s)) return {k:'free',big:'FREE',sub:/^0/.test(s)?'entered for '+s:'',usd:0};
  const m=/([A-Z]{3})\s*([\d.]+)/.exec(s); if(m&&+m[2]===0) return {k:'free',big:'FREE',sub:'entered for '+m[1]+' 0',usd:0}; if(m) return {k:'paid',big:m[1]+' '+m[2],sub:'paid'+(/confirm/.test(s)?' · amount to confirm':''),usd:usdOf(+m[2],m[1])};
  return price(f)};
const F=D.fests.map(f=>Object.assign(f,{P:paidAs(f),N:days(f.dl)}));
const LSK='__J:store__-skip:', iso=d=>d.getFullYear()+'-'+String(d.getMonth()+1).padStart(2,'0')+'-'+String(d.getDate()).padStart(2,'0');
const HOLD=(D.hold||{}).date||''; F.forEach(f=>{const m=/^(\d{4})-(\d{2})(?:-(\d{2}))?/.exec(f.dl||''); if(HOLD&&OPEN.has(f.st)&&m&&`${m[1]}-${m[2]}-${m[3]||'01'}`>=HOLD){f.st0=f.st;f.st='held';}});
F.forEach(f=>{const v=localStorage.getItem(LSK+f.id); if(v&&OPEN.has(f.st)){f.st0=f.st;f.st='skipped';f.skip={by:'__J:person__',date:v,local:1};}});
function skipLine(f,undo){return undo?`__JT:relay__: __JT:person__ takes back the skip of ${f.name} (${f.id}) on ${iso(today)}; remove it from __JT:skips_file__.`:`__JT:relay__: __JT:person__ skips ${f.name} (${f.id}) on ${iso(today)}; record it in __JT:skips_file__ as skipped by __JT:person__ ${iso(today)} and rebuild.`}
const subCat=f=>f.sub&&f.sub.category&&!/not recorded/.test(f.sub.category)?f.sub.category:'';
function stats(){
  const open=F.filter(f=>OPEN.has(f.st)), paid=open.filter(f=>f.P.k==='paid'), unk=open.filter(f=>f.P.k==='unk'), notyet=open.filter(f=>f.P.k==='notopen');
  const usd=paid.reduce((a,f)=>a+f.P.usd,0);
  $('#money').innerHTML=`USD ${Math.round(usd)} to enter all ${paid.length} paid <small>at today's prices (≈ EUR ${Math.round(usd/R.EUR)}) · ${unk.length} fee unknown${notyet.length?` · ${notyet.length} not open yet`:''}${F.some(f=>f.st==='held')?` · ${F.filter(f=>f.st==='held').length} held for the next film`:''}</small>`;
  const sp={}; let spu=0; F.filter(f=>f.st==='submitted'&&f.P.k==='paid').forEach(f=>{const m=/([A-Z]{3}) ([\d.]+)/.exec(f.P.big); if(m){sp[m[1]]=(sp[m[1]]||0)+ +m[2]; spu+=f.P.usd;}});
  const spk=Object.keys(sp).sort((a,b)=>a==='USD'?-1:b==='USD'?1:a.localeCompare(b));
  $('#spent').innerHTML=spk.length?`Spent so far: <b>${spk.map(c=>c+' '+Math.round(sp[c])).join(' + ')}</b>${spk.length>1||spk[0]!=='USD'?` (≈ USD ${Math.round(spu)})`:''}`:'Spent so far: nothing';
  const n=st=>F.filter(f=>st(f)).length;
  $('#strip').innerHTML=[['submitted','Submitted',n(f=>f.st==='submitted')],['free','Free to enter',n(f=>OPEN.has(f.st)&&f.P.k==='free')],['paid','Paid to enter',paid.length+notyet.length],['skipped','Skipped',n(f=>SKIP.has(f.st))]]
    .map(([k,l,c])=>`<button data-go="${k}">${l} <b>${c}</b></button>`).join('<span class=mut>·</span>');
  const nx=open.filter(f=>f.st==='todo'&&f.N!==null&&f.N>=0).sort((a,b)=>a.N-b.N)[0];
  const ri=open.filter(f=>f.P.rise&&days(f.P.rise.on)<(f.N??1e9)).sort((a,b)=>days(a.P.rise.on)-days(b.P.rise.on))[0];
  $('#next').innerHTML=(nx?`Next deadline: <b>${esc(nx.short)}</b> in ${nx.N} days (${fmtD(nx.dl)}), ${esc(nx.P.big)}`:'')+(ri?` · <span class=up>${esc(ri.short)} rises to ${esc(ri.P.rise.to)} on ${fmtD(ri.P.rise.on)}</span>`:'');
}
let S={t:'todo',free:false,hidewait:false,paid:false,q:'',open:''};
function readHash(){const h=new URLSearchParams(location.hash.slice(1));S.t=h.get('tab')||'todo';S.free=h.get('free')==='1';S.hidewait=h.get('hidewait')==='1';S.paid=h.get('paid')==='1';S.open=h.get('open')||'';}
function writeHash(){const h=new URLSearchParams();if(S.t!=='todo')h.set('tab',S.t);if(S.free)h.set('free','1');if(S.paid)h.set('paid','1');if(S.hidewait)h.set('hidewait','1');if(S.open)h.set('open',S.open);history.replaceState(null,'','#'+h.toString());}
const dk=f=>{const d=pd(f.dl)||pd((f.dl||'').slice(0,7)+'-28');return d?+d:9e15};
function list(){
  let L=F.filter(f=>S.t==='all'||(S.t==='todo'?(OPEN.has(f.st)||f.st==='watch'||f.st==='held'):S.t==='submitted'?f.st==='submitted':SKIP.has(f.st)));
  if(S.free) L=L.filter(f=>f.P.k==='free'); if(S.paid) L=L.filter(f=>f.P.k==='paid'||f.P.k==='notopen'); if(S.hidewait) L=L.filter(f=>f.st!=='wait');
  if(S.q){const q=S.q.toLowerCase();L=L.filter(f=>(f.name+' '+f.cat+' '+f.platform).toLowerCase().includes(q));}
  const past=f=>f.N!==null&&f.N<0;
  L.sort((a,b)=>(S.t==='all'||S.t==='skipped'?(past(a)-past(b)):0)||dk(a)-dk(b));
  document.querySelectorAll('#tabs button').forEach(b=>b.setAttribute('aria-selected',b.dataset.t===S.t));
  $('#free').checked=S.free;$('#hidewait').checked=S.hidewait;
  let html='';
  if(!L.length) html=`<li class=empty>No festival matches${S.free?' “Free only”':''}${S.paid?' “Paid”':''}${S.hidewait?' with waiting hidden':''} in ${esc({todo:'To do',submitted:'Submitted',skipped:'Skipped',all:'All'}[S.t])}${S.q?` for “${esc(S.q)}”`:''}.</li>`;
  else if(S.t==='todo'){for(const [st,lab,note] of [['todo','Submit now','soonest deadline first'],['wait','__J:wait_label__','__J:wait_note__'],['later','Call not open yet',"__JD:later_note__"],['blocked','Blocked',''],['held','__J:held_label__','__J:held_note__'],['watch','Watch list','__J:watch_note__']]){const g=L.filter(f=>f.st===st);if(g.length) html+=`<li class=grp>${lab} (${g.length})${note?` <span>· ${note}</span>`:''}</li>`+g.map(row).join('');}}
  else if(S.t==='all'){const up=L.filter(f=>!past(f)),pa=L.filter(past);html=up.map(row).join('')+(pa.length?`<li class=grp>Deadline passed (${pa.length})</li>`+pa.map(row).join(''):'');}
  else html=L.map(row).join('');
  $('#rows').innerHTML=html; $('#rows').classList.toggle('grouped',S.t==='todo');
  $('#foot').textContent=`${L.length} of ${F.length} festivals · prices as of today from each festival's rules (fees.json); ≈ USD uses __JT:rates_note__ · built ${D.built} · keys: / search, Esc close`;
  writeHash();
}
function dline(f){if(f.N===null) return `<div class=dd>${esc(fmtD(f.dl)||'no deadline')}</div>`;
  const soon=OPEN.has(f.st)&&f.N>=0&&f.N<7, w=f.N<0?`${-f.N} days ago`:f.N===0?'today':`in ${f.N} day${f.N===1?'':'s'}`;
  return `<div class="dd${soon?' soon':''}">${fmtD(f.dl)}<small>${w}</small></div>`}
function chip(f){return `<span class="chip c-${f.st}${f.skip&&f.skip.local?' local':''}">${esc(ST[f.st])}${f.st==='submitted'&&f.sub&&f.sub.date?' '+fmtD(f.sub.date):''}${f.st==='skipped'&&f.skip&&f.skip.date?' by __J:person__ '+fmtD(f.skip.date):''}</span>`}
function badge(f,extra=''){const P=f.P;return `<div class="price p-${P.k}${SKIP.has(f.st)?' p-muted':''}${P.big.length>8?' long':''}${extra}">${esc(P.big)}${P.sub?`<small>${esc(P.sub)}</small>`:''}</div>`}
function urg(f){const r=f.P.rise;if(!r||!OPEN.has(f.st)) return '';const d=days(r.on);return d<=(f.N??1e9)?`<div class=urg>Price rises to ${esc(r.to)} on ${fmtD(r.on)} (in ${d} days), before the deadline</div>`:''}
function why(f){if(!(SKIP.has(f.st)||f.st==='watch')) return '';const w=f.why||(f.skip&&f.skip.local?'Skipped by __J:person__ in this browser (not yet recorded).':f.rec.replace(/^(skip|closed|not eligible|watch)[^:]*:\s*/i,'').slice(0,170));return `<div class=why>${esc(w)}</div>`}
function row(f){const sc=subCat(f);return `<li class=row tabindex=0 data-id="${esc(f.id)}">${badge(f)}<div><div class=nm>${esc(f.name)}</div>${why(f)||`<div class=ct>${sc?'Entered: '+esc(sc):f.st==='submitted'?'Category not recorded':esc(f.cat)}</div>`}${f.st==='submitted'&&f.sub&&/not yet received/.test(f.sub.confirmation||'')?`<div class=prog>${esc(f.sub.confirmation[0].toUpperCase()+f.sub.confirmation.slice(1))}</div>`:''}${f.prog&&f.st!=='submitted'?`<div class=prog>${esc(f.prog)}</div>`:''}${urg(f)}${f.risk&&!SKIP.has(f.st)&&f.st!=='submitted'?`<div class=risk>${esc(f.risk)}</div>`:''}</div><div class=rt>${dline(f)}${chip(f)}</div></li>`}
// ---- panel
const ck=(id,i)=>'__J:store__-sub:'+id+':'+i;
function ans(a){
  const lab=`<span class=al>${esc(a.l)}</span>${a.r?'<span class=req>required</span>':''}${a.c?'<span class=call>your call</span>':''}`;
  if(a.k==='o') return `<div class=ans><div class=ah><div>${lab}</div><span class=own>OWN · yours, not stored</span></div>${a.n?`<div class=an>${esc(a.n)}</div>`:''}</div>`;
  const val=a.k==='p'?a.v:T[a.v];
  return `<div class=ans><div class=ah><div>${lab}${a.dl?` · <a href="${esc(a.dl)}" download>download</a>`:''}</div><button class=cp data-copy="${esc(val)}"${a.k==='p'?' data-path':''}>${a.k==='p'?'Copy path':'Copy'}</button></div>${a.k==='p'?`<div class=pathline>${esc(val)}</div>`:`<div class=av>${esc(val)}</div>`}${a.n?`<div class=an>${esc(a.n)}</div>`:''}</div>`;
}
function head(f){$('#ph').innerHTML=`<span class="mini p-${f.P.k}${SKIP.has(f.st)?' p-muted':''}">${esc(f.P.big)}</span><span class=t>${esc(f.short)}</span><button class=x aria-label=Close data-close>×</button>`}
function openFest(id){
  const f=F.find(x=>x.id===id); if(!f) return;
  const paid=f.P.k!=='free', isOpen=OPEN.has(f.st), skip=SKIP.has(f.st);
  head(f);
  const facts=`<dl class=facts><dt>How</dt><dd>${esc(f.platform)}</dd><dt>Deadline</dt><dd>${esc(fmtD(f.dl,true))}${f.N!==null?` (${f.N<0?-f.N+' days ago':'in '+f.N+' days'})`:''}${f.dln?`<div class="small mut">${esc(f.dln)}</div>`:''}</dd><dt>Fee</dt><dd>${esc(f.feeText)}</dd>${f.prog&&f.st!=='submitted'?`<dt>Progress</dt><dd><b>${esc(f.prog)}</b></dd>`:''}${f.sub?`<dt>Submitted</dt><dd>${esc([fmtD(f.sub.date,true),f.sub.via,f.sub.category,f.sub.fee].filter(x=>x&&!/not recorded/.test(x)).join(' · '))}</dd>`:''}${f.skip?`<dt>Skipped</dt><dd>by ${esc(f.skip.by||'')} on ${esc(fmtD(f.skip.date,true))}</dd>`:''}${f.risk&&!skip?`<dt>Risk</dt><dd>${esc(f.risk)}</dd>`:''}</dl>`;
  const acts=f.actions&&f.actions.length?f.actions.map(([l,h],i)=>`<a class="btn${i?'':' pri'}" href="${esc(h)}"${/^mailto:/.test(h)?'':' target=_blank rel=noopener'}>${esc(l)}</a>`).join(''):(f.link?`<a class="btn pri" href="${esc(f.link)}" target=_blank rel=noopener>Open submission page</a>`:'');
  const mats=[...f.mats, ...(f.steps.length?[{l:'Form filled with the answers below'},{l:(f.P.k==='free'?'Submitted (free)':'Fee paid, after __J:person__ said yes with the amount')}]:[])];
  const mh=mats.map((m,i)=>`<div class=chk><input type=checkbox id="c${i}" data-k="${esc(ck(f.id,i))}"><label for="c${i}">${esc(m.l)}${m.p?`<div class=pathline>${esc(m.p)}</div>`:''}</label>${m.p?`<button class=cp data-path data-copy="${esc(m.p)}">Copy path</button>`:''}</div>`).join('');
  const sh=f.uses?D.shared[f.uses]:null;
  const skipBtn=isOpen?`<button class=btn data-skip="${esc(f.id)}">Skip this festival</button>`:(f.skip&&f.skip.local?`<button class=btn data-unskip="${esc(f.id)}">Undo skip</button>`:'');
  const work=(skip||f.st==='watch')?`<p class=mut style="margin-top:14px">${esc(ST[f.st])}${f.skip?` by ${esc(f.skip.by)} ${esc(fmtD(f.skip.date,true))}`:''}${f.why?`. ${esc(f.why)}`:''} ${f.st==='watch'?'Nothing to do until a call opens.':'Nothing to do.'} ${f.skip&&f.skip.local?'Marked in this browser only: the instruction for the producer was copied; it becomes permanent once recorded in skips.json.':f.skip?'Kept for the record.':''}</p>`:`
   <h3>Steps</h3>${f.steps.length?`<ol class=steps>${f.steps.map(s=>`<li>${esc(s)}</li>`).join('')}</ol>`:'<p class=mut>No steps recorded.</p>'}
   <h3>Checklist</h3>${mh||'<p class=mut>Nothing listed.</p>'}
   <h3>Form answers (${f.rows.length})</h3>${sh?`<p class="small mut">This festival also reads the shared <b>${esc(sh.t)}</b>: <button class=cp data-kit>Kit</button></p>`:''}${f.rows.map(ans).join('')||'<p class=mut>No form fields recorded.</p>'}`;
  $('#pb').innerHTML=`<h2>${esc(f.name)}</h2>${badge(f)} ${chip(f)}${paid&&isOpen?`<div class=yes>Needs __JT:person_s__ yes and amount before paying${f.P.k==='paid'?` (${esc(f.P.big)})`:''}.</div>`:''}${urg(f)}
   <h3>How to submit</h3>${facts}<p style="margin-top:12px">${skip?'':acts} <button class=btn data-kit>Open the Kit</button> ${skipBtn}</p>${work}
   <details class=more><summary>More: recommendation, prize, nationality, open questions</summary><dl class=facts style="margin-top:8px"><dt>Reading</dt><dd>${esc(f.rec)}</dd>${f.prize?`<dt>Prize</dt><dd>${esc(f.prize)}</dd>`:''}${f.nat?`<dt>Nationality</dt><dd>${esc(f.nat)}</dd>`:''}<dt>Category</dt><dd>${esc(f.cat)}</dd>${f.after.length?`<dt>After</dt><dd>${esc(f.after.join(' '))}</dd>`:''}${f.unconf.length?`<dt>Unconfirmed</dt><dd>${esc(f.unconf.join(' '))}</dd>`:''}</dl></details>`;
  $('#pb').querySelectorAll('input[type=checkbox]').forEach(c=>{c.checked=localStorage.getItem(c.dataset.k)==='1';});
  show(); S.open=id; writeHash();
}
function openKit(){
  const fromFest=S.open&&S.open!=='kit'; if(fromFest) S.back=S.open;
  $('#ph').innerHTML=`${fromFest?'<button class=bk data-back aria-label=Back>←</button>':''}<span class=t>Kit · shared files and texts</span><button class=x aria-label=Close data-close>×</button>`;
  const secs=[...D.kit.map((s,i)=>({id:'k'+i,t:s.t,items:s.items})),...__SHARED_KEYS__.map(k=>({id:'k-'+k,t:D.shared[k].t,url:D.shared[k].url,items:D.shared[k].items}))];
  const short=t=>t.replace(/ \(.*\)$/,'')__NAV_SHORT__;
  const one=it=>it.k?ans(it):ans({l:it.l,k:'p',v:it.p,dl:it.rel&&/\.(srt|vtt|pdf|txt|md)$/.test(it.rel)?it.rel:''});
  $('#pb').innerHTML=`<p class="small mut">One place for what every form reuses.<span class=hint-ctrl> Paths copy for the file picker (Ctrl+L).</span></p><nav class=kitnav>${secs.map(s=>`<a href="#" data-jump="${s.id}">${esc(short(s.t))}</a>`).join('')}</nav>`+
    secs.map(s=>`<h3 id="${s.id}">${esc(s.t)}</h3>${s.url?`<p class=small><a href="${esc(s.url)}" target=_blank rel=noopener>${esc(s.url)}</a></p>`:''}${s.items.map(one).join('')}`).join('');
  if(!fromFest){S.open='kit';writeHash();} show();
}
function show(){$('#panel').classList.add('on');$('#scrim').classList.add('on');$('#pb').scrollTop=0;}
function close(){$('#panel').classList.remove('on');$('#scrim').classList.remove('on');S.open='';S.back='';writeHash();}
document.addEventListener('click',async e=>{
  const t=e.target;
  if(t.closest('[data-close]')||t.id==='scrim') return close();
  if(t.closest('[data-back]')) return openFest(S.back);
  const j=t.closest('[data-jump]'); if(j){e.preventDefault();const h=document.getElementById(j.dataset.jump);$('#pb').scrollTop=h.offsetTop-8;return;}
  if(t.closest('[data-kit]')||t.id==='kitopen') return openKit();
  const sb=t.closest('[data-skip],[data-unskip]'); if(sb){const id=sb.dataset.skip||sb.dataset.unskip, f=F.find(x=>x.id===id), undo=!!sb.dataset.unskip, line=skipLine(f,undo);
    try{await navigator.clipboard.writeText(line)}catch(_){const ta=document.createElement('textarea');ta.value=line;document.body.append(ta);ta.select();document.execCommand('copy');ta.remove()}
    if(undo){localStorage.removeItem(LSK+id);f.st=f.st0||'todo';delete f.skip;}else{localStorage.setItem(LSK+id,iso(today));f.st0=f.st;f.st='skipped';f.skip={by:'__J:person__',date:iso(today),local:1};}
    stats();list();openFest(id);return;}
  const g=t.closest('[data-go]'); if(g){const k=g.dataset.go;Object.assign(S,{t:k==='submitted'||k==='skipped'?k:'todo',free:k==='free',paid:k==='paid',hidewait:false});return list();}
  const cp=t.closest('.cp[data-copy]'); if(cp){const v=cp.dataset.copy;try{await navigator.clipboard.writeText(v)}catch(_){const ta=document.createElement('textarea');ta.value=v;document.body.append(ta);ta.select();document.execCommand('copy');ta.remove()}const o=cp.textContent;cp.textContent='Copied';cp.classList.add('ok');setTimeout(()=>{cp.textContent=o;cp.classList.remove('ok')},1200);return;}
  const tb=t.closest('#tabs button'); if(tb){S.t=tb.dataset.t;S.paid=false;return list();}
  const r=t.closest('.row'); if(r) return openFest(r.dataset.id);
});
document.addEventListener('change',e=>{const c=e.target;if(c.dataset&&c.dataset.k){c.checked?localStorage.setItem(c.dataset.k,'1'):localStorage.removeItem(c.dataset.k);}
  if(c.id==='free'){S.free=c.checked;if(c.checked)S.paid=false;list()} if(c.id==='hidewait'){S.hidewait=c.checked;list()}});
$('#q').addEventListener('input',e=>{S.q=e.target.value;list()});
document.addEventListener('keydown',e=>{
  if(e.key==='Escape'){if($('#panel').classList.contains('on'))close();else if(document.activeElement===$('#q')){$('#q').value='';S.q='';list();$('#q').blur()}}
  else if(e.key==='/'&&!/INPUT|TEXTAREA/.test(document.activeElement.tagName)){e.preventDefault();$('#q').focus()}
  else if(e.key==='Enter'&&document.activeElement.classList.contains('row')) openFest(document.activeElement.dataset.id);
});
function route(){readHash(); list(); if(S.open==='kit') openKit(); else if(S.open) openFest(S.open); else if($('#panel').classList.contains('on')){$('#panel').classList.remove('on');$('#scrim').classList.remove('on')}}
window.addEventListener('hashchange',route);
stats(); route();
</script></body></html>
"""


if __name__ == "__main__":
    main()
