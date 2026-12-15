---
id: fn-309-decided-audit-changes-each-with-its
title: Decided audit changes, each with its test (audit 2026-10 wave 3)
---
# Decided audit changes, each with its test (audit 2026-10 wave 3)

## Goal & Context
<!-- Goal & Context: 40% [paraphrase], 60% [inferred] -->

The October efficiency audit's line-by-line review flagged changes that could not ship as plain trims, because each changes what an agent reads, asks or accepts. The maintainer decided all of them on 2026-10-31, together with the audit's earlier decision list, and asked that each spec "test what it needs to test so we're not flying blind". This spec holds those decisions that change behaviour, each with the check that must pass before it ships; the two pure wording fixes went to fn-307. [paraphrase]

## Architecture & Data Models

No new components and no new flowctl verbs. Changes edit existing skill text (capture, work, plan-review, prime, resolve-pr); comparison runs and their records live in the maintainer's eval repository, never in this one. [inferred]

## Edge Cases & Constraints

- A comparison run holds model, effort and harness constant between before and after, and records its inputs, outputs and the measure it compares; a change whose comparison shows a regression does not ship. [inferred]
- Tests assert behaviour or a minimal token (G2); new tests drive a real fence or path. [inferred]
- The full unit suite and Ruff pass once at the end, and the Codex mirror is regenerated and its check passes. [inferred]

## Acceptance Criteria

- **R1:** Capture asks its must-ask cases the way the working rules say: related questions go in one prompt per round instead of one per turn, each still with its recommendation and confidence tier. Errors: a case whose answer changes which other cases apply is asked in a later round, not guessed. Verified by a small screen on fixture conversations that each trigger two or more must-ask cases: the grouped version asks fewer rounds, every case is still answered, and the saved specs match the before version's on title, criteria and tags. [paraphrase]
- **R2:** On work's default single-task inline path, the task and spec bodies are read once, through the anchor bundle, keeping the metadata reads the gates need; the no-plan fork, a direct continuation and the multi-task route keep their body reads. Errors: a failed anchor read stops as today. Verified by a comparison run of single-task work on fixture tasks (the worker-stage bank or equivalent) before and after: the same tests pass, the task is done with the same evidence, and the transcript shows the bodies read once instead of twice. [inferred]
- **R3:** Plan review keeps its checkpoint before every dispatch but reads the spec body only when a fix is needed, and the fix step reads the current, possibly person-edited spec before editing it. Errors: no error surface beyond the fix loop's. Verified by one SHIP round and one NEEDS_WORK round on fixture specs before and after: same verdicts and receipts, and on NEEDS_WORK a hand edit made to the spec before the fix survives the fix. [inferred]
- **R4:** Prime's environment cross-reference (DE1) and setup-stage (DE4) checks read the values `flowctl prime classify` already emits instead of recomputing them, keeping prime's judgment on top (the undeclared-variable threshold and the documented-config downgrade). Errors: an absent emitter field falls back to today's host check. Verified before the switch by comparing the emitter's values with the host's current results on at least four representative repositories (a monorepo, a single-package app, a library, a repository with no environment template): the switch ships only where they agree, and each disagreement is either fixed in the emitter or keeps that check on the host. [inferred]
- **R5:** resolve-pr refuses a pull request or comment URL whose repository is not the current checkout's, with a message naming both repositories and telling the person to run it from that repository's checkout; it fetches and changes nothing. Errors: a URL it cannot parse fails with a message naming it, as today. Verified by a test that runs the argument fence with a foreign-repository URL against a stub `gh` and asserts the refusal message and that no fetch ran, and with a same-repository URL that it proceeds. [inferred]
- **R6:** The comment resolver returns one verdict object per thread, including each thread of a cluster (the cluster's assessment rides on each), and resolve-pr's collection check counts verdicts per thread instead of per unit, so every thread in a cluster gets its reply and resolution. Errors: a thread with no verdict is re-dispatched once, as a unit is today. Verified by a test that feeds the reply/resolve step a two-thread cluster's verdicts and sees two replies and two resolutions, and by one resolve-pr run on a pull request with a two-thread cluster. [paraphrase]
- **R7:** The RepoPrompt (`rp`, `export`) removal notices are gone from impl-review, plan-review, completion review, work and setup; flowctl keeps its own notice for a stored `rp` value, and a typed `--review=rp` gets flowctl's list of valid backends. Errors: an `rp` value from config or environment still stops with flowctl's message. Verified by the backend-spec tests and a run of `--review=rp` and of a config holding `rp`, each stopping with a message that names the valid backends. [paraphrase]
- **R8:** Map supports the current clawpatch line: the supported range is widened to the newest version that passes map's tests and one real `clawpatch map` run, and the range stays in one place (the map script), with SKILL.md pointing at it. Errors: a version outside the new range still warns and continues. Verified by map's tests and one map run against clawpatch 0.8.x on a fixture repository, recorded in the PR; if 0.8 fails, the range is not widened and the failure is reported. [paraphrase]
- **R9:** `flow --auto` no longer accepts `--research` (it chose a research backend that no longer exists; research before a build is triggered by the route matrix's read-first rule) or the `--dry-run` alias; either now warns as an unknown flag and is ignored. Errors: no error surface beyond the unknown-flag warning. Verified by the flow --auto argument tests, updated to assert both flags warn and change nothing. [paraphrase]
- **R10:** Prime's remediation templates write current tool versions (pre-commit-hooks, ruff-pre-commit, the Biome schema, actions/checkout) and drop the note that hooks matter more to agents than CI, which contradicts its gate topology rule. Errors: no error surface. Verified by checking each pinned version against the tool's latest release at build time, and by validating each changed template with its tool (pre-commit's config validation, Biome's schema check, a workflow syntax check). [paraphrase]
- **R11:** memory-migrate honours the unattended markers (`FLOW_AUTONOMOUS`, `mode:autonomous`) as audit does, behaving as its existing `mode:autofix`: no questions, mechanical defaults, cleanup declined and reported. Errors: no error surface beyond autofix's. Verified by a run with `mode:autonomous` on fixture legacy memory files: no question asked, entries migrated, originals untouched. [paraphrase]
- **R12:** The spec template's customization guide and cross-links move to the scaffold guide on flow-next.dev; the template keeps one comment pointing there, so new specs stop carrying about 1.8 KB of comments. Errors: no error surface. Verified by `flowctl spec skeleton` output no longer containing the guide, the template drift test with the repository's own SPEC.md re-synced, one capture run still writing every section the template names, and the flow-next.dev guide carrying the moved text. [paraphrase]

## Boundaries

- No new configuration keys or flags; resolve-pr gains no option to act on another repository. [inferred]

## Decision Context

The maintainer settled the five on 2026-10-31: capture follows the working rules' grouping ("the intent was grouping multiple questions per round", with a test), and work's double read, plan review's spec read, prime's emitter switch and resolve-pr's repository handling were each approved. For resolve-pr, refusing a foreign repository was chosen over carrying the repository through every call: land and people run resolve-pr from the pull request's own checkout, and acting on another repository's pull request from this checkout would edit the wrong files. [paraphrase]
