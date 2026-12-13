# film-festivals

An Agent Skill that prepares a finished film's festival entries and **submits nothing**. It is a plain folder (a
`SKILL.md`, a data reference, scripts and templates) in the open Agent Skills format, so it works in Claude Code,
Codex and Gemini CLI or Antigravity (`agy`) alike. The filmmaker presses every button: logging in, paying,
uploading, signing and sending stay theirs.

What it does:

- searches fresh for every film and request (genre, length, region, budget, dates, AI rules) on the festivals' own
  pages; it ships no festival list, and its examples are fictional;
- puts a second reader on anything that could exclude the film, and keeps the stricter reading;
- reads each call's premiere, online-release, runtime, subtitle and AI-tool rules, and flags festivals that sell
  awards rather than screen films;
- records fees as dated price steps, and keeps a reason for every festival it skips, audited again later;
- builds one package per festival (steps, fields, files, sources, what is unconfirmed) in order of stage, deadline
  and price, plus one shared upload folder and a price-first page;
- makes stills, thumbnails, filled PDF entry forms and dialogue lists at each festival's spec;
- checks links, entries and fees before it reports anything done; an entry counts as submitted only on a
  confirmation from the filmmaker or the platform.

## What it does for us

Our film 7 (a 3:11 music video, title withheld until it is public on 17 Dec 2026) was the first film through it.

| | |
|---|---|
| Calls read | 3 sweep rounds on 8 Dec 2026: 201 rows read on official pages, 26 recommended, 90 maybes, 85 skipped |
| Catalog | 59 festivals with dated sources for deadlines, fees and rules |
| Prepared | 41 packages, one per festival; an upload folder of 129 files (screeners, stills, posters, captions, a Spanish subtitle file, a dialogue list); a submissions page |
| Skipped | 28 calls, each with its reason; the skip audit rechecks them (7 reasons still hold, 2 partly, 16 not checkable from official pages yet, 3 not audited yet) |
| Submitted by the filmmaker | 11 entries on 10 Dec 2026: 6 free, 5 paid (USD 52 and EUR 12 in total), through FilmFreeway, Festhome, Eventival, two festivals' own forms and one by email (sent on his explicit "okay, send it") |
| Still to do | 7 that can enter before release, 7 that need the public link, 16 whose 2027 calls are not open yet |

What it caught along the way: entries listed as free that turned out to be paid; a festival whose platform refuses
entries without Spanish subtitles; a screener link that expires three weeks before one festival screens.

### The dry run (13 Dec 2026)

The skill's scripts rebuilt film 7's packages, upload folder and page from its data in a scratch folder, sending
nothing. The 41 packages, the 41 upload pages and the set of 129 files came out identical to the ones the
filmmaker used. The checks flagged two entries recorded as submitted without a confirmation on file, the screener
link that dies before a festival's dates, and absolute paths left in the film's own data. One fault was in the
skill: a single unconfirmed entry stopped the whole build. Now the build goes on and the entry check fails that
entry until its confirmation is recorded.

## Install

```bash
git clone https://github.com/realler13/film-festivals.git
cp -r film-festivals/film-festivals ~/.claude/skills/     # Claude Code
cp -r film-festivals/film-festivals ~/.agents/skills/     # Codex, Gemini CLI, Antigravity
```

On claude.ai upload `dist/film-festivals.zip` as a skill.

## Run it

Ask the agent things like *"prepare the festival entries for this film"* or *"which festivals can still take it,
cheapest first?"*. It reads the film's final record, searches and reads the calls, and writes the data under
`13-final/launch/festivals/`. Then, from the film's root:

```bash
F=~/.agents/skills/film-festivals/scripts          # or ~/.claude/skills/film-festivals/scripts
data=13-final/launch/festivals/film.json
python3 "$F/check_entry.py" "$data"                # eligibility, confirmations, fees, paths
python3 "$F/check_links.py" "$data"                # screener links and how long they last (offline)
python3 "$F/audit_skips.py" "$data"                # are the skip reasons still true
python3 "$F/build_packages.py" "$data"             # one SUBMIT.md per festival
python3 "$F/build_upload_folder.py" "$data" --dest <upload folder>   # the files and the page
```

Read the gaps and risks even when a check exits 0. `check_links.py --online` sends one HEAD request per link, and
only when the filmmaker agrees.

## How it fits

It works inside the numbered film folder of the [film-skills](https://github.com/realler13/film-skills) method
and reads what its finishing and launch stages leave behind, but runs on its own as long as the film's data files
follow `film-festivals/references/data.md`.

Scripts use Python 3's standard library; the image scripts run with `uv run` (it reads their inline dependencies),
and the PDF tools use qpdf and Chromium. The submissions page uses the page kit of film-skills' `film-books`
skill: put its `scripts/` folder on `PYTHONPATH`.

## Credits and licence

Made by Denis Petrochenkov (realler13) with AI agents: Claude Code, Codex and Antigravity. MIT licence: see
`LICENSE`. Festival names and rules change; the skill says when each fact was read and from where.
