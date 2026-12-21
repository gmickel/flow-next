# Reach: generic fallback

> **Codex install note:** when YOU run a flow-next command on THIS Codex install, invoke it as `$flow-next-<name>` (or pick it from the skills dropdown) wherever this page writes `/flow-next:<name>` — and when the written name itself already starts with `flow-next-` (e.g. `/flow-next:flow-next-drive`), the prefix is not doubled: invoke `$flow-next-drive`. Passages describing OTHER hosts (Claude Code `claude -p` / `/loop` examples, Grok, Cursor, OpenCode sections) document those hosts' own syntax and are quoted verbatim — do not convert them.


The page an **undetectable harness** resolves to. If you are reading this because the harness could not be identified, say so once and proceed on the assumptions below - a guessed harness is worse than a named fallback.

How this harness obtains a model for a [tier](../orchestration.md#tiers-what-kind-of-model-a-job-wants). Tier names and the routing precedence are defined in [`../orchestration.md`](../orchestration.md#tiers-what-kind-of-model-a-job-wants); this page is only about reach.

## Mechanisms

| Mechanism | Here |
|---|---|
| In-session model | **Assume yes** - something is executing this, and that something is the default executor for every unset tier. |
| In-host subagent | **Assume no** until observed working. |
| Shell out to another CLI | **Assume no** until observed working. |

## What is unavailable

Unknown, which is treated as unavailable. Absence of evidence is the right default here precisely because the cost of assuming reach and being wrong is a silent, unrouted run.

## Degradation

Every tier runs on the session model, and the degradation is stated once. That is the shipped default: with no reach at all, the pipeline still runs end to end and only the tier split is lost.

## Models observed (2026-09-05)

The `claude` review backend (`review.backend claude`, observed 2026-09-05) needs only the shell-out mechanism plus the `claude` CLI installed and authenticated: it steps the ranking `claude-opus-5-6` → `claude-opus-5-5` → `claude-opus-5` → `claude-sonnet-5-6` → `claude-sonnet-5-5` → `claude-sonnet-5` → `claude-haiku-5-5` → `claude-haiku-4-5` (ids probed 2026-09-05 to 2026-12-21 on Claude Code 2.1.260 to 2.1.354; an older CLI steps past the ids it does not recognize; the CLI lists no models, so the ladder steps that static ranking only; Opus 5.6 at `high` is the top as of 2026-12-21, and Fable, the most expensive Claude tier, runs only when pinned: `review.backend claude:claude-fable-5-2:high`) and records the model in the receipt. Whether the verdict is cross-family depends on the family of whatever is executing this page.

## Driving unattended

Run `/flow-next:flow --auto` by default once the harness is observed holding a session through a full route. One invocation then drives one ready item hop after hop to its PR. Until that is observed, run `/flow-next:flow --auto --tick` per invocation. Goal mode (`/flow-next:flow --goal <spec-id or source>`, toward an outcome larger than one spec) follows the same rule, with `--tick` doing one goal action per invocation. Each hop lands its receipts, evidence echo, and ledger entry before the run ends, so the next invocation classifies from disk.

## Discover, then invoke

Before concluding a mechanism is missing, try the cheapest discovery available: ask the harness what it offers, ask any CLI on the machine for its own models. One command turns an assumption into a fact - and if the harness turns out to be a supported one, use its page in [`README.md`](README.md) instead of this one.
