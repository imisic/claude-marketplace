# AI crawlers and settings

Vendor pages read on 2026-11-08 and 2026-12-25. They change often, so read them again before quoting.

## Three kinds

- **Search bots** fill the index that answers cite from. Block one and the site drops out of that assistant.
- **User fetchers** open a page because someone asked. Most say they may ignore robots.txt.
- **Training bots and tokens** decide whether content trains models. Blocking them doesn't remove a site from answers.

| Name | Owner | Kind | Worth knowing |
|-|-|-|-|
| `OAI-SearchBot` | OpenAI | Search | Blocked: not in ChatGPT's answers, may still be a plain link. Changes take about 24 hours |
| `ChatGPT-User` | OpenAI | User | robots.txt may not apply |
| `GPTBot` | OpenAI | Training | |
| `OAI-AdsBot` | OpenAI | Ads check | Leave open if the client advertises in ChatGPT |
| `Claude-SearchBot` | Anthropic | Search | |
| `Claude-User` | Anthropic | User | Anthropic says it follows robots.txt |
| `ClaudeBot` | Anthropic | Training | Follows `Crawl-delay` |
| `Claude-Agent` | Anthropic | Agent | Hosted browser. Addresses at claude.com/.well-known/sail. robots.txt behaviour isn't stated |
| `Googlebot` | Google | Search | Also feeds AI Overviews and AI Mode |
| `Google-Extended` | Google | Token | Training, and use in the Gemini app and Vertex. No effect on Search or AI Overviews |
| `Google-Agent` | Google | Agent | Generally ignores robots.txt |
| `PerplexityBot` | Perplexity | Search | Not used for training |
| `Perplexity-User` | Perplexity | User | Generally ignores robots.txt |
| `Bingbot` | Microsoft | Search | Bing, Copilot, and partly ChatGPT search |
| `Applebot` | Apple | Search | Runs JavaScript. Without its own group it follows Googlebot's |
| `Applebot-Extended` | Apple | Token | Training only |
| `Meta-WebIndexer` | Meta | Search | Meta AI answers |
| `meta-externalagent` | Meta | Training | |
| `Meta-ExternalFetcher` | Meta | User | May ignore robots.txt |
| `FacebookExternalHit` | Meta | Link preview | Blocking breaks previews of shared links |
| `Amzn-SearchBot` | Amazon | Search | Not for training. Unnamed, it follows the rules for other search bots |
| `Amazonbot` | Amazon | Mixed | May train models |
| `Amzn-User` | Amazon | User | May not follow every rule |
| `MistralAI-Index`, `-User`, `-Training` | Mistral | One each | |
| `DuckAssistBot` | DuckDuckGo | User | Not for training. Changes take 72 hours |
| `CCBot` | Common Crawl | Training | Its archive is used by many model makers |
| `Bytespider` | ByteDance | Training | Reported to ignore robots.txt |
| `cohere-ai` | Cohere | Old | No longer on Cohere's page |

Sources: developers.openai.com/api/docs/bots, support.claude.com 8896518 and 18234133, developers.google.com/crawling/docs, docs.perplexity.ai/guides/bots, support.apple.com/119829, developers.facebook.com/docs/sharing/webmasters/web-crawlers, developer.amazon.com/docs/amazonbot, docs.mistral.ai/robots.

## robots.txt

**A bot with its own group ignores the `*` group completely.** `GPTBot` with `Allow: /` may read `/admin/`, even when `*` forbids it. So name a bot only to treat it differently, and then repeat every shared line. The probe reports this as `robots-named-group-skips-wildcard`.

Everything open: only the `*` group.

```
User-agent: *
Disallow: /admin/
Disallow: /cart/

Sitemap: https://example.com/sitemap.xml
```

Answers yes, training no: put this above it.

```
User-agent: GPTBot
User-agent: ClaudeBot
User-agent: CCBot
User-agent: Google-Extended
User-agent: Applebot-Extended
User-agent: meta-externalagent
User-agent: MistralAI-Training
User-agent: Amazonbot
User-agent: Bytespider
Disallow: /
```

Tell the owner that `Google-Extended` in that list also takes the site out of the Gemini app's sources.

## Cloudflare

Check the live robots.txt and Security → Settings. Read on 2026-12-25:

- New domains allow Search, Agents and Training by default. Older articles say otherwise, because Cloudflare announced a stricter default in July 2026 and its documentation no longer has it. Look at the actual setting.
- **Training → Block**, or "Block on pages with ads", also stops bots that do both jobs, so Googlebot, Bingbot and Applebot. **Training → Disallow** writes robots.txt rules and leaves them alone. The old "Block AI bots" switch counts as Block.
- With Bot Preference Sync on and something blocked, Cloudflare puts its own lines above the site's file: `Content-signal: search=yes, ai-train=no, use=reference`, and `Disallow: /` for Amazonbot, Applebot-Extended, Bytespider, CCBot, ClaudeBot, Google-Extended, GPTBot and meta-externalagent.
- `ai-input=no` in a Content-Signal line works against being cited. `ai-train=no` doesn't. Search Console may call the line "Syntax not understood", which is harmless.

Let verified bots through by Cloudflare's own verification or Web Bot Auth (signed requests), never by name. Anyone can send a name.

## Google

- **Search Console → Settings → Search generative AI:** Include, Exclude or Inherit. Exclude takes the site out of AI Overviews, AI Mode and Discover's AI features and leaves normal results alone. Takes 1 to 2 days.
- Page by page: `nosnippet`, `max-snippet`, `data-nosnippet`.
- **A shared "no training" signal** (`User-agent: __usage_ai-training`) is followed by Anthropic since 2026-10-30, and Google plans it for early 2027. It is one author's proposal, not a standard. Google will treat it like blocking `Google-Extended` unless that is named, so a site that wants to stay in Gemini needs its own `Google-Extended` group. Don't use it for a client who wants to be seen everywhere.

## Bing Webmaster Tools, AI Performance

Which pages are cited in Copilot and Bing's AI answers, for which searches, and the site's share of all citations for a search. It doesn't name competitors. How much ChatGPT uses Bing is unclear: one small study (Seer, 2025) found 87% of citations in Bing's top 20, a larger one (Ahrefs) found far less. Get indexed there because it costs nothing, not as "the way into ChatGPT".

## Seeing the visits

GA4 has had an **AI Assistant** channel since 2026-05-13 for ChatGPT, Gemini, Claude and others. Clicks from AI Overviews and AI Mode count as Organic Search. For older data filter the session source by:

```
chatgpt\.com|chat\.openai\.com|perplexity\.ai|claude\.ai|gemini\.google\.com|copilot\.microsoft\.com|grok\.com|chat\.deepseek\.com|chat\.mistral\.ai|meta\.ai|poe\.com|duck\.ai|notebooklm\.google\.com|you\.com|phind\.com
```

Agent browsers (Comet, Gemini in Chrome, Claude in Chrome) and copied links show up as direct visits, so ask "How did you find us?" in the contact form. These browsers use the page like a person with a screen reader: unnamed buttons, broken forms and jumping layouts stop them. OpenAI's Atlas was shut down in August 2026.
