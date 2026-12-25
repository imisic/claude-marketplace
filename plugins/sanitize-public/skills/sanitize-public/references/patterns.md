# What a scan can't see

The patterns themselves are in `scripts/leak_scan.py` (`RULES` and `RISKY_FILES`). This page is for the reader. Go through it with the content open.

## In the text

- **Plans.** A roadmap, a feature that isn't out, a decision with a date.
- **People and clients without a name.** "The biggest bakery chain in Iceland" is as good as the name. So is a job title with a project. No opinions about real people either.
- **The home network in words.** "The build box copies to the storage box every night" gives the same map as the hostnames.
- **Stories that explain why.** Changelogs, comments and "why this exists" paragraphs like to retell a private incident. Keep the lesson, drop the incident.
- **Examples.** Test data, sample output, benchmark sets and function names taken from real work. A name inside `renderFooPanel` counts.
- **Assumptions about your machine.** Paths, tools and folders a stranger doesn't have.
- **You.** How you personally write, and anything about your employer, role or availability.

## In the files

- **Agent files.** `.claude/settings.local.json` stores whole approved commands, passwords included. Also `.mcp.json` with keys in `env`, `headers` or `args`, `CLAUDE.local.md`, memory folders and conversation logs.
- **Pictures and video.** Open tabs, terminals, paths, calendars, notifications, a location inside a photo.
- **Documents.** Author, company and last editor in Office files and PDFs. Strip pictures with `exiftool -all=`. For a PDF that isn't enough, because the old data stays until `qpdf --linearize` rewrites it.
- **Packages.** Look at what is really packed: `npm pack` and unpack it. `.npmignore` replaces `.gitignore`, it doesn't add to it. Source maps can hold the original source.
- **Docker images.** Values in `ARG` and `ENV` stay in the layers, and so does a file deleted in a later one.

## Around the repository

A private repo that turns public also shows its issues, pull requests, wiki, releases and Actions logs. Check them, or publish a fresh repo. On GitHub, keep push protection on. It is a backstop and knows nothing about names.
