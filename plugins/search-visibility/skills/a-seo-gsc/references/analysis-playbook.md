# Reading the numbers

Report only what the data supports and say what is missing. The parser has done the arithmetic.

## Totals

- Average position is weighted by impressions. New impressions on page 5 make it worse without anything getting worse, so look at clicks and at single pages.
- Search rows, page rows and date rows never add up to the same number. Google counts them differently. Date rows are the site total. Never subtract one table from another.
- Branded searches come mostly from people who already know the name. If the site isn't first for its own name, that is its own finding.
- One page with most of the impressions means one lucky page. Ask whether it is about what the site sells.

## Not indexed

First decide which problem it is.

- **Good pages left out:** check the canonical, what Google sees (URL Inspection) and server errors. If those are fine, the usual causes on a small site are few links from outside and weak links from inside. That is experience, not a statement by Google. More new pages make it worse.
- **Too many weak pages:** tags, filters, sort orders, parameters. Merge them, set a canonical, or use noindex.

| Reason in the report | What it needs |
|-|-|
| Crawled, currently not indexed | Google read it and passed. Better links, a better page, or leave it out on purpose |
| Discovered, currently not indexed | Not read yet. Check server response times, then internal links and the sitemap |
| Duplicate, Google chose another canonical | The signals disagree: links, sitemap, redirects, canonical |
| Soft 404 | A thin or empty page that answers 200 |
| Indexed, though blocked by robots.txt | Unblock it, or use noindex. Google has to be able to read the page to see noindex |
| Page indexed without content | Google couldn't read it. Look at the rendered page in URL Inspection |
| Redirect error, server error | A real failure, fix it |
| Page with redirect, alternate page with canonical, noindex, 401, 403, 404 | Fine when intended. Check once that it is |

Sort the left-out URLs into junk and real content before counting anything. Feeds, redirects and sort orders belong outside.

## Almost on page one (positions 11 to 20)

Often the cheapest gain. Check the live result page first, because an average of 12 can be 4 on phones and 30 on desktop. Then answer the exact question on the page, use the words people type in the title, and link to it from a strong page.

## On page one, but few clicks

The expected click rates in the parser are rough and older than AI Overviews. They find outliers and nothing more. Before rewriting a title:

- Look at the result page. An AI answer, ads or a video box may take the clicks. The parser's AI section shows whether the page is in Google's AI answers.
- Check that there are enough impressions, and split by device and country.
- Check that people want what the page offers. For the name of someone else's product, most want the official site.

## Own pages competing

A shared search is a candidate, not a fault. Two pages can answer different questions. Merge only when both answer the same question for the same reader, then redirect the weaker one. Look first where Google shows one page most but another ranks better.

Links to a section (`#part`) aren't duplicates. Different parameters may be different content, so open them before you set a canonical.

## Going down

- Compare with the same weeks last year before you call it a drop.
- Put the date next to deploys, address changes and Google updates.
- Page down but the site stable: someone passed it, or it is out of date. Look at who ranks now.
- Position the same but fewer clicks: the result page changed.
- Few clicks move a lot by chance. Under about 20 clicks, wait for more data.

## AI answers

Google's AI data has clicks, impressions and CTR per page, country, day and device. It has no searches and no position, and it is already part of the web totals. It covers AI Overviews and AI Mode together. "AI took these clicks" needs more than both moving at the same time. In GA4 the AI Assistant channel is ChatGPT, Gemini, Claude and others. Visits from Google's own AI answers count as Organic Search there.

## Content that is missing

One general page seen for many specific questions it doesn't answer is a sign of a missing page. Build it only if those people are who the site is for. Search Console can't show searches where the site never appears. For those, use a keyword tool if you have one, or search the web for who ranks for 5 to 15 target searches and what their pages answer that this site doesn't. Say that this is a look at one moment, and skip searches owned by sites far stronger than this one.

## Links

The links export is a sample. A page missing from it isn't proven to have no links. Check the site itself.

## Limits to state in the report

No search volume and no difficulty. No reason why visitors don't buy. No proof of cause. The API returns the top rows, at most about 50,000 a day per search type. FAQ results ended on 2026-05-07 and HowTo in 2023, so don't recommend either.
