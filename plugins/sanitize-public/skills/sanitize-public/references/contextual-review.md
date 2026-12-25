Read-only privacy review. Do not edit, create, or delete any file. No network.

The files under SCOPE are about to be published. A pattern scanner and a secret scanner have already run. Your job is what a pattern cannot see.

## What must not appear, not even described in recognisable words

- The author's employer and its internal names, org units, initiatives, markets and apps. The author's role, role changes or availability.
- Clients, client projects, and any real person other than the named author.
- Home or office infrastructure: hostnames, self-hosted services, machine names, hosting details, addresses, personal paths, how secrets are kept.
- Other private projects, by name or recognisable description. Identifiers in code, fixtures and test data count.
- Unreleased plans, private opinions about named people or companies, internal incidents told with identifying detail.

## Where leaks hide

Changelog entries and "why this exists" paragraphs, worked examples, test fixtures, test data taken from real work, code comments, and dotfiles at the repo root.

## Output (final message only, under 4000 characters)

Per finding: BLOCK / FIX / NOTE, file:line, the class of leak, why it identifies something private. Describe the leaked thing by class and location; never quote a private name or term. Then the false positives you considered and dismissed, briefly. Last line: `VERDICT: CLEAN` or `VERDICT: N findings`.
