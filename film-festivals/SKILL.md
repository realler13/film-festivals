---
name: film-festivals
description: "Prepare a film for festival entry. Research official calls, check eligibility, deadlines, fees and screener links, build form answers and upload folders, and audit skips and confirmations. The filmmaker submits."
---

# Prepare festival entries

## 1. Start with the master

Read the final lock and production record (`film-finish` §§1 and 5-7). Check the proposed release
with `film-launch` §8 before it closes a call. Use `13-final/launch/festivals/` for the data,
blank forms in `media/` and generated instructions in `packages/`. Put picture and document
exports in `13-final/launch/out/festival/`. Map other layouts in `film.json`.

Start with `templates/film.json` and adapt the examples in `templates/`. Follow
`references/data.md` for each field and path base. Keep one film record. Changing a deadline
in several forms makes it easy to miss one.

## 2. Find and verify calls

**Search fresh, every time, for this film and this request** (director, 13 Dec 2026: "it needs to search for festivals
based on the user's request, not at any case give any of the ones we found"). The skill carries no festival list,
calendar or fee table, and its examples are fictional. Start from the film (genre and category, length, language,
AI use, release date) and the request (region, budget, dates, kinds of festival), and read every call on its
official pages today. Never offer a festival from memory, from another film's data or from an earlier run without
reading it again.

Search matching categories, festival sites, filmmaker recommendations and platforms such as
FilmFreeway, Festhome, Movibeta, Filmfestplatform and Shortfilmdepot. Log queries and dates.

- Read the current edition's rules, call, FAQ and entry form. Record URL and date per fact.
  Mark listing-only claims. Aggregators point to leads. Never fill a gap (fee, deadline, eligibility, premiere or AI rule) from memory or another year's
  edition; write "not recorded" or "not confirmed" and show it as a risk.
- Give exclusion risks a second independent reading. For agent teams follow `film-workflows` §1.
  Compare premiere, online release, runtime, AI, subtitles, fees and rights. Keep both readings
  and apply the stricter one until written clarification arrives.
- Use `templates/festival.json` for one record inside the catalog. Include the deadline's zone
  or “zone unknown”, venue, organiser, category, fee steps, prize, materials, residence rules,
  confidence, risks and recommendation. Keep unresolved facts explicit.

## 3. Screen for award sales

A fee can buy a trophy without reaching an audience. Record signals under `risk.mill_signals`.
Recommend skipping at two signals unless the filmmaker decides otherwise.

- Frequent editions, hundreds of winners or many near-identical award categories.
- No verified venue, screening dates, programme, programmers or jury.
- Awards sold after selection or a further charge to collect one.
- Many identical sites under one organiser.
- A fee out of proportion to the audience and prize, or judging before entries close.

Record a separate reason when a real festival has poor category fit or value.

## 4. Keep skipped entries

Keep records and reasons in the plan's skip lists or `skips.json`. Skip on the page is local.
Record the copied instruction and rebuild. A published rule or a reply can overturn a skip.
Recheck monthly against §2 and set `reason_holds` to `yes`, `partly` with the surviving reason,
`no` or `unverifiable`. Reconsider a failed reason with the filmmaker. The audit flags missing
reviews, `no`, unreadable evidence, reviews older than 30 days and due `re_audit_on` dates.
The recheck is read work from official sources: nothing is sent to a festival to check a skip.

## 5. Compare dates

Check each definition of world, territorial or regional premiere against screenings and online
availability. Check whether that call accepts unlisted or password links; a private screener link is not a release. Report calls at risk
before public release. Stage public-link requirements as `after_release`. Compare completion
rules with `FINAL.md`. Apply a deadline hold via `hold_from` only on the filmmaker's instruction.

## 6. Check AI eligibility

Build `ai_profile` and the paperwork's tools list from the recipe and journal. Keep versions as
recorded or unknown. Compare banned tools, required tools, minimum counts, fully generated
picture rules and disclosure forms. A missing version or a human edit cannot establish eligibility.
Never write a disclosure fresh per form, round a tool away or credit a person with what a model did.

## 7. Prepare form answers

Use `templates/PAPERWORK.md` for reusable copy and `templates/answers.json` for the answer bank.
Recount words after edits. Match credits to the crawl. Get approval for the bio, rights language
and `call` answers such as category, genre and production country. Keep personal fields `own`.
Never store contact details, membership numbers, signatures, private access codes or signed forms
in the pack. Name filters miss files with innocent names. Review every upload mapping.

## 8. Plan and package

Follow each form in order in `submit.json`. The builder orders by stage then deadline.
Submitted records come first in the template. Closed calls get cards and skips keep a summary.
Each `packages/NN-id/SUBMIT.md` holds steps, file references, fields, sources and uncertainties.
Keep one shared upload folder. Duplicating media per festival made corrections hard to track.
Builders remove obsolete generated instructions, so keep handwritten notes elsewhere.

## 9. Confirm status and fees independently

An intended entry once appeared under Submitted. Keep “entering”, a cart or a started form in
`progress`. Move to `submitted` only on explicit confirmation of completion from the filmmaker
or evidence such as a platform confirmation, tracking reference or receipt. Record the date,
route, category, source and confirmation, then rebuild. A missing receipt leaves the fee unchecked.

Two entries marked free later proved paid. Compare the category and final checkout with the
dated steps in `fees.json`. Keep any difference visible until resolved. Record the amount and
currency actually paid separately. Never backfill a missing payment from today's quote.

## 10. Leave submission to the filmmaker

Respect any spending hold the studio has set (`paid_hold_until` in `film.json`). Name each proposed payment, upload, link change,
share, message, submission or post with its destination and amount. Wait for explicit permission
for that action. The filmmaker logs in, supplies personal information, confirms rights, signs,
pays and submits. Use offline checks unless the filmmaker agrees to `check_links.py --online`
which sends a HEAD request per link. A working link can still expire during judging.

## 11. Prepare only requested materials

Run the scripts with `python3`. See their `--help` for options.

- `scripts/make_images.py images.json --out DIR` uses exact zero-based master frames or supplied
  photos. Follow `templates/images.json` for dimensions, print dpi, JPEG caps and 2:3 poster
  crops. Inspect the recorded quality and enlargement. Verify with `--check DIR`.
- `scripts/make_thumbnails.py thumbnails.json --out DIR` uses `templates/thumbnails.json`.
  Start with clean frames. Check full-size faces for blinks, blur and speech. Add approved words
  with `--variants KEY`. Reserve `--youtube` for branded exports. Its 2 MB target is local.
  Both image tools need NumPy, OpenCV and Pillow as listed in their headers, plus ffmpeg and
  ffprobe. SVGs need rsvg-convert. For new generated art follow `film-director` §4.
- `scripts/check_subs_translation.py ORIGINAL TRANSLATION` checks cue counts and timings,
  two lines and 42 characters per line, and warns on fast or unchanged cues. Get a native
  reader or filmmaker to approve the words. `scripts/make_dialogue_list.py CAPTIONS --title TITLE
  --out FILE.pdf` accepts SRT or WebVTT and optional `--translation FILE`. Use `--html-only`
  to avoid launching Chromium. Leave PDF rendering to the lead. pdfinfo checks page count.
- `scripts/fill_pdf_form.py --list BLANK.pdf` lists fields. With qpdf, pass a spec based on
  `templates/pdf-form.json` and `--out FILE.pdf`. Fill film facts only and verify blank personal
  fields on the result. A label like “Director phone” is still personal.

## 12. Check and build

From the film root set `SKILLS` to the skills directory and `UPLOAD` to the parent of
`upload.dir`: the film's shared social folder when there is one, else `13-final/launch/out/festival/`
(inside the layout, so `check_layout.py` stays clean). For a standalone installation put the `film-books` scripts directory or its
installed pagekit folder on `PYTHONPATH`. The default upload subfolder is `festivals`.

```bash
F="$SKILLS/film-festivals/scripts"
data=13-final/launch/festivals/film.json
python3 "$F/check_entry.py" "$data"
python3 "$F/check_links.py" "$data"
python3 "$F/audit_skips.py" "$data"
python3 "$F/build_packages.py" "$data" --check
python3 "$F/build_packages.py" "$data"
python3 "$F/build_upload_folder.py" "$data" --dest "$UPLOAD"
```

Read gaps, risks and unchecked requirements even on exit 0. Use `--festival ID` on the entry
check and `--md FILE` for the skip audit. Package `--check` validates inputs only. Rebuild after
changes. Uploads use hard links by default. Use `--link symlink --paths-as DIR` for a scratch
build, `--no-page` for files only, or `scripts/build_submissions_page.py film.json --dest DIR [--check]`
for the page alone. Record delivered links and check lifetimes before deadlines and expiry.

## 13. Review and report

Check every poster and PDF. For `index.html` follow `film-books` §§6, 8-9. Have the lead inspect
1440 and 390 px in both themes, every tab, held and waiting entries, free filter, search and
empty results, open form, Kit, skip and undo, copy, checklist and any thumbnail pick.
Run `film-project/scripts/check_layout.py` on the film. Lead with what can enter now, what
waits, fees by currency, unresolved items and the recommended next decision.
