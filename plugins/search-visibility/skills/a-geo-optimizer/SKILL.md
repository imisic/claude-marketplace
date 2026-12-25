---
name: a-geo-optimizer
description: "Makes a site readable for AI assistants and AI search and easier to cite: robots.txt rules for AI crawlers, pages that work without JavaScript, structured data, llms.txt, Cloudflare and Google AI settings, WebMCP and agent browsers. Use for “show up in ChatGPT / Claude / Perplexity / AI Overviews”, GEO, AEO, “AI-friendly”, “should I block GPTBot”, and when building a new site or page. For your own Search Console numbers use a-seo-gsc."
---

# a-geo-optimizer

Most of this is ordinary SEO. Google says its AI answers need nothing beyond a page that is indexed and may be shown as a snippet: no special markup, no llms.txt, no small chunks, no ideal length. So look for what blocks a site first, then whether the page answers the question, and only then at extras. Never promise more citations.

## 1. Run the probe

```bash
python3 "${CLAUDE_SKILL_DIR}/scripts/geo_probe.py" https://example.com [more page URLs] [--json]
```

Give it the home page and one page of each kind. It reads the live robots.txt for every page and crawler, the no-index and no-snippet settings, llms.txt, structured data, head tags, and how much text is there without JavaScript. It reports what it sees. Whether that is a problem depends on what the owner wants.

## 2. Check what it can't see

- **Firewall or CDN.** Bots are often blocked before robots.txt is read. `curl -A GPTBot URL` finds the crude cases, the server log is the proof. On Cloudflare look at Security → Settings: **Block** on Training also stops Googlebot, Bingbot and Applebot, because they do both jobs. **Disallow** doesn't. Details: [references/crawler-reference.md](references/crawler-reference.md).
- **Google's own switch.** Search Console → Settings → Search generative AI must not be on Exclude.
- **Bing.** The site should be indexed there. Copilot runs on it and ChatGPT search partly does.
- **Text that needs JavaScript.** The crawlers of OpenAI, Anthropic and Perplexity don't run it. Google and Apple do.

## 3. Ask the owner one thing

May AI companies train on this content? That is separate from being shown. Blocking `GPTBot`, `ClaudeBot` or `Applebot-Extended` doesn't take a site out of AI answers. Blocking `OAI-SearchBot`, `Claude-SearchBot`, `PerplexityBot`, `Bingbot` or `Googlebot` does. `Google-Extended` is both: training, and use in the Gemini app. Then take the matching template from the crawler reference.

## 4. Look at the pages

Read [references/content-strategy.md](references/content-strategy.md). In short: the page has to be the best match for a real question, say so in the title and the first paragraph, and hold something an assistant can't write itself. Being found and being known elsewhere matter far more than any formatting.

With access to Bing Webmaster Tools, compare the searches in its AI Performance report with the titles and first paragraphs of the pages it cites. That is the only first-party list of what assistants looked for.

## 5. Deliver

- Fixes in order: what blocks, what is wrong, what is missing, extras. Each with the evidence and whether Google or a vendor says it, a study found it, or it is a guess.
- The finished robots.txt, structured data or template code when asked for. Details: [references/technical-checklist.md](references/technical-checklist.md).
- How it will be measured: Search Console's AI report (clicks and impressions, see `a-seo-gsc`), Bing AI Performance, the AI Assistant channel in GA4.

llms.txt, Markdown versions and WebMCP are extras. Make them when they cost nothing or the site has documentation or a tool behind it.

The crawler list is in the script's table and in the crawler reference. Change both together. Vendor pages were last read on 2026-12-25; check again before quoting one to a client.
