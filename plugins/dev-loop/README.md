# dev-loop

dev-loop gives developers three commands for the daily loop in Claude Code. `/dev-loop:fix` shows a bug before fixing it, or checks a pasted review report against the code and fixes the real findings. `/dev-loop:commit` checks for secrets and unwanted files, then commits only your own changes with a Conventional Commits message. `/dev-loop:ship` runs your project's review skill, fixes what it finds and commits, pausing after the review for your go-ahead. None of them assumes a language or framework; each layers your project's own conventions on a general method.

Once it is listed, you can also add it from Anthropic's plugin directory: **Customize > Plugins** in claude.ai, or `/plugin` in Claude Code.

## Install

```
/plugin marketplace add imisic/claude-marketplace
/plugin install dev-loop@imisic
```

The longer write-up lives on the storefront: [ivanmisic.net/toolshed/plugins/dev-loop](https://ivanmisic.net/toolshed/plugins/dev-loop).

## Commands

| Command | Does |
|-|-|
| `/dev-loop:fix` | Reproduce one bug and fix its cause, or check every finding in a review report against the code and fix the real ones |
| `/dev-loop:commit` | Leaves other people's changes alone, stops on secrets and unwanted files, stages files by name, writes a Conventional Commits message |
| `/dev-loop:ship` | Chains review, fix, and commit, pausing after the review for your go-ahead |

`fix` and `commit` need no setup. `ship` calls the project's review skill, so it pairs with `a-review-optimizer` (in the dev-workflow-forge plugin), which generates one tuned to your stack.

All three commit, deploy, or rewrite code, so all three wait for you to type them. Claude never decides on its own that a change looks ready to ship.

Claude Code has its own `/ship`, which pushes and opens a pull request. `/dev-loop:ship` is different: it stops at a reviewed commit and never pushes on its own.

## Examples

- `/dev-loop:fix the login form returns 500 when the email has a plus sign`
- `/dev-loop:fix` followed by a pasted review report (it checks each finding against the code and fixes Critical ones first)
- `/dev-loop:ship --no-commit` (runs your review, fixes what it finds, and stops before committing so you can look)

## Privacy

Everything runs on your machine, inside the repository you are working in. The skills read your code and git state, edit files you approve, and run your project's own checks and git commands. `/dev-loop:commit` pushes only when you explicitly ask it to. The plugin itself collects nothing and sends nothing anywhere, and there is no telemetry. Your conversation with Claude is processed by Anthropic under its usual terms; that is separate from the plugin. Retention: the plugin's author never receives any of it, and the only thing kept is what the plugin writes in your own project, which you can delete at any time.

## Support

Questions, bugs or a security concern: open an issue at https://github.com/imisic/claude-marketplace/issues, or email hello@ivanmisic.net.
