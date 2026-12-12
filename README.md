# film-festivals

A Claude skill (Agent Skills, for Claude Code and claude.ai) that prepares a finished film's festival submissions
and **submits nothing**. The filmmaker presses every button: paying, uploading, sending and posting stay theirs.

What it does:

- sweeps festival calls read on the festivals' official pages, with a second reader and the stricter reading kept;
- flags laurel mills, and reads each festival's premiere, online-release and AI-tool rules;
- records fees as dated price steps, and keeps a reason for every festival it skips, audited again later;
- builds one package per festival, in order of deadline and price, plus an upload folder and a price-first page;
- makes stills, thumbnails, filled PDF entry forms and dialogue lists at each festival's spec;
- checks links and recorded entries before it reports anything done; status comes only from a confirmation.

## Install

Claude Code: copy `film-festivals/` into `~/.claude/skills/` (or a project's `.claude/skills/`).
claude.ai: upload `dist/film-festivals.zip` as a skill.

Then ask things like *"prepare the festival submissions for this film"* or *"which festivals can still take it,
cheapest first?"*

## How it fits

It works inside the numbered film folder of the film-skills method (`13-final/launch/festivals/`) and reads what
the finishing and launch steps of that method leave behind. Those skills live in their own repository,
`film-skills`; this one runs on its own as long as the film's data files follow `film-festivals/references/data.md`.

Scripts use Python 3's standard library; the two image scripts run with `uv run` (it reads their inline
dependencies), and the PDF tools use qpdf and Chromium.

## Credits and licence

Made by Denis Petrochenkov (realler13) with Claude, working in Claude Code. MIT licence: see `LICENSE`.
Festival names and rules change; the skill says when each fact was read and from where.
