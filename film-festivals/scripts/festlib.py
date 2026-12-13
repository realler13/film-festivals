"""festlib: the shared reader for the film-festivals scripts (imported by them; not run on its own).

One film's festival data lives in one folder, by default `13-final/launch/festivals/`, with `film.json` in it.
film.json holds everything that used to be a constant inside a film's own builder: the file table, the stage
labels, the release text, the page's words, the Kit. The other data files (festivals.json, submit.json, fees.json,
answers.json, form-answers.json, PAPERWORK.md, skips.json, platform profiles) are named in film.json "data", so a
film that already has its own file names keeps them.

Paths in film.json are relative: "root" is the project root relative to the data folder (default "../../.."),
file paths are relative to the root, upload names relative to the upload folder. An absolute path in any data file
is an error found by check_entry.py.
"""
from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path

DATA_DEFAULTS = {
    "festivals": "festivals.json", "plan": "submit.json", "fees": "fees.json", "answers": "answers.json",
    "form_answers": "form-answers.json", "form_fields": "form-fields.json", "paperwork": "PAPERWORK.md",
    "skips": "skips.json", "skip_audit": None, "profiles": {},
}
# A line in any data file that names a path on one machine (checked by check_entry.py and build_packages.py).
ABS_PATH = re.compile(r"(?<![\w.:/])(?:/(?:home|Users|root|mnt|media|tmp|var)/|~/|[A-Za-z]:\\\\)")


def strings(obj, where=""):
    """Every string inside a JSON value, with where it sits (for the absolute-path and privacy checks)."""
    if isinstance(obj, str):
        yield where, obj
    elif isinstance(obj, dict):
        for k, v in obj.items():
            yield from strings(v, f"{where}.{k}" if where else str(k))
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            yield from strings(v, f"{where}[{i}]")


_WARNED = set()   # unconfirmed submissions already reported in this run


def die(msg: str):
    sys.exit(f"film-festivals: {msg}")


class Film:
    """film.json plus the data files it names. `Film(path)` with path = film.json or the folder holding it."""

    def __init__(self, path, root: Path | None = None):
        p = Path(path)
        self.cfg_path = p / "film.json" if p.is_dir() else p
        if not self.cfg_path.is_file():
            die(f"no film.json at {self.cfg_path} (start from templates/film.json)")
        self.cfg = json.loads(self.cfg_path.read_text(encoding="utf-8"))
        self.dir = self.cfg_path.parent.resolve()
        self.root = (root or (self.dir / self.cfg.get("root", "../../.."))).resolve()
        self.data = {**DATA_DEFAULTS, **self.cfg.get("data", {})}
        self.film = self.cfg.get("film", {})
        self.title = self.film.get("title", "the film")
        self.files = self.cfg.get("files", {})
        self.stages = {s["key"]: s for s in self.cfg.get("stages", [])}
        if not self.stages:
            die("film.json has no stages")
        self._cache = {}

    # ---- data files
    def path(self, role: str) -> Path | None:
        name = self.data.get(role)
        return (self.dir / name) if name else None

    def has(self, role: str) -> bool:
        p = self.path(role)
        return bool(p and p.is_file())

    def J(self, role: str, default=None):
        """A JSON data file by its role (festivals, plan, fees, answers, ...); `default` when it does not exist."""
        if role not in self._cache:
            p = self.path(role)
            if not (p and p.is_file()):
                if default is not None:
                    return default
                die(f"missing data file for '{role}': {p}")
            d = json.loads(p.read_text(encoding="utf-8"))
            if role in ("requirements", "links_given") and isinstance(d, dict):
                d = {k: v for k, v in d.items() if not k.startswith("_")}   # overlays keyed by festival id
            self._cache[role] = d
        return self._cache[role]

    def skip_lists(self):
        """[(who, entry)] from the plan's skipped lists. film.json "skip_lists" names the lists per kind:
        {"filmmaker": [...], "audit": [...], "plan": [...]} (defaults: skipped_by_filmmaker, skipped_by_audit, skipped)."""
        names = {"filmmaker": ["skipped_by_filmmaker"], "audit": ["skipped_by_audit"], "plan": ["skipped"],
                 **self.cfg.get("skip_lists", {})}
        sj = self.J("plan")
        return [(who, e) for who, keys in names.items() for k in keys for e in sj.get(k, [])]

    def profile(self, key: str):
        name = (self.data.get("profiles") or {}).get(key)
        p = self.dir / name if name else None
        return json.loads(p.read_text(encoding="utf-8")) if p and p.is_file() else None

    # ---- the file table
    def file_path(self, key: str) -> Path | None:
        f = self.files.get(key)
        if f is None:
            die(f"file key '{key}' is not in film.json files")
        return (self.root / f["path"]) if f.get("path") else None

    def file_label(self, key: str) -> str:
        return self.files[key]["label"]

    def video_keys(self) -> set:
        return {k for k, f in self.files.items() if f.get("video")}

    def rel(self, p: Path) -> str:
        return str(Path(p).relative_to(self.root))

    # ---- plan order
    def ordered(self):
        """(festivals.json, festivals by id, the plan entries in page order)."""
        fj = self.J("festivals")
        byid = {f["id"]: f for f in fj["festivals"]}
        plan = self.J("plan")["festivals"]
        if len(byid) != len(fj["festivals"]) or len({e["id"] for e in plan}) != len(plan):
            die("a festival id occurs twice in the catalog or plan")
        for e in plan:
            if e["when"] not in self.stages:
                die(f"{e['id']}: when '{e['when']}' is not a stage in film.json")
            if e["id"] not in byid:
                die(f"{e['id']}: in the plan but not in festivals.json")
            if self.stages[e["when"]]["status"] == "submitted":
                if not confirmed(e.get("submission") or byid[e["id"]].get("submitted")):
                    # one entry without a confirmation must not stop the whole build (a dry run on a real film, 13 Dec 2026):
                    # it is built as recorded and check_entry.py fails it until the confirmation is recorded
                    if e["id"] in _WARNED:
                        continue
                    _WARNED.add(e["id"])
                    print(f"WARN {e['id']}: recorded as submitted without a confirmation from the filmmaker or "
                          f"platform: record it (check_entry.py fails this entry until then)", file=sys.stderr)
        entries = sorted(plan, key=lambda e: (self.stages[e["when"]]["order"], byid[e["id"]]["deadline"]))
        return fj, byid, entries

    # ---- PAPERWORK.md
    def paperwork(self) -> dict:
        """PAPERWORK.md sections as plain text, by heading. Table header and separator rows are dropped, the
        other rows become lines (cells joined by ': ', or a per-heading format); source notes named in film.json
        paperwork.skip_prefixes / skip_regex are dropped; markdown marks are removed."""
        if "paperwork" in self._cache:
            return self._cache["paperwork"]
        pc = self.cfg.get("paperwork", {})
        skip_pre = tuple(pc.get("skip_prefixes", ["Source:", "Basis:"]))
        skip_re = [re.compile(r) for r in pc.get("skip_regex", [])]
        fmts = pc.get("table_formats", [])
        lines = self.path("paperwork").read_text(encoding="utf-8").splitlines()
        sep = re.compile(r"^\|\s*:?-{2,}")
        secs, cur = {}, None
        for i, line in enumerate(lines):
            if line.startswith("## "):
                cur = line[3:].strip(); secs[cur] = []
            elif cur is not None:
                nxt = lines[i + 1].strip() if i + 1 < len(lines) else ""
                s = line.strip()
                if s.startswith("|") and (sep.match(s) or sep.match(nxt)):
                    continue                     # a separator, or the header row above one
                secs[cur].append(line)
        out = {}
        for h, body in secs.items():
            keep = []
            for ln in body:
                s = ln.strip()
                if s.startswith(skip_pre) or any(r.search(s) for r in skip_re):
                    continue
                if s.startswith("|"):
                    cells = [c.strip() for c in s.strip("|").split("|")]
                    fmt = next((f["format"] for f in fmts if h.startswith(f["heading_starts"])), None)
                    s = fmt.format(*cells) if fmt else ": ".join(c for c in cells[:2] if c)
                s = re.sub(r"^> ?", "", s)
                s = re.sub(r"^- ", "", s)
                s = s.replace("**", "").replace("`", "")
                keep.append(s)
            out[h] = re.sub(r"\n{3,}", "\n\n", "\n".join(keep).strip())
        self._cache["paperwork"] = out
        return out

    def section(self, start: str) -> str:
        pw = self.paperwork()
        hits = [h for h in pw if h.startswith(start)]
        if len(hits) != 1:
            die(f"PAPERWORK.md: '{start}' matches {hits}")
        return pw[hits[0]]

    def text(self, v: str) -> str:
        """A value: 'paperwork:<heading start>' (or 'text:<heading start>') is that section; anything else as is."""
        for pre in ("paperwork:", "text:"):
            if v.startswith(pre):
                return self.section(v[len(pre):])
        return v

    # ---- {key} tokens in step text
    def resolve(self, s: str, name) -> str:
        """Replace {key} tokens (a files key, or an alias of several keys from film.json token_aliases)."""
        aliases = self.cfg.get("token_aliases", {})

        def sub(m):
            k = m.group(1)
            if k in aliases:
                return " and ".join(name(x) for x in aliases[k])
            return name(k)
        return re.sub(r"\{([a-z0-9-]+)\}", sub, s)

    def fmt(self, s: str, **kw) -> str:
        """film.json text with {title}, {release_short}, {person} ({Person} at a sentence start) and keywords filled in."""
        person = self.cfg.get("person", "the filmmaker")
        vals = {"title": self.title, "release_short": self.film.get("release", {}).get("short", "the release"),
                "person": person, "Person": person[:1].upper() + person[1:], **kw}
        return s.format(**vals)


def write_text(dst: Path, text: str):
    """Write beside the final name, then rename into place (a reader never sees half a file)."""
    dst.parent.mkdir(parents=True, exist_ok=True)
    tmp = dst.with_name(dst.name + ".part")
    tmp.write_text(text, encoding="utf-8")
    tmp.replace(dst)


def place_link(src: Path, dst: Path, mode: str = "hard"):
    """Put src at dst as a hard link (default) or a symbolic link; an older link of another file is replaced.
    Never copies: the project keeps its files where they are, the upload folder only points at them."""
    src = Path(src)
    if not src.is_file():
        die(f"missing: {src}")
    dst.parent.mkdir(parents=True, exist_ok=True)
    if dst.exists() or dst.is_symlink():
        if dst.exists() and os.path.samefile(src, dst):
            return
        dst.unlink()
    if mode == "symlink":
        os.symlink(src.resolve(), dst)
    else:
        os.link(src, dst)


def confirmed(sub):
    """Require a record of the completed entry. A progress note is separate."""
    if not isinstance(sub, dict):
        return False
    for field in ("confirmation", "tracking", "order", "receipt"):
        value = sub.get(field)
        if not value or isinstance(value, bool):
            continue
        text = str(value).strip()
        if text and not re.search(r"^(?:no|none)\b(?!\.?\s*\d)|\bno\s+(?:confirmation|receipt|order|tracking|reference|record|reply|email)\b|\b(?:not|pending|unknown|intent|entering|started|unconfirmed|awaiting|to confirm|tbd|n/a|cart|in progress|should be|will submit|will enter|planning)\b|^<", text, re.I):
            return True
    return False


def payment(fee):
    """Return the recorded (amount, currency). Never infer a payment from a price list."""
    if isinstance(fee, dict):
        amount, cur = fee.get("amount"), fee.get("cur")
        if type(amount) in (float, int) and 0 <= amount < float("inf"):
            if isinstance(cur, str) and re.fullmatch("[A-Z]{3}", cur):
                return amount, cur
            if amount == 0:
                return 0, ""
    text = str(fee).strip()
    if re.fullmatch(r"(?:free|0(?:\.0+)?)(?:\s+[A-Z]{3})?", text, re.I):
        return 0, ""
    m = re.fullmatch(r"([A-Z]{3})\s*(\d+(?:\.\d+)?)", text)
    if m:
        return float(m[2]), m[1]
    return None, ""


def fee_today(fee: dict, day: str):
    """(amount, currency, note) for a dated quote, never a submission receipt."""
    if fee and fee.get("free") is True:
        return 0, "", "free"
    for step in (fee or {}).get("steps") or []:
        if step.get("until") and step["until"] < day:
            continue
        amount, cur = payment(step)
        if amount is None:
            break
        if step.get("from") and step["from"] > day:
            return amount, cur, f"not open until {step['from']}"
        return amount, cur, "approx" if fee.get("approx") else ""
    return None, "", "unknown"
