# unslop

unslop helps writers, developers and web designers revise output that reads as generic AI work. It has three short skills: one for prose, one for web design, and one that checks whether a change weakened the tests. Each has a script that prints the file, line and a suggested fix for every match. Mark a deliberate choice with `unslop-ignore` and the script leaves it alone.

## Install

```
/plugin marketplace add imisic/claude-marketplace
/plugin install unslop@imisic
```

Then the commands are `/unslop:a-unslop-text`, `/unslop:a-unslop-code` and `/unslop:a-unslop-ui`. You install the plugin, you run the skills.

Needs Python 3 for the scanners. Output is findings in the terminal (file, line, fix), or JSON with `--json`.

The longer write-up lives on the storefront: [ivanmisic.net/toolshed/plugins/unslop](https://ivanmisic.net/toolshed/plugins/unslop).

## The three skills

| Skill | Surface | Script |
|---|---|---|
| `a-unslop-text` | Prose: docs, READMEs, posts, emails | `unslop_text_scan.py` |
| `a-unslop-ui` | Web pages: HTML, CSS, JS, JSX, Vue, Svelte, Astro, PHP, Twig | `devibe_scan.py` |
| `a-unslop-code` | Test changes in a git diff | `unslop_code_scan.py` |

## a-unslop-text

Drafts, rewrites and audits prose for its reader. It starts from who is reading and what they should do, applies a few house rules (replace them with yours), and runs a scanner last. `--compare ORIGINAL REWRITE` lists numbers, links, negations and modal verbs that a rewrite dropped or added. `references/voice-profile.md` explains how to build a private voice profile from your own writing.

```bash
python3 skills/a-unslop-text/scripts/unslop_text_scan.py <path>
```

## a-unslop-ui

Three house rules (no coloured bar down one side of a card or row, no thick coloured edge on a rounded card, no small label above a big title), a source scan for AI-made patterns, and a way to review a page at phone and desktop width. The rules are one designer's taste, so replace them with your own.

```bash
python3 skills/a-unslop-ui/scripts/devibe_scan.py <path>
```

## a-unslop-code

Flags removed assertions, newly skipped tests and checks that are always true. It is a narrow check, and a finding is a question: a moved assertion is flagged too.

```bash
git diff | python3 skills/a-unslop-code/scripts/unslop_code_scan.py --diff
python3 skills/a-unslop-code/scripts/unslop_code_scan.py --diff-base REF
```

The commands above run from a clone of this repo, starting in `plugins/unslop/`.

## Use

Claude can start each skill during related work, or you can run it by name.

## Examples

- `Review docs/launch-post.md with a-unslop-text and rewrite anything that reads machine-written.`
- `Check templates/landing.html with a-unslop-ui.`
- `Run a-unslop-code against main and tell me which tests now prove less.`

## Privacy

Everything runs on your machine. The skills read the files you point them at, the scanners are standard-library Python that print findings to your terminal, and the plugin itself collects nothing, stores nothing outside your project and sends nothing anywhere. There is no telemetry. Your conversation with Claude is processed by Anthropic under its usual terms; that is separate from the plugin. Retention: the plugin's author never receives any of it, and the only thing kept is what the plugin writes in your own project, which you can delete at any time.

## Support

Questions, bugs or a security concern: open an issue at https://github.com/imisic/claude-marketplace/issues, or email hello@ivanmisic.net.

## Credits

The scripts and word lists are adapted (MIT) from the vibecoded-design-tells research by JCarterJohnson (https://github.com/JCarterJohnson/vibecoded-design-tells). Several text patterns come from blader/humanizer (MIT).
