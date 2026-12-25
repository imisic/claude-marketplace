---
name: a-seo-gsc
description: Turn Search Console data, fetched over the API or exported by hand, into a ranked, evidence-backed action plan.
disable-model-invocation: true
---

# a-seo-gsc

The result is a dated plan in `docs/seo/YYYY-MM-DD-action-plan.md`, or wherever the project keeps its analyses, and a short summary: what matters most, and what to do first. If the project has a `docs/seo/README.md`, read it before anything else. It says what earlier runs settled and what still has to be checked.

## 1. Get the data

Ask which route they want. Both work.

**API.** The key file is the plugin's **Search Console key file** setting: `${user_config.gsc_key_file}`. If that is empty or still shows the `user_config` placeholder, or they have no key yet, walk them through the setup in [references/export-guide.md](references/export-guide.md), one step at a time, waiting after each. Before they create a key, check for Python 3 and `openssl`. The fetcher needs macOS, Linux or WSL, so on plain Windows offer WSL or the hand export.

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/skills/a-seo-gsc/scripts/fetch_gsc.py" --key "${user_config.gsc_key_file}" --property sc-domain:example.com --days 90
```

It writes `current/` and `previous/`, the page and search pairs, and Google's AI answers (AI Overviews and AI Mode) as `ai_*.csv`, available from 2026-05-18.

**By hand.** The steps are in the same guide. Give them in the chat rather than pointing to the file. Say once what it costs: no page and search pairs, and tables that stop at about 1,000 rows.

The page indexing report has no API, so on both routes ask for two exports: **Indexing → Pages → Export**, and the same after clicking the biggest "not indexed" reason. The second lists the actual URLs and is the one people skip.

Also find out the brand terms and what the site is for. The answer decides which searches are worth winning.

## 2. Run the parser

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/skills/a-seo-gsc/scripts/parse_gsc.py" DIR --brand "name,other name"
```

It takes a fetched folder, zips or loose CSV files, in the main European export languages. It does the arithmetic, so don't redo it by hand. Read the coverage part and the notes first:

- **How much the search rows explain.** Google hides rare searches. On a small site the rows often cover under a third of the clicks. Then a finding about searches is a finding about that part, not about the site.
- **Google's own data errors.** Impressions, CTR and position were wrong from 2025-05-13 to 2026-04-27. Across that border compare clicks only.
- **Which file or period was used** when there were several.

## 3. Work out what it means

Go through [references/analysis-playbook.md](references/analysis-playbook.md) for whatever the data supports. Usually one or two things matter. Lead with those.

Keep three things apart: what the numbers show, what you think causes it, and what would prove it. "Impressions fell" is seen. "Google got an empty page" is a guess until someone checks. Before blaming a page, look at the live result page and at the dates of deploys and Google updates (status.search.google.com).

- Traffic from people the site isn't for is not a win.
- Good pages that Google leaves out are a different problem from too many weak pages that it keeps. In the first case more content makes it worse.
- The parser's labels (starved, competing, underperforming) are candidates to check, not results.

## 4. Write the plan

Use [references/action-plan.md](references/action-plan.md). Every action names the page, the number behind it, who does it, and how to see in 28 days whether it worked. Don't list an action whose effect you can't say.

## Next to other skills

This one says what is wrong from the data. Code changes go to the project's own SEO skill if it has one, and getting cited by AI assistants to `a-geo-optimizer`.
