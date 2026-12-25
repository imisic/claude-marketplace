# Technical details

For everything not here, normal SEO and accessibility rules apply.

## Structured data

Worth having for what a page is about: Organization, Person, Product, LocalBusiness, Article, Breadcrumb. It helps Google's rich results and says plainly who is who. Nobody has shown that it brings AI citations. JSON-LD in the server's HTML, matching what is visible. Microdata is fine too.

FAQ results ended on 2026-05-07 and HowTo in 2023. Leave existing markup, don't add it for Google. The often quoted "16% to 54% better with schema" is about company databases, not websites.

## Keeping text out of AI answers

`nosnippet`, `max-snippet` and `data-nosnippet` limit what Google shows and also what AI Overviews and AI Mode may use. `noindex` removes the page everywhere. Look for a forgotten one before anything else when a page never shows up.

## llms.txt

Optional. Google ignores it, no large assistant says it reads it on customer sites, and coding tools do read it for documentation. If a site has one, it should pass Lighthouse:

- not served as HTML, not empty, no error 429 or 5xx (404 is fine)
- a line `# Title`
- at least one link written as `[text](address)`, because bare addresses don't count
- at least 50 characters

`llms-full.txt` holds the full text of the main pages. Serve it with `X-Robots-Tag: noindex, follow`, keep paid content out, and say in it what was left out.

## Lighthouse "Agentic Browsing"

In Chrome 150 and later and on pagespeed.web.dev. Still marked as under development. It checks:

- `agent-accessibility-tree`: names and roles for everything clickable. The useful one, and it helps people too
- `cumulative-layout-shift`
- `llms-txt`
- `webmcp-registered-tools`, `webmcp-schema-validity`, `webmcp-form-coverage`: only for sites where visitors do something (search, cart, booking). WebMCP is a draft, runs as a Chrome trial, and its form version is in Chrome's documentation but contested in the draft. Check the state before building
- `ard-schema`: a file that lists what an agent can use on the site. New and rarely needed

Text that fades in can fail the contrast check although its final colour is fine. Look at the final colour before "fixing" it.

## Markdown for agents

For documentation and large content sites. Answer `Accept: text/markdown` with the same content as Markdown and send `Vary: Accept`. Claude Code and some other tools ask for it. Cloudflare can do it on paid plans, but then adds `Content-Signal: ai-train=yes` unless the site sends its own signal. The Markdown must say the same as the page.

## Being found

- Sitemap with true `lastmod` dates, sent to Google and Bing.
- IndexNow tells Bing about changes. Google doesn't use it.
- Speed: Google's guide value for the first byte is 0.8 seconds. No proof that faster gets cited more.
- Shops: a complete product feed in Merchant Center is worth more than any change on the page.
- Local business: the Google Business Profile, complete and current.
