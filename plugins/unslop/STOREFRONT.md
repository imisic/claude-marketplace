---
name: unslop
tagline: Three short Claude Code skills that review AI-generated writing and web design, and catch changes that weaken tests.
kind: plugins
repo_url: https://github.com/imisic/claude-marketplace
install_cmd: /plugin install unslop@imisic
tags: product-managers, developers, claude-code, standards, writing
---

Use AI to draft something and it often comes out sounding like AI: the same words, the same rhythm, the same stock look everyone else gets. unslop is three short tools. One drafts and checks prose, one applies a few design rules and scans a web page's source, and one checks whether a change made your tests prove less. Each has a script that reports file, line and fix, and you can mark something you chose on purpose with `unslop-ignore`.

**The house rules are one person's taste.** Both the writing and the design skill carry a few firm rules of mine. Replace them with yours.

**What you get**

- [a-unslop-text](/toolshed/skills/a-unslop-text) for reader-facing prose: docs, posts, emails.
- [a-unslop-ui](/toolshed/skills/a-unslop-ui) for web pages: three design rules, a source scan and a page review.
- [a-unslop-code](/toolshed/skills/a-unslop-code) for diffs that touch tests.

Version 1.7.0 makes all three much shorter and clearer. The code tool now does one thing, the weakened-test check, and no longer scans source for style.

The scripts and word lists are adapted from the [vibecoded-design-tells](https://github.com/JCarterJohnson/vibecoded-design-tells) research (MIT).
