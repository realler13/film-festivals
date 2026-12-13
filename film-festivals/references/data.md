# film-festivals: the data files, field by field

Every file is JSON or Markdown in `13-final/launch/festivals/`, read by the scripts.
The templates in `templates/` are filled examples. Paths are relative (to `film.json`'s folder for `root` and the
data map, to the project root for file paths, to the upload folder for `upload_as`). No absolute paths, no personal
details.

## film.json

| Key | Meaning |
|---|---|
| `root` | the project root, relative to this file (`"../../.."` in the numbered layout) |
| `paid_hold_until` | optional date (YYYY-MM-DD): the page marks paid entries as on hold until then |
| `person` | how the page names the filmmaker ("the filmmaker" by default); `{person}` and `{Person}` in any text |
| `film` | `title`, `slug`, `runtime`, `seconds`, `frames`, `fps`, `form`, `subtitle_langs`, `release` {`public_date`, `short`, `where`, `url`} |
| `data` | role to file name: `festivals`, `plan`, `fees`, `answers`, `form_answers`, `form_fields`, `paperwork`, `skips`, `skip_audit`, `requirements`, `links_given`, `profiles` {key: file}; null or absent when a film has none |
| `skip_lists` | names of the plan's skipped lists per kind: `{"filmmaker": [...], "audit": [...], "plan": [...]}` |
| `paperwork` | how PAPERWORK.md is read: `skip_prefixes` (lines kept out of forms, default `Source:`, `Basis:`), `skip_regex`, `table_formats` [{`heading_starts`, `format` with {0}, {1}...}] |
| `stages` | [{`key`, `order`, `label`, `tag`, `status`}]: the plan's `when` values; status is one of submitted, todo, wait, later, blocked, held |
| `files` | key to {`path` (from the root, or null when not made yet), `label`, `video`, `upload_as`, `upload_prose`, `upload_outside`} |
| `captions` | [{`path`, `lang`, `label`, `upload_as`}]: caption files every package lists |
| `token_aliases` | {token: [file keys]}: one `{token}` in a step expanding to several files |
| `packages` | `dir`, `title`, `header`, `files_heading`, `token_paths`, `confidence_line`, `allow_missing_files` |
| `publish_generated` | `path` of the cards file film-publish reads, and `x_thread` (optional) |
| `upload` | `dir` (the folder inside the upload root), `header`, `token_prose`, `links` [{`from`, `to`}], `trees` [{`from`, `glob`, `to`}], `remove_old` |
| `deliverables` | what exists beyond the screener: `dialogue_list`, `poster`, `trailer`, `press_kit`, `dcp`, `signed_form` (a path or null) |
| `images` | [{`name`, `count`, `wh`, `dpi`, `max_mb`}]: the sets that exist, for check_entry's `images` rule |
| `links` | [{`key`, `answer` or `url`, `visibility` (public, unlisted, password, private), `from`, `live_until` (null: until deleted), `note`}] |
| `ai_profile` | {`fully_ai`, `tools` [{`name`, `version`, `stage`}], `source`} |
| `page` | the submissions page's words and its Kit (below) |

### page

Optional `thumbnail_pick` takes `files` (distinct image paths under the festival upload folder),
`default` (one of them) and `why`. Use it only when asking for a choice. The page embeds the
pictures alongside their controls by reference.


`title`, `generator`, `back_html`, `store` (the browser storage key), `relay`, `person_s`, `wait_label`,
`wait_note`, `hide_wait_label`, `later_note`, `held_label`, `held_note`, `watch_note`, `rates_note`, `skips_file`,
`never_list` (case-insensitive filename fragments to exclude), `caption_material` {`label`, `path`}, `answer_overrides` {key: {`by_form`,
`festival_field`, `template`}}, `shared` [{`key`, `t`, `from` (profile or form), `url`, `form`}], `nav_short`
[[regex, short name]], `kit` [{`t`, `items`}]. Kit items, one of:

| Item | Shows |
|---|---|
| `{"l", "answer_first_word": key}` | the first word of an answer (a link) |
| `{"l", "text"}` | a literal text |
| `{"file", "l"}` | one file of the upload folder |
| `{"dir", "glob"}` | every file in a folder of the upload folder |
| `{"folder", "l"}` | a folder path to copy |
| `{"upload_root_file", "l"}` | a file at the upload root (outside the festival folder) |
| `{"answers": [[key, label], ...]}` | answers with copy buttons |

## festivals.json

`{"checked": date, "festivals": [record]}`; a record is `templates/festival.json`. The builders read `id`, `name`,
`category`, `deadline` (YYYY-MM-DD, or text when only a month is known), `deadline_note`, `fee_applies`, `link`,
`platform`, `recommendation` (first word: enter, wait, submitted, skip, not eligible, closed, watch), `watch`,
`red_flag_level`, `red_flag_reason`, `nationality_note`, `premiere_or_release`, `materials`, `rights_and_ai`,
`confidence`, `sources`, `checked_on`, `needs_link_until`, `requirements`, `risk`, `audit`.

### requirements

`{"kind", "rule", "text" (the words as read), "source", "read_on", "second_reader", "stricter_reading_kept"}`.
check_entry.py compares each kind with the film:

| kind | rule | compared with |
|---|---|---|
| `subtitles` | `required_langs`, `exempt_music_video` | `film.subtitle_langs`, `captions[].lang`, `film.form` |
| `images` | `stills_n`, `min_wh`, `dpi`, `max_mb` | `images` |
| `premiere` | `online_ok`, `premiere` (world, international, national) | `film.release.public_date`, the deadline |
| `link` | `visibility`, `live_until` | `links` (check_links.py also reads `live_until`) |
| `ai` | `banned`, `required_tools`, `min_tools`, `fully_ai_banned` | `ai_profile` |
| `runtime` | `max_s`, `min_s` (also `max_seconds`, `min_seconds`) | `film.seconds` |
| `deliverable` | `needs` list or a single `name` (dialogue_list, poster, trailer, press_kit, dcp, signed_form) | `deliverables` |

A requirements overlay (`data.requirements`) is `{festival id: [requirement]}`, added to the record's own.

### audit (skips)

Use `audit` on a record or `data.skip_audit` with a `rechecked` list. Each entry has `id`,
`name`, `recorded_reason`, `reason_holds`, `why`, `sources`, `recommendation`, `date` and optional
`re_audit_on`. Undated overlay entries use `skip_audit_date` or the date in the file name.
An entry outside the catalog still counts as a sweep skip.

## submit.json

`{"hold_from": {date, label, words, source}, "festivals": [entry], "skipped_by_filmmaker": [...], "skipped_by_audit": [...]}`.
An entry: `id`, `when` (a stage key), `platform`, `link_kind`, `files` (file keys), `steps` (with `{key}` tokens),
`fields` [[field, value]], `after`, `unconfirmed`, `note`, `progress`, `submission`.

For `submission` give `date`, `via` (legacy `platform`), `category`, `confirmation`, `source` and `links_given`
(the links given with it; `check_links.py` reads them there or in `links-given.json`).
Use `fee` with numeric `amount` and three-letter `cur`, `paid` and `receipt_checked`. Omit an
unknown fee. Legacy `free` and a currency code followed by an amount are accepted.

## fees.json

`{"rates": {cur: USD per unit, "_note"}, "festivals": {id: fee}}`. A fee: `{"steps": [{"amount", "cur", "until",
"from"}], "free", "unknown", "approx", "note", "risk"}`. The step that applies on a day is the first whose `until`
is on or after it (or absent) and whose `from` (if any) has come. Order steps by date,
without overlap. Missing or expired steps mean unknown. Use an explicit `free: true` only
for confirmed free calls. Include a dated source for each conversion. Omit unknown rates.

## answers.json, form-answers.json, form-fields.json

`answers`: `{key: {"value", "call", "own", "download"}}`; a value is a literal, `paperwork:<heading start>` or
`path:<path in the upload folder>`. `form-answers.json` uses `{"forms": {"id": [{"label": "Synopsis",
"key": "synopsis_short", "required": "yes", "limit": "50 words", "note": ""}]}}`.
Use `literal` instead of `key` for a one-off answer. Use `key: "own"` for blank personal fields.
`form-fields.json` maps `per_festival` IDs to objects with `uses_platform_form` naming the shared form.

## skips.json, links-given.json

`skips.json`: `{"skips": {id: {"date", "by", "words", "note"}}}`. `links-given.json`: `{id: [{"link" (a key of
film.json links), "given_on", "source"}]}`. Keys starting with `_` are ignored.

## PAPERWORK.md

`## ` headings; a section is found by the start of its heading. Table rows become `Field: Value` lines (the header
and separator rows dropped; `table_formats` for other shapes); lines starting with a `skip_prefixes` word are dropped.
