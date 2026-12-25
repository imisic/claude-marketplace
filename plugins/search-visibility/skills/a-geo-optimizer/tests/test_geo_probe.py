"""Offline tests for geo_probe using in-memory HTTP responses."""
import importlib.util
import json
import urllib.error
import urllib.response
from email.message import Message
from io import BytesIO
from pathlib import Path

import pytest

SCRIPT = Path(__file__).parents[1] / "scripts" / "geo_probe.py"
SPEC = importlib.util.spec_from_file_location("geo_probe", SCRIPT)
PROBE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(PROBE)

GOOD_JSONLD = json.dumps({
    "@context": "https://schema.org", "@graph": [
        {"@type": "Organization", "name": "Acme", "url": "https://acme.test", "logo": "https://acme.test/l.png",
         "sameAs": ["https://linkedin.com/company/acme"], "address": {"@type": "PostalAddress", "addressLocality": "Zagreb"}},
        {"@type": "Article", "headline": "Hi", "author": {"@type": "Person", "name": "A"}, "datePublished": "2026-01-01",
         "dateModified": "2026-02-01", "publisher": {"@type": "Organization", "name": "Acme"}},
    ]})
BODY = "<p>" + ("Real server-rendered content that an AI crawler can read. " * 12) + "</p>"

FIXTURES = {
    "/robots.txt": (200, "text/plain",
                    "User-agent: GPTBot\nDisallow: /\n\nUser-agent: PerplexityBot\nAllow: /\n\n"
                    "User-agent: *\nDisallow: /admin/\n\nSitemap: https://x.test/sitemap.xml\n"),
    "/llms.txt": (200, "text/plain", "# Acme\n\n> Acme makes things.\n\n## Pages\n- [Home](https://acme.test/): start\n"),
    "/": (200, "text/html",
          f'<!doctype html><html lang="en"><head><title>Acme</title><meta name="description" content="Acme desc">'
          f'<link rel="canonical" href="https://acme.test/"><script type="application/ld+json">{GOOD_JSONLD}</script>'
          f"</head><body>{BODY}</body></html>"),
    "/broken": (200, "text/html",
                '<html><head><title>Broken</title><script type="application/ld+json">{"@type": "Organization", '
                f"</script></head><body>{BODY}</body></html>"),
    "/plain": (200, "text/html", f"<html><head><title>Plain</title></head><body>{BODY}</body></html>"),
    "/shell": (200, "text/html", '<html><head><title>App</title></head><body><div id="root"></div>'
                                 '<script>window.app = 1;</script></body></html>'),
}


@pytest.fixture(autouse=True)
def serve(monkeypatch):
    responses = {}

    def add(path, body, status=200, ctype="text/html", headers=(), final_url=None):
        url = path if "://" in path else "https://acme.test" + path
        message = Message()
        message["Content-Type"] = ctype
        for key, value in headers:
            message[key] = value
        responses[url] = (status, message, body.encode(), final_url or url)
        return url

    def open_url(request, timeout):
        url = request.full_url
        if url not in responses:
            raise urllib.error.HTTPError(url, 404, "Missing", Message(), BytesIO())
        status, headers, body, final_url = responses[url]
        if status >= 400:
            raise urllib.error.HTTPError(final_url, status, "Error", headers, BytesIO(body))
        return urllib.response.addinfourl(BytesIO(body), headers, final_url, status)

    monkeypatch.setattr(PROBE.urllib.request, "urlopen", open_url)
    return add


@pytest.fixture
def origin(serve):
    site = "http://acme.test"
    for path, (status, ctype, body) in FIXTURES.items():
        serve(site + path, body, status, ctype)
    return site


@pytest.fixture
def result(origin):
    return PROBE.probe(origin, [f"{origin}/broken", f"{origin}/plain", f"{origin}/shell"], timeout=5)


def checks(result, url_suffix=None):
    return sorted(f["check"] for f in result["findings"] if url_suffix is None or f["url"].endswith(url_suffix))


# ---- robots.txt

def test_robots_per_crawler_status(result):
    crawlers = result["robots"]["crawlers"]
    assert result["robots"]["status"] == "present"
    assert crawlers["GPTBot"] == {"status": "disallowed", "via": "GPTBot", "rule": "Disallow: /", "tier": "training"}
    assert crawlers["PerplexityBot"]["status"] == "allowed"
    # Not named, but a `*` group exists: inherits it, and /admin/ does not touch the root.
    assert crawlers["ClaudeBot"] == {"status": "allowed", "via": "*", "rule": None, "tier": "training"}
    assert set(crawlers) == set(PROBE.CRAWLERS)


def test_robots_sitemap_and_disallow_finding(origin):
    result = PROBE.probe(origin)
    assert result["robots"]["sitemaps"] == ["https://x.test/sitemap.xml"]
    hits = [f for f in result["findings"] if f["check"] == "robots-disallow"]
    assert len(hits) == 1 and hits[0]["severity"] == "medium" and "GPTBot" in hits[0]["evidence"]
    assert "robots-no-sitemap" not in checks(result)


def test_robots_named_group_skips_wildcard(result):
    hits = [f for f in result["findings"] if f["check"] == "robots-named-group-skips-wildcard"]
    # PerplexityBot's own group drops /admin/; GPTBot's `Disallow: /` already covers it.
    assert len(hits) == 1 and "perplexitybot" in hits[0]["evidence"] and "/admin/" in hits[0]["evidence"]


def test_robots_named_group_effective_access():
    def hits(text):
        return PROBE.named_group_gaps(PROBE.parse_robots(text)[0])
    star = "User-agent: *\nDisallow: /admin/\n\n"
    assert hits(star + "User-agent: A\nDisallow: /admin\n") == {}          # broader rule covers it
    assert hits(star + "User-agent: A\nAllow: /\n\nUser-agent: A\nDisallow: /admin/\n") == {}  # merged groups
    assert hits(star + "User-agent: A\nDisallow: /admin/\nAllow: /admin/\n") == {"a": ["/admin/"]}  # Allow wins tie
    assert hits(star + "User-agent: A\nCrawl-delay: 5\nUser-agent: B\nDisallow: /admin/\n") == {}  # one group


def test_robots_unmentioned_without_wildcard():
    groups, sitemaps, signals = PROBE.parse_robots("User-agent: Googlebot\nAllow: /\nContent-Signal: ai-input=no\n")
    assert PROBE.crawler_status(groups, "GPTBot") == {"status": "unmentioned", "via": None, "rule": None}
    assert PROBE.crawler_status(groups, "googlebot")["status"] == "allowed"
    assert sitemaps == [] and signals[0]["value"] == "ai-input=no"


def test_robots_longest_match_allow_wins():
    groups, _, _ = PROBE.parse_robots("User-agent: *\nDisallow: /\nAllow: /$\n")
    assert PROBE.crawler_status(groups, "GPTBot")["status"] == "allowed"


def test_final_page_rules_and_redirects(serve):
    serve("/robots.txt", "User-agent: *\nDisallow: /p\n", ctype="text/plain")
    serve("https://cdn.test/robots.txt", "User-agent: Googlebot\nDisallow: /new?draft=1$\n", ctype="text/plain")
    home = serve("/", FIXTURES["/"][2])
    private = serve("/p", BODY)
    final = "https://cdn.test/new?draft=1"
    moved = serve("/public", BODY, final_url=final)
    report = PROBE.probe(home, [private, moved])
    root, page, redirected = report["pages"]
    assert root["crawlers"]["Googlebot"]["status"] == "allowed"
    assert page["crawlers"]["Googlebot"]["status"] == "disallowed"
    assert redirected["crawlers"]["Googlebot"]["rule"] == "Disallow: /new?draft=1$"
    assert redirected["crawlers"]["Bingbot"]["status"] == "unmentioned"
    blocked = {f["url"] for f in report["findings"] if f["check"] == "robots-disallow"}
    assert blocked == {private, final}
    assert PROBE.probe(private)["robots"]["crawlers"]["Googlebot"]["status"] == "disallowed"
    assert PROBE.probe(moved)["robots"]["url"] == "https://cdn.test/robots.txt"


def test_applebot_prefers_own_group_then_googlebot_then_star():
    rules = "User-agent: *\nAllow: /\nUser-agent: Googlebot\nDisallow: /\n"
    groups = PROBE.parse_robots(rules)[0]
    assert PROBE.crawler_status(groups, "applebot")["via"] == "Googlebot"
    assert PROBE.crawler_status(groups, "Applebot") == {
        "status": "disallowed", "via": "Googlebot", "rule": "Disallow: /"}
    groups = PROBE.parse_robots(rules + "User-agent: Applebot\nAllow: /\n")[0]
    assert PROBE.crawler_status(groups, "Applebot")["status"] == "allowed"
    groups = PROBE.parse_robots("User-agent: *\nDisallow: /\n")[0]
    assert PROBE.crawler_status(groups, "Applebot")["via"] == "*"


def test_repeated_groups_wildcards_anchors_and_ties(serve):
    rules = ("User-agent: *\nDisallow: /\nUser-agent: GPTBot\nDisallow: /p*end$\n"
             "User-agent: gptbot\nAllow: /public*end$\nDisallow: /public*end$\n")
    serve("/robots.txt", rules, ctype="text/plain")
    urls = [serve(path, BODY) for path in ("/p/end", "/public/end", "/p/end/more", "/P/end")]
    pages = PROBE.probe(urls[0], urls[1:])["pages"]
    assert [page["crawlers"]["GPTBot"]["rule"] for page in pages] == [
        "Disallow: /p*end$", "Allow: /public*end$", None, None]


def test_crawler_metadata_and_coverage():
    expected = {"CCBot", "OAI-AdsBot", "Claude-Agent", "Meta-ExternalFetcher", "FacebookExternalHit",
                "Applebot", "Googlebot", "Amzn-SearchBot", "MistralAI-Index", "meta-externalagent"}
    assert expected <= PROBE.CRAWLERS.keys()
    for crawler in PROBE.CRAWLERS.values():
        assert crawler.owner and crawler.purpose in {"search", "user fetch", "training", "agent"}
        assert crawler.fallback is None or crawler.fallback in PROBE.CRAWLERS or crawler.fallback == "other search bots"
    assert PROBE.CRAWLERS["CCBot"].purpose == "training"
    assert PROBE.CRAWLERS["Applebot"].fallback == "Googlebot"


def test_search_fallback_only_when_unnamed():
    rules = "User-agent: Bingbot\nDisallow: /\nUser-agent: *\nAllow: /\n"
    groups = PROBE.parse_robots(rules)[0]
    assert PROBE.crawler_status(groups, "Amzn-SearchBot")["status"] == "disallowed"
    groups = PROBE.parse_robots(rules + "User-agent: Amzn-SearchBot\nAllow: /\n")[0]
    assert PROBE.crawler_status(groups, "Amzn-SearchBot")["via"] == "Amzn-SearchBot"


# ---- llms.txt

def test_llms_present_and_absent(result):
    present = result["llms"]["llms.txt"]
    assert present["status"] == "present" and present["first_heading"] == "# Acme"
    assert present["h1_first"] and present["link_count"] == 1 and present["size"] > 50
    absent = result["llms"]["llms-full.txt"]
    assert absent["status"] == "absent" and absent["http_status"] == 404
    assert "llms-format" not in checks(result)
    assert checks(result, "/llms-full.txt") == []


def test_llms_format_matches_lighthouse_only():
    # Lighthouse: H1 anywhere, any [text](url) link, >= 50 chars. A `---` line and a late H1 pass its audit.
    ok = "Intro line\n\n---\n\n# Acme\n\n- [Home](https://acme.test/): the start page\n"
    lighthouse, spec = PROBE.llms_format_problems(ok)
    assert lighthouse == []
    assert spec and "plugin heuristic" in spec[0]
    lighthouse, _ = PROBE.llms_format_problems("# A\nHome: https://a.test/\n")
    assert any("links" in p for p in lighthouse) and any("50" in p for p in lighthouse)


@pytest.mark.parametrize("status,ctype,body", [
    (200, "text/html", FIXTURES["/llms.txt"][2]),
    (200, "text/plain", "<!doctype html><html></html>"),
    (200, "text/plain", "  "),
    (429, "text/plain", ""),
    (503, "text/html", "Busy"),
])
def test_llms_audit_failure(serve, status, ctype, body):
    serve("/llms.txt", body, status, ctype)
    findings = []
    data = PROBE.check_llms("https://acme.test", "llms.txt", 5, findings)
    assert data["status"] != "present"
    assert len(findings) == 1 and findings[0]["severity"] == "medium"
    assert "Lighthouse" in findings[0]["evidence"]


# ---- pages

def test_non_html_stops_at_content_type(serve):
    url = serve("/data", "{}", ctype="application/json")
    report = PROBE.probe(url)
    hits = [f for f in report["findings"] if f["url"] == url]
    assert len(hits) == 1 and "application/json" in hits[0]["evidence"]
    assert "schema-missing" not in checks(report)
    rendered = PROBE.render_text(report, hits)
    assert rendered.count("application/json") == 1
    assert "JSON-LD blocks" not in rendered

@pytest.mark.parametrize("name", ["robots", "Googlebot", "bingbot", "OAI-SearchBot"])
def test_meta_noindex(serve, name):
    tag = f'<meta name="{name}" content="follow, NOINDEX">'
    url = serve("/directives", FIXTURES["/"][2].replace("</head>", tag + "</head>"))
    findings = []
    PROBE.check_page(url, 5, findings)
    assert len(findings) == 1
    assert findings[0]["severity"] == "high"
    assert name.lower() in findings[0]["evidence"].lower() and "noindex" in findings[0]["evidence"].lower()


def test_repeated_robots_headers(serve):
    headers = [("X-Robots-Tag", "Googlebot: noindex"), ("X-Robots-Tag", "nosnippet")]
    url = serve("/directives", FIXTURES["/"][2], headers=headers)
    findings = []
    PROBE.check_page(url, 5, findings)
    assert len(findings) == 2
    for directive, severity in [("noindex", "high"), ("nosnippet", "medium")]:
        assert any(f["severity"] == severity and directive in f["evidence"].lower()
                   and "x-robots-tag" in f["evidence"].lower() for f in findings)


def test_snippet_limits(serve):
    tag = '<meta name="robots" content="index, max-snippet: 0">'
    html = FIXTURES["/"][2].replace("</head>", tag + "</head>").replace("<p>", "<p data-nosnippet>")
    findings = []
    PROBE.check_page(serve("/directives", html), 5, findings)
    assert len(findings) == 2
    assert any(f["severity"] == "medium" and "max-snippet:0" in f["evidence"].replace(" ", "") for f in findings)
    assert any(f["severity"] == "low" and "data-nosnippet" in f["evidence"] for f in findings)


def test_robots_directive_lookalikes(serve):
    body = '<meta name="description" content="noindex"><meta name="robots" content="max-snippet:100">'
    url = serve("/directives", FIXTURES["/"][2].replace("</head>", body + "</head>") + "<p>data-nosnippet</p>")
    findings = []
    PROBE.check_page(url, 5, findings)
    assert findings == []


def test_valid_jsonld_page_fields(result):
    page = result["pages"][0]
    assert page["title"] == "Acme" and page["lang"] == "en" and page["meta_description"] == "Acme desc"
    assert page["canonical"] == "https://acme.test/"
    # Nested publisher/author entities are references, not page entities: not listed, not judged.
    assert page["jsonld"][0]["ok"] and sorted(page["jsonld"][0]["types"]) == ["Article", "Organization"]
    assert checks(result, page["url"]) == ["not-https", "robots-disallow"]


def test_jsonld_parse_error(result):
    page = next(p for p in result["pages"] if p["url"].endswith("/broken"))
    assert page["jsonld"][0]["ok"] is False and page["jsonld"][0]["error"]
    hit = next(f for f in result["findings"] if f["check"] == "schema-parse-error")
    assert hit["severity"] == "high" and "block 0" in hit["evidence"]
    assert "schema-missing" not in checks(result, "/broken")


def test_plain_page_on_site_with_jsonld(result):
    found = checks(result, "/plain")
    assert "schema-missing" not in found
    assert {"meta-description-missing", "canonical-missing", "html-lang-missing"} <= set(found)
    assert "thin-body-without-js" not in found


def test_malformed_jsonld_does_not_hide_later_blocks(serve):
    url = serve("/mixed", '<script type="application/ld+json">{"@type":7}</script>'
                '<script type="application/ld+json">{</script>'
                f'<script type="application/ld+json">{GOOD_JSONLD}</script>')
    report = PROBE.probe(url)
    blocks = report["pages"][0]["jsonld"]
    assert len(blocks) == 3 and not blocks[1]["ok"]
    assert "schema-parse-error" in checks(report)
    assert "Organization" in blocks[2]["types"]


@pytest.mark.parametrize("answer", [{"@id": "#a"}, [{"@id": "#a"}], [{"text": "Here."}]])
def test_faq_graph_references_and_answer_arrays(serve, answer):
    graph = [{"@type": "FAQPage", "mainEntity": [{"@id": "#q"}, {"@id": "#missing"}]},
             {"@id": "#q", "@type": "Question", "name": "Where?", "acceptedAnswer": answer},
             {"@id": "#a", "@type": "Answer", "text": "Here."}]
    url = serve("/faq", f'<script type="application/ld+json">{json.dumps({"@graph": graph})}</script>')
    report = PROBE.probe(url)
    hits = [f for f in report["findings"] if f["check"] == "schema-faq-item-incomplete"]
    assert len(hits) == 1 and "mainEntity[1]" in hits[0]["evidence"]


def test_missing_schema_is_low_once_per_site(serve):
    report = PROBE.probe(serve("/a", BODY), [serve("/b", BODY)])
    hits = [f for f in report["findings"] if f["check"] == "schema-missing"]
    assert len(hits) == 1 and hits[0]["severity"] == "low"
    other = serve("https://else.test/a", BODY)
    report = PROBE.probe(serve("/", FIXTURES["/"][2]), [other])
    assert [f["url"] for f in report["findings"] if f["check"] == "schema-missing"] == ["https://else.test"]


@pytest.mark.parametrize("attrs", ['itemscope itemtype="https://schema.org/Article"',
                                   'vocab="https://schema.org/" typeof="Article"'])
def test_inline_markup_counts_for_the_site(serve, attrs):
    report = PROBE.probe(serve("/a", BODY), [serve("/b", f"<article {attrs}>{BODY}</article>")])
    assert "schema-missing" not in checks(report)


def test_js_shell_is_flagged_as_heuristic(result):
    hit = next(f for f in result["findings"] if f["check"] == "thin-body-without-js")
    assert hit["url"].endswith("/shell") and "heuristic" in hit["evidence"]


def test_unreachable_url_is_a_finding_not_a_crash(monkeypatch):
    def refuse(request, timeout):
        raise urllib.error.URLError(ConnectionRefusedError())

    monkeypatch.setattr(PROBE.urllib.request, "urlopen", refuse)
    res = PROBE.probe("https://dead.test", timeout=2)
    assert res["robots"]["status"] == "unreachable"
    assert res["pages"][0]["http_status"] is None
    unreachable = [f for f in res["findings"] if f["check"] == "unreachable"]
    assert len(unreachable) == 1 and unreachable[0]["severity"] == "high"
    assert "ConnectionRefusedError" in unreachable[0]["evidence"] or "URLError" in unreachable[0]["evidence"]


def test_http_404_page_is_unreachable(origin):
    res = PROBE.probe(f"{origin}/missing-page", timeout=5)
    hit = next(f for f in res["findings"] if f["check"] == "unreachable")
    assert hit["evidence"] == "HTTP 404"


# ---- CLI contract

def test_json_shape_and_exit_codes(origin, capsys):
    code = PROBE.main([origin, "--json"])
    out = json.loads(capsys.readouterr().out)
    assert code == 1
    assert set(out) == {"target", "timeout", "robots", "llms", "pages", "findings", "counts"}
    assert set(out["counts"]) == {"high", "medium", "low"}
    assert all(set(f) == {"check", "severity", "url", "evidence"} for f in out["findings"])
    assert sum(out["counts"].values()) == len(out["findings"])
    # Gate follows --severity: the homepage has nothing above medium except not-https.
    assert PROBE.main([origin, "--severity", "high", "--json"]) == 1
    high_only = json.loads(capsys.readouterr().out)
    assert {f["check"] for f in high_only["findings"]} == {"not-https"}


def test_text_output_and_bad_target(origin, capsys):
    assert PROBE.main([origin]) == 1
    text = capsys.readouterr().out
    assert "robots.txt: present" in text and "GPTBot" in text and "[MEDIUM]" in text
    assert PROBE.main(["http://"]) == 2


def test_optional_llms_404_keeps_clean_exit(serve, capsys):
    home = serve("/", FIXTURES["/"][2])
    serve("/robots.txt", "User-agent: *\nAllow: /\nSitemap: https://acme.test/sitemap.xml", ctype="text/plain")
    assert PROBE.main([home, "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["findings"] == []
