#!/usr/bin/env python3
"""Prefill a festival's PDF entry form with the film's fields; the personal fields and the signature stay empty.

A festival that takes entries by email often sends a PDF with form fields. This fills the film's own fields (title,
running time, year, credited names, category) from a spec file and leaves every personal field
empty for the filmmaker: name, address, city, state, zip, email, phone, birth date, signature, date. The script
refuses to fill a field whose name looks personal, and checks after filling that those fields are still empty.
The filmmaker reads the form, fills their own details and signs it themselves; this tool never stores a signature.

  python3 fill_pdf_form.py --list entry-rules.pdf                    # the form's fields, their kinds and choices
  python3 fill_pdf_form.py spec.json --out 13-final/launch/out/festival/<id>/entry-form-prefilled.pdf

spec.json (templates/pdf-form.json): {"source": "<the blank PDF, relative to spec.json>", "pages": [2] (optional,
1-based pages to keep), "fill": {"<field name>": "<value>"}, "choices": {"<radio or checkbox group>": "/<export
value>"}, "never": [extra field names that must stay empty], "font": "/Helv 11 Tf 0 g"}.
The output is never overwritten: an existing file with the same text and field values is kept, a different one
stops the script (give the new one a new name). Needs qpdf; pdftotext for the comparison.
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

PERSONAL = re.compile(r"\b(name|address|street|city|state|zip|postal|e-?mail|phone|mobile|birth|dob|signature|sign|date|"
                      r"member(?:ship)?|passport|nationality|citizenship|ssn|tax|contact|telephone|country|surname|firstname|lastname)\b", re.I)
CREDIT_OK = re.compile(r"\b(film|films|title|director|directors|producer|producers|writer|writers|company)\b", re.I)


def run(*a, ok=(0,)):
    r = subprocess.run(a, capture_output=True, text=True)
    if r.returncode not in ok:
        sys.exit(f"{a[0]} failed ({r.returncode}): {r.stderr.strip()[:400]}")
    return r.stdout


def fields_of(pdf: Path):
    return json.loads(run("qpdf", "--json", "--json-key=acroform", str(pdf)))["acroform"]["fields"]


def personal(name: str) -> bool:
    """A field that holds the person's own details. 'Film's director' or 'Title' are credits, not personal."""
    label = re.sub(r"(?<=[a-z])(?=[A-Z])", " ", name.replace("_", " "))
    if CREDIT_OK.search(label):
        label = re.sub(r"\bname\b", "", label, flags=re.I)
    return bool(PERSONAL.search(label))


def same_pdf(a: Path, b: Path) -> bool:
    """Same text and same form values (qpdf IDs and dates differ on every run)."""
    def sig(p):
        return run("pdftotext", "-layout", str(p), "-"), sorted(
            (f["fullname"], str(f.get("value")), f.get("annotation", {}).get("appearancestate", "")) for f in fields_of(p))
    return sig(a) == sig(b)


def fill(spec: dict, base: Path, work: Path) -> Path:
    src = (base / spec["source"]).resolve()
    if not src.is_file():
        sys.exit(f"no source PDF: {src}")
    p = work / "pages.pdf"
    if spec.get("pages"):
        run("qpdf", "--empty", "--pages", str(src), ",".join(map(str, spec["pages"])), "--", str(p))
    else:
        run("qpdf", str(src), str(p))
    never = set(spec.get("never", []))
    for name in set(spec.get("fill", {})) | set(spec.get("choices", {})):
        if name in never or personal(name):
            sys.exit(f"'{name}' looks like a personal field: it stays empty for the filmmaker (remove it from fill)")
    ids = {}
    for f in fields_of(p):
        ids.setdefault(f["fullname"], []).append(f["object"])
    doc = json.loads(run("qpdf", "--json=2", "--json-key=qpdf", str(p)))
    objs = doc["qpdf"][1]
    upd = {}
    root = objs["trailer"]["value"]["/Root"]
    afref = objs["obj:" + root]["value"]["/AcroForm"]
    a = objs["obj:" + afref]; a["value"]["/NeedAppearances"] = True; upd["obj:" + afref] = a
    font = spec.get("font", "/Helv 11 Tf 0 g")
    for name, val in spec.get("fill", {}).items():
        if name not in ids:
            sys.exit(f"no field '{name}' in the form (see --list)")
        for ref in ids[name]:
            o = objs["obj:" + ref]; o["value"]["/V"] = "u:" + val; o["value"]["/DA"] = "u:" + font; upd["obj:" + ref] = o
    for group, choice in spec.get("choices", {}).items():
        kids = ids.get(group) or sys.exit(f"no field group '{group}' in the form")
        parent = objs["obj:" + kids[0]]["value"].get("/Parent")
        target = parent or kids[0]
        o = objs["obj:" + target]; o["value"]["/V"] = choice; upd["obj:" + target] = o
        hit = 0
        for ref in kids:
            k = objs["obj:" + ref]
            if choice in k["value"].get("/AP", {}).get("/N", {}):
                k["value"]["/AS"] = choice; upd["obj:" + ref] = k; hit += 1
        if hit != 1:
            sys.exit(f"choice {choice} of '{group}' found {hit} times (see --list for the export values)")
    uj = work / "upd.json"; uj.write_text(json.dumps({"qpdf": [doc["qpdf"][0], upd]}))
    out = work / "filled.pdf"
    run("qpdf", str(p), f"--update-from-json={uj}", "--generate-appearances", str(out), ok=(0, 3))   # 3 = warnings only
    got = {f["fullname"]: f.get("value") for f in fields_of(out)}
    for k, v in spec.get("fill", {}).items():
        if got.get(k) != "u:" + v:
            sys.exit(f"'{k}' reads back as {got.get(k)!r}, not the value given")
    left = [k for k in got if (k in never or personal(k)) and got.get(k) not in (None, "", "u:")]
    if left:
        sys.exit(f"personal fields are not empty after the fill: {left}")
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("spec", type=Path, help="spec.json, or the PDF with --list")
    ap.add_argument("--out", type=Path)
    ap.add_argument("--list", action="store_true", help="list the PDF's fields (name, kind, value, choices) and stop")
    a = ap.parse_args()
    if a.list:
        for f in fields_of(a.spec):
            ap_ = f.get("annotation", {})
            ch = f.get("choices") or ""
            print(f"{f['fullname']!r:40} {f.get('fieldtype', '')} {'PERSONAL ' if personal(f['fullname']) else ''}"
                  f"value={f.get('value')!r} {ch} {ap_.get('appearancestate', '')}")
        return
    if not a.out:
        sys.exit("give --out")
    spec = json.loads(a.spec.read_text(encoding="utf-8"))
    a.out.parent.mkdir(parents=True, exist_ok=True)
    # the work folder sits beside the output: a rename from /tmp fails across filesystems (EXDEV)
    with tempfile.TemporaryDirectory(dir=a.out.parent, prefix=".fill-") as t:
        tmp = fill(spec, a.spec.parent, Path(t))
        if a.out.exists():
            if same_pdf(a.out, tmp):
                print(f"{a.out}: unchanged"); return
            sys.exit(f"{a.out} exists and differs: give the new form a new name (files are never overwritten)")
        tmp.replace(a.out)
    print(f"wrote {a.out}: {len(spec.get('fill', {}))} fields and {len(spec.get('choices', {}))} choices filled; personal fields left empty")


if __name__ == "__main__":
    main()
