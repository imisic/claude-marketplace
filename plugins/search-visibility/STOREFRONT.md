---
name: search-visibility
tagline: Two Claude Code skills to analyze Search Console data and audit pages for AI search visibility.
kind: plugins
repo_url: https://github.com/imisic/claude-marketplace
install_cmd: /plugin install search-visibility@imisic
tags: digital-strategy, claude-code, content-creators, marketers
---

Search Console gives you thousands of rows and no priority. You can see that clicks are down, that some pages are not indexed, that a query sits at position 11, and still have no idea which of those is worth a Tuesday afternoon.

This bundle is two skills for the two ways people find things now: a search engine, and an AI assistant answering on their behalf.

**What you get**

- `/search-visibility:a-seo-gsc`: give it your property name (the website as registered in Search Console) and get a prioritized action plan. It pulls your Search Console data over the API, then finds the pages earning impressions but no clicks, the queries sitting just off page one where a title rewrite is worth more than a new post, the places your own pages compete with each other, and the indexing failures that quietly keep content out of results. The plan lists changes ranked by expected effect against effort, rather than by the most alarming number.
- `/search-visibility:a-geo-optimizer`: the AI-search half. It checks whether assistants such as ChatGPT, Claude, Perplexity, or Gemini can fetch a page, understand it, and find a usable answer. It then recommends the crawler, structured-data, and content changes worth making. It improves eligibility for citation, but no tool can promise a citation. Use it when auditing a live site and when writing a page, as the second is much cheaper than the first.

**The numbers in your plan are computed by a script, not read off a spreadsheet by a model.** A bundled parser pre-processes everything before anything reasons about it. It also says how much of your traffic the search rows explain, which on a small site is often under a third, so you know how far a finding about searches reaches.

Fetching over the API buys more than saved clicks. Search Console's own export caps its query and page tables near a thousand rows; the API returns up to 25,000 top rows per request, fetches a matching earlier window so trend analysis always runs, and returns page and query together. That last one answers, across the whole site at once, a question the standard export can only answer one filtered page at a time: which of your own pages compete for the same term, and whether the one Google shows most often is the one that actually ranks best. The page indexing report still needs downloading by hand, because Google publishes no API for it, and the guide says so plainly instead of letting you discover it.

Need the one-time setup? [The full Search Console API walkthrough](/blog/ai-tools/search-console-api-page-query-pairs) explains the Cloud project, service account, key placement, and page-and-query request. The installed skill still guides the setup one step at a time.

The bundled API fetcher needs Python 3 and `openssl` on macOS, Linux, or WSL. On native Windows, the skill offers WSL or the manual-export route before asking you to create a key. The plugin asks for the key file's path once, as a setting, and the fetcher reads only that file.

Version 1.6.0 rewrites both skills at about a third of the length, fixes wrong numbers in the parser (merged periods, thousands separators, page-section links counted as duplicates), adds Google's AI answer data, and checks every page you give the probe, not only the home page.

If you would rather keep downloading CSVs, nothing changes. The fetcher writes Google's own export shapes, so the parser cannot tell the two apart.

The fetcher saves the raw exports locally and sends requests only to Google's OAuth and Search Console endpoints. The bundled parser computes the findings on your machine, then Claude reads those findings in the session under your Claude Code plan's data controls. The plugin adds no telemetry, and the service-account key never leaves your machine.
