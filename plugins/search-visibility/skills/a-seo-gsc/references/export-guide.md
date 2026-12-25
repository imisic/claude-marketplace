# Getting the data

Google moves labels now and then. Match on meaning.

## API setup, once per Google account

The scripts need Python 3 and `openssl` on macOS, Linux or WSL. On plain Windows use WSL or export by hand. The same steps with pictures and reasons: [full walkthrough](https://ivanmisic.net/blog/ai-tools/search-console-api-page-query-pairs).

1. `console.cloud.google.com`: pick or create a project.
2. APIs & Services → Library → **Google Search Console API** → Enable.
3. APIs & Services → Credentials → Create credentials → **Service account**. It needs no project roles.
4. Open it → **Keys** → Add key → Create new key → **JSON**. Save it outside any repository, mode 600, for example `~/.config/gsc/key.json`. Then enter that path in the plugin's **Search Console key file** setting with `/plugin configure`, and start the skill again.
5. For each property: Search Console → Settings → Users and permissions → Add user → the service account's `...iam.gserviceaccount.com` address → **Restricted**.
6. Check it: `python3 "${CLAUDE_PLUGIN_ROOT}/skills/a-seo-gsc/scripts/fetch_gsc.py" --key "<key path>" --property <property> --days 7 --no-compare`.

One key works for several properties, as long as its address is added to each one. The fetcher reads only the path passed with `--key` and never looks for credentials in the environment or in default folders. Write the property exactly as Search Console does, including `sc-domain:`.

Two errors that read like something else:

- **403 "has not been used in project" or "is disabled":** step 2 is missing, not a permission. Enable it and wait a minute.
- **403 about permission or the property:** step 5 is missing, or the property is spelled differently.

## By hand

1. **Performance → Search results.** Set the date to the last 3 months, open **Compare** and choose the previous period, switch on all four metrics, then Export → CSV. The tables stop at about 1,000 rows. Two separate exports work too when each sits in a folder named `current` and `previous`.
2. **Indexing → Pages → Export.** Counts and reasons.
3. **Indexing → Pages → click the biggest reason → Export.** Up to 1,000 example URLs. Repeat for other large reasons. This one has no API.
4. **Performance → Search generative AI → Export,** if the API isn't set up.

Worth a look when relevant: **Manual actions** and **Security** (one entry there explains everything), **Links**, **Sitemaps**, **Core Web Vitals**. Bing Webmaster Tools exports have a similar shape and the parser reads them.
