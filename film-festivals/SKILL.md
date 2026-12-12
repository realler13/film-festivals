---
name: film-festivals
description: "Prepares a finished film's festival submissions and submits nothing: a sweep of calls read on official pages with a second reader and the stricter reading kept, laurel-mill signals, premiere, online-release and AI-tool rules, fees as dated price steps, skips that keep their reason and are re-audited, the paperwork and answer bank, one package per festival in order, an upload folder, a price-first submissions page with the Kit, stills and posters at each spec, festival thumbnails, a dialogue list PDF, a translation check, a PDF entry form without personal fields, and checks on links, requirements and entries. Status only from a confirmation; every payment, upload or send waits for the filmmaker's yes. Use when asked to find festivals, prepare the festival pack, build the submissions page, is this festival legit, fill the entry form, make festival stills, make a dialogue list, or re-check the skipped festivals."
---

# Film festivals

Folders: work inside the project layout of film-project; this skill's data and outputs live in
`13-final/launch/festivals/` (data files, `packages/`, `media/` for festival-specific pictures and forms) and the
festival outputs in `13-final/launch/out/festival/`; the upload folder is the film's social folder when there is one
(`<social>/<project>/3-festivals/`), else `13-final/launch/festivals/upload/`. Never create new top-level folders;
run check_layout.py before reporting done.

A page is done only when its screenshots at desktop and 390 px, light and dark, have been looked at.

**This skill prepares and never submits.** It finds and reads calls, writes the film's paperwork, builds a package
per festival and the files the forms take, and checks them. The filmmaker logs in, fills their own details, ticks
the rights boxes, pays and sends. Nothing here pays, uploads, emails, posts or presses a form's submit button; any
such step is named, with its target and amount, and waits for the filmmaker's yes in their own words.

It starts when film-finish has a final master and the recipe exists (both are deliverables festivals ask for), and
runs beside film-launch: the public release date decides which calls are open (section 5).

## 1. The data, and where every fact lives

One fact, one file; every page and package is rebuilt from the data and never edited by hand.

| File (in `13-final/launch/festivals/`) | Holds | Written by |
|---|---|---|
| `film.json` | the film's festival settings: file table, stages, the page's labels, the Kit, links, images, AI profile (`templates/film.json`) | Claude, once per film |
| `festivals.json` | one record per festival, read on its official pages (`templates/festival.json`) | the sweep, by hand |
| `submit.json` | how to submit, per festival: stage, files, steps, fields in the form's order, the recorded submission (`templates/submit.json`) | Claude, from the forms |
| `fees.json` | each fee as dated price steps (`templates/fees.json`) | Claude, from `fee_applies` |
| `PAPERWORK.md` | the texts every form reuses (`templates/PAPERWORK.md`) | Claude drafts, the filmmaker approves |
| `answers.json` | the answer bank: one value per key; personal details are `own`, never stored (`templates/answers.json`) | Claude |
| `form-answers.json`, `form-fields.json` | each form's fields mapped to answer keys, with the form's own limits | Claude, from each form |
| `skips.json` | skips the filmmaker decided, with their words (`templates/skips.json`) | from the filmmaker |
| `links-given.json` | which link each festival received (`templates/links-given.json`) | when an entry is made |
| `requirements.json` (optional) | structured requirements kept outside the records, keyed by festival id | the sweep |

`film.json` maps roles to file names (`data`), so an older project keeps its own names. No absolute paths
anywhere in the data: name files by their key in `film.json` `files`; `check_entry.py` lists every absolute path it
finds. No personal details either: email, phone, address, birth date, nationality, member numbers and passwords are
`own` answers the filmmaker types on the form.

## 2. The sweep

1. **Where to look.** The platforms (FilmFreeway, Festhome, Movibeta, Filmfestplatform, Shortfilmdepot), the
   festivals' own sites, the categories that fit the film's form (music video, short, animation, AI film,
   experimental), and the festivals named by people the filmmaker trusts. Record each search and the date.
2. **Official source first.** Every fact in a record comes from the festival's own pages: rules, call, FAQ, entry
   form. A platform listing is second; an aggregator or a blog is a lead, never a source. Each record keeps its
   `sources` with the date each was read. A fact read only on a listing is marked as such ("Festhome listing says").
3. **Second reader.** A second agent (another model or a fresh session) reads the same official pages for the
   rules that can exclude the film: premiere, online release, runtime, AI, subtitles, fees, rights. Where the two
   readings differ, **the stricter reading is kept** and the record says so (`stricter_reading_kept`), with both
   readings in the text, until the festival answers a question in writing.
4. **What a record says.** Deadline with the time zone (or "No time zone"), the fee that applies on each date, the
   category, cash prize, venue, organiser, materials, premiere and release rules, AI and rights rules, the
   nationality or residence rule, confidence and red flags, and a `recommendation` whose first word the builders read:
   `enter`, `wait`, `submitted`, `skip`, `not eligible`, `closed`, `watch`.
5. **Unknown is a value.** A fact that could not be read is "not recorded" or "not confirmed", and the page shows
   it as a risk. Never fill a gap from memory or from another year's edition.

## 3. Laurel mills and red flags

A laurel mill sells laurels: it takes fees and hands out awards to most entrants, with no venue, no audience and no
named jury. Drop it in the sweep, with the signals in the record (`risk.mill_signals`), so it is not found again.
Signals, any two of which mean a skip unless the filmmaker decides otherwise:

- monthly or "seasonal" editions, many award categories (Best Film by month, Honourable Mention, Finalist,
  Semi-Finalist) and a winners page with hundreds of names;
- no venue, no dates of a screening, no programme from past editions, no named programmers or jury;
- awards, laurels, trophies or certificates sold after selection, or a fee to receive the award;
- the same organiser running many "festivals" with the same template site;
- a fee out of line with the prize and audience (for example USD 595 for a trophy with no cash);
- rules that disagree with themselves on basics (eligibility, dates, judging dated before the close).

A real festival can still be a skip for this film: worth it only for one award, a fee too high for what it gives,
a category that does not fit. Say which, in one line the page can show (`red_flag_reason`).

## 4. Skips keep their reason, and are audited again

A skip is a decision with a reason, not a deletion. The record stays, the plan's `skipped_by_filmmaker` (the
filmmaker's skips) or `skipped_by_audit` lists name it, and the page shows it under Skipped with the reason.

Reasons go stale: a festival answers a question, publishes its rules, opens a category. `audit_skips.py` lists every
skip with the result of its last audit, written as `reason_holds`:

- `yes`: the reason was re-read on the official pages and still holds;
- `partly`: part of it holds (say which);
- `no`: it no longer holds; the festival comes back to the to-do list;
- `unverifiable`: the pages could not be read (closed, gone, a login wall).

A skip is due again when it was never audited, holds `no` or `unverifiable`, is older than 30 days, or its
`re_audit_on` date has come. The audit is read work, done with the same official-source rule as the sweep; nothing
is sent to a festival to check a skip.

## 5. Premiere and online release

Read every call's premiere and release rules against the film's real dates (`film.json` `film.release`):

- **"Premiere"** (world, international, national, regional): the film must not have screened, or been public
  online, in that area before the festival. A public YouTube release ends most premiere status worldwide.
- **"Not available online"** or **"not publicly available"**: an unlisted or password link usually passes, a public
  upload does not. A private screener link is not a release.
- **"Made after"** a date, or **"completed in"** a year: the completion date, from `FINAL.md`.
- **A festival that needs the public link** (an online festival, a contest judged by views): it waits for the
  release; its stage is `after_release` and the page groups it under "Waiting for" the release date.

When a rule could read two ways, the second reader and the stricter reading decide (section 2). Before the public
release, list the calls that a release would close, so the filmmaker can decide in time whether to enter them first.

## 6. AI tools

Many calls now have AI rules. Read them as rules, not as mood:

- banned tools or kinds (`banned`), a fully-AI film banned (`fully_ai_banned`), tools that must be used
  (`required_tools`, for a sponsor's contest), a minimum number of tools (`min_tools`), a disclosure form;
- an AI festival or category that asks how the film was made.

The answers come from the film's own record: `PAPERWORK.md` "AI tools and workflow note" and "Tools list with
versions", built from the recipe and the production journal (film-finish), with versions "as recorded" or "not
recorded". Never write a disclosure fresh per form, never round a tool away, never claim a human did what a model
did. `film.json` `ai_profile` lists the tools once; `check_entry.py` compares it with each festival's `ai` rule and
calls a fully-AI ban a risk to read, not a pass.

## 7. The paperwork and the answer bank

`PAPERWORK.md` holds the texts every form reuses, one heading each (`templates/PAPERWORK.md`): title and basics,
logline, short and long synopsis, the AI note and tools list, human roles, director bio (a draft the filmmaker
approves), the rights and consents statement (the filmmaker reads and ticks every box), credits as in the end
crawl, technical specs. Plain factual English; word counts after every edit; facts only from the project's files.

`answers.json` maps keys to values; `form-answers.json` maps each form's fields to keys, in the form's order, with
the form's limits (characters, words). A value can point at a paperwork section (`paperwork:Short synopsis`) or at a
file in the upload folder (`path:festivals/...`). Fields marked `call` are the filmmaker's decision (the genre,
the country of production, which category); the page shows them in a different colour.

## 8. Order of the packages

`build_packages.py` writes one `packages/NN-id/SUBMIT.md` per planned festival, in this order: submitted first
(the record), then by stage (`film.json` `stages`: possible today, after the release, later, blocked), and inside a
stage by deadline, soonest first. Closed festivals get a card, skipped ones a summary card. Each SUBMIT.md says when,
deadline with its note, category, the fee that applies, the link kind, the form's address, the files (paths from
the project), the steps with `{file}` tokens resolved, every field with its value, what to do after, and what is
still unconfirmed.

The page (`build_submissions_page.py`) puts the **price first**: the total at today's prices, what was spent, the
next deadline, and each festival as a card with the fee that applies today and the next price step. Its tabs: To do
(submit now; waiting for the release; later; held for the next film; watch), Submitted, Skipped, All. Filters: free
only, hide the waiting ones, search. Each card opens a panel with how to submit, steps, files and form answers with
copy buttons; the Kit holds what every form reuses. The page sends nothing: Skip marks a card in the browser only and
copies a one-line instruction; the skip becomes real when it is written to `skips.json` and the page is rebuilt.

## 9. Status only from a confirmation

A festival is `submitted` only when there is a confirmation: an order or tracking number, a receipt, the platform's
confirmation page, the festival's email. `submission` in `submit.json` records the date, platform, category, fee
paid and the confirmation as it reads (`"confirmation": "FilmFreeway order 1234567, email of 10 Dec"`). A started
form, a cart, "should be done" or "the filmmaker said they would" is not a submission; the stage stays where it was
and the page can note "started". `check_entry.py` fails a submitted entry without a confirmation, or one that says
"pending" or "not yet", and warns when it has no reference number or an unchecked receipt for a paid entry.

## 10. Every outward action needs the filmmaker's yes

Ask, naming the action, the target and the amount, and wait for a yes in the filmmaker's own words, before:
paying a fee; uploading a file to a platform, a bucket or a drive; making a link public or sharing a folder;
sending an email or a festival's contact form; pressing submit on any form; posting about a selection. A yes covers
that one action. The skill's own checks are offline; `check_links.py --online` sends one HEAD request per link and
is run only when the filmmaker agrees.

## 11. Pictures and files at each festival's spec

- **Stills and posters**: `make_images.py` with `templates/images.json`. Stills are exact frames of the master
  (zero-based, decoded with an exact BT.709 conversion) or the filmmaker's photos from a folder they name. Sets at
  each festival's size, dpi written into the JPEG (300 dpi for print), a size cap that lowers quality in steps and
  records it. Posters are a 2:3 crop of a frame with the title and a line or two; an enlargement is recorded as
  `enlarged_by`. Look at every poster before it goes in the Kit.
- **Festival thumbnails**: `make_thumbnails.py` with `templates/thumbnails.json`: real frames, the title in the
  film's own type, no channel logo (that is only with `--youtube`, for film-launch). Never replaces a file.
- **Dialogue list**: `make_dialogue_list.py` makes an A4 PDF from the caption file (SRT or WebVTT), with a second
  language column from a translation with identical timings.
- **Subtitle translations**: `check_subs_translation.py` fails a translation whose cue count or timings differ from
  the original, a line over 42 characters or a cue over 2 lines; warns on cues left untranslated and fast reading.
  The filmmaker or a native reader approves the translation's words.
- **PDF entry forms**: `fill_pdf_form.py --list` names the fields; a spec (`templates/pdf-form.json`) fills the
  film's fields only and refuses every personal field (name, address, email, phone, birth date, signature, date);
  the filled copy is checked by reading it back. The filmmaker fills their own details and signs.
- **Screener links**: `film.json` `links` lists each link with its visibility and how long it lives.
  `check_links.py` fails a festival given a link that dies before the festival needs it (a storage bucket's
  lifecycle rule, a trial account) and names the links that last.

## 12. Checks before reporting

- `check_entry.py film.json`: per planned festival, the requirements against the film (subtitles, images, premiere,
  link, AI, runtime, deliverables), the submission record, deadlines, sources, fees; absolute paths in the data.
- `check_links.py film.json`: links against the festivals' needs.
- `audit_skips.py film.json`: skips due for a re-check.
- `build_packages.py film.json --check`: the packages are current.
- The page's screenshots at 1440 and 390 px, light and dark, in the states that matter: the list, a panel with its
  form answers, the Kit, Submitted, Skipped, free only, an empty search.

## 13. Scripts

All read `film.json` (in `13-final/launch/festivals/`); paths in it are relative to it. Standard library except the
two image scripts (run with `uv run`, which reads their inline dependencies) and the PDF tools (qpdf, Chromium).

| Script | Does |
|---|---|
| `scripts/build_packages.py film.json` | one SUBMIT.md per festival, in order; the cards for the release page (`publish_generated`) |
| `scripts/build_upload_folder.py film.json --dest <folder>` | links every file the forms take into the upload folder (hard links, or `--link symlink`), one page per festival, then the submissions page |
| `scripts/build_submissions_page.py film.json --out index.html` | the price-first page alone |
| `scripts/check_entry.py film.json [--festival id]` | requirements, submission records, data lint |
| `scripts/check_links.py film.json` | link lifetimes against each festival's need |
| `scripts/audit_skips.py film.json [--md SKIP-AUDIT.md]` | skips and the ones due for a re-check |
| `scripts/make_images.py images.json --out <folder>` | stills, dpi sets, frames, posters |
| `scripts/make_thumbnails.py thumbnails.json --out <folder>` | festival thumbnails from real frames |
| `scripts/make_dialogue_list.py <captions> --out list.pdf [--translation es.srt]` | dialogue list PDF |
| `scripts/check_subs_translation.py en.srt es.srt` | a translation against its original |
| `scripts/fill_pdf_form.py spec.json --out filled.pdf` | a PDF entry form's film fields |

`scripts/festlib.py` is the shared reader (the film, its data files, paperwork sections, tokens, links).
`references/data.md` describes every field of the data files.

## 14. Order of work for a new film

1. `film.json` from `templates/film.json`: the file table from the final folder, stages, links, AI profile.
2. `PAPERWORK.md` and `answers.json`; the filmmaker approves the bio, the rights statement and the `call` answers.
3. The sweep into `festivals.json` (sections 2 to 6), fees into `fees.json`; mills dropped, skips recorded.
4. Stills, posters, thumbnails, dialogue list and translations the calls ask for (section 11).
5. `submit.json` from each form, then `build_upload_folder.py` (packages first with `build_packages.py`).
6. The checks of section 12; the screenshots; a short report: what can be entered today, what waits, total fees.
7. The filmmaker enters, one festival at a time; each confirmation is recorded and the page rebuilt.
8. Skips re-audited monthly; links re-checked before each deadline and before a bucket's lifecycle date.
