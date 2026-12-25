---
name: a-unslop-ui
description: "Three design house rules for building or changing any web page, screen, component, mockup or wireframe, plus a source scan for AI-made patterns. Also reviews a page that looks AI-made, vibe-coded or like a stock template."
---

# a-unslop-ui

The project's own design docs, tokens, existing screens and rules come first. Beyond the rules below, design the page the way you would without this skill.

## House rules

These are one designer's taste. Replace them with your own. Flag an explicit conflict with a project rule before changing the affected element.

- Never put a coloured bar down one side of a selected row, card, callout or notice, even in a wireframe or when drawn with an inset shadow or pseudo-element. Show state with a background tint, text weight, an icon or a thin border all the way round. A plain neutral divider can separate a panel from the page.
- Never put a thick coloured edge on a rounded card or sheet, including the top edge. Put the brand colour on a straight line inside the box, on links or on a focus indicator.
- Never place a small label above a big title, with or without a short line beside it. Put wayfinding in the navigation, a side rail, a running header line or the footer.

## Scan the source

Run `python3 "${CLAUDE_SKILL_DIR}/scripts/devibe_scan.py" PATH` when the page is built. Use `--severity high` for high findings or `--json` for structured output. Fix breaches of the house rules. Every other hit is a question: keep it when it suits the page. Mark a deliberate match with `unslop-ignore` on its line. Directory scans skip docs, mockups, demo, storage, references and hidden folders. Pass the file itself to inspect one of those.

## Review a page that looks AI-made

Open the page at 390 and 1440 pixels wide, with whatever browser or screenshot tool you have, and look at both. If the page cannot be opened, say so. Check it against [the pattern list](references/tells.md), then scan the source. Report the verdict and biggest change first, then findings in priority order with a fix and a `file:line` or screen. Finish with what you could not check.

Scanner adapted (MIT) from [vibecoded-design-tells](https://github.com/JCarterJohnson/vibecoded-design-tells).
