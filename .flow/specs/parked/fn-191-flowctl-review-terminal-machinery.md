---
id: fn-191-flowctl-review-terminal-machinery
title: "flowctl review-terminal machinery: extract to a package on the proven pattern"
after: [fn-190-flowctl-startup-importable-entry-for]
---
# fn-191-flowctl-review-terminal-machinery flowctl review-terminal machinery: extract to a package on the proven pattern

## Goal & Context
<!-- scope: business -->

The review-terminal machinery — round reservations, journal lifecycle, replay gating, hash epochs, supersession, stall rules, ratchet rendering — lives inline in a ~51.7k-line module, and that location has cost real review rounds: a fix landed on one dispatch path while a byte-identical sibling stayed wrong, because nothing made the sibling visible. The same monolith also makes every downstream artifact fragile: no agent reads the file (it is well past a million tokens), so all navigation is grep plus offset reads, and plan-sync repeatedly re-anchors coordinates as the file shifts by hundreds of lines per task. This session's own re-verification is the cheapest possible illustration: the region boundary moved 366 lines in nine days, and the earlier spec's own line references had all rotted.

The extraction pattern is already proven in this repository by the tracker package — a deterministic package with a generated manifest and an integrity test, propagated by the existing distribution mechanism. This spec applies that template to the most parity-sensitive region in the file.

**Honest scope statement, because it changes how the value should be judged:** the region is roughly a twentieth of the module. After this lands, flowctl is still a large single file and agents still navigate it by grep. What this spec delivers is one drift-prone subsystem made cohesive, plus the extraction contract paid for once — manifest, propagation, injection wiring, integrity test, three-load-identity coverage — so any later extraction is mechanical. The navigation payoff arrives with the *sequence*, not with this spec. If the sequence is not intended, the honest expected return is one parity fix and some added indirection, and this spec should be declined rather than trimmed.

## Architecture & Data Models
<!-- scope: technical -->

**Boundary by symbol, never by coordinate.** The moved region is defined as an explicit symbol list, re-derived by grep at implementation time. Adjacent symbols that stay behind are named explicitly, including the re-review preamble builder and the prompt-template loaders and builder — those stay so that prompt-pinned constants never move, which keeps their hashes identical by construction rather than by careful editing.

**One-directional wiring, injected.** The host module loads the package behind a lazy path guard with a soft-fail message, exactly as the tracker package is loaded. The package never imports the host by name. This is not a style preference: under direct script invocation the host module is `__main__`, so importing it by name would execute a *second* module instance with its own lock and cache singletons — a silent split-brain whose symptom is corrupted concurrency behavior, not an import error. The host therefore passes itself (or a narrow context object of the callables the region needs) into the package at wiring time, and the host keeps facade re-exports of every extracted symbol so its own call sites stay verbatim.

**The reachable-symbol set is derived, not guessed.** The moved region reaches further than the obvious helpers — receipt recovery paths, receipt locking and preservation, findings validation, criteria parsing. A mechanical cross-boundary inventory (an AST or linter pass over the moved code) precedes the move; a hand-written list is how a missing import becomes a runtime failure in a rarely-taken branch.

**Three load identities, all real.** The code must work when the host is imported through the new entry, when it is run directly as a script, and when the authenticated static-help path exec's it in memory. These are different module identities, so they are separate test cases, not one.

**Distribution is a contract, not a copy.** The package ships with a generated manifest, propagates to the committed dogfood copy and every install channel by the mechanism that already carries the tracker package, and an integrity test asserts the distribution. Two failure directions matter: a stale install missing the package must soft-fail naming it, and a tampered or absent manifest must make installers fail closed. The manifest literal must not appear in the host module's source — per-command hashing there is pinned against, and the manifest check belongs to the generator and installers.

## API Contracts
<!-- scope: technical -->

Externally observable behavior is unchanged: same subcommands, same flags, same exit codes, same JSON shapes, same marker strings, same receipt and journal file formats on disk. Internally, the contract added is the package boundary:

- the host injects a context providing the helpers the region needs; the package declares what it requires and never reaches back by module name;
- the host re-exports every extracted public symbol under its original name;
- the package's own failure to load produces a message naming the package and the remedy, not a traceback.

## Edge Cases & Constraints
<!-- scope: technical -->

- **Split-brain under direct invocation** — covered above; the test for it is behavioral (two instances would not share a lock), not an import assertion.
- **Stale or partial install** missing the package → soft-fail naming it, mirroring the tracker package's message shape.
- **Tampered or absent manifest** → installers fail closed.
- **Prompt-pinned constants** do not move; their hashes stay identical, and the pinning test needs no edit.
- **Concurrency invariants are the risky half.** The region owns lock-guarded writes, atomic replacement, and reservation accounting. These are pinned today by white-box tests that import internals; those tests must keep passing against the new import path without weakening — a test that gets easier to satisfy after a move is a regression, not a cleanup.
- **One-time anchor churn** across open specs and task files that reference coordinates in the moved region: land in one change, run plan-sync afterwards, and note the churn in the change entry so the next reader does not treat rotted anchors as a defect.
- **Windows and the OS smoke matrix** must stay green — the package rides the same propagation the smoke exercises.
- Standing criteria in `.flow/criteria.md` apply as written and are not restated here.

## Acceptance Criteria
<!-- scope: both -->

- **R1:** The review-terminal region lives in its own package, with the boundary recorded as a symbol list (re-derived at implementation time, not inherited from stale coordinates), and the host module shrinks by at least the moved region. Symbols named as staying behind — the re-review preamble builder, the prompt-template loaders and builder — remain in the host. Errors: a symbol that cannot move without taking a pinned prompt constant with it stays behind and is recorded as such.
- **R2:** The package never imports the host by module name; the host injects the required context, derived from a mechanical cross-boundary symbol inventory rather than a hand-written list, and re-exports every extracted symbol under its original name. Behavior is verified under all three load identities — imported entry, direct script, authenticated static path. Errors: a missing injected symbol surfaces at wiring time with the symbol named, never as an attribute error inside a rare branch.
- **R3:** Distribution integrity holds: generated manifest, propagation to the dogfood copy and every install channel by the existing mechanism, and an integrity test in the shape of the tracker package's. Errors: stale install missing the package → soft-fail naming the package and remedy; tampered or absent manifest → installers fail closed; the manifest literal never appears in the host module's source.
- **R4:** Zero behavior change: subcommands, flags, exit codes, JSON shapes, marker strings, and on-disk receipt and journal formats are identical; prompt-pin hashes unchanged; the white-box tests covering locks, reservations, epochs, and atomicity pass against the new import path **without being weakened**. Errors: no error surface beyond the gate itself.
- **R5:** Full suite, lint, and the OS smoke matrix are green; docs that describe the module layout and the propagation recipe are updated; plan-sync runs after landing; the change entry records the one-time anchor churn and names the specs affected. Errors: no error surface beyond R4.

## Boundaries
<!-- scope: business -->

- **This spec extracts exactly one subsystem.** Backend dispatch, receipts and findings, and the gate helpers are explicitly not in scope; each is its own later decision, taken with this extraction's outcome as evidence.
- No behavior change, no new config keys, no CLI additions, no schema changes.
- No startup-performance work — that is the launcher spec, and this spec makes no startup claim.
- No renaming or re-homing of the tracker package, and no change to its manifest contract beyond reusing the mechanism.
- No language port.

## Decision Context
<!-- scope: both -->

Split out of an earlier combined spec 2026-08-13 so that the measured startup win could ship on its own risk profile. This half's justification is different in kind: parity and navigation, evidenced by a review ledger where sibling sites drifted, not by a benchmark.

**Why this region first:** it is where the drift actually bit, and it is the newest and most parity-sensitive machinery in the file. Picking by evidence beats picking by size.

**Why injection rather than an import:** direct script invocation makes the host `__main__`, so a by-name import silently creates a second module instance with separate lock and cache singletons. Injection makes that impossible rather than forbidden.

**Why a symbol list rather than line ranges:** the earlier spec's coordinates rotted within days — the boundary moved 366 lines in nine days while the symbols stayed put. Coordinates in a spec are a durability violation for exactly this reason.

**Rejected: extracting several subsystems in one pass.** It multiplies the anchor churn and makes "zero behavior change" unverifiable in one review. The pattern gets proven once, cheaply, then repeats.

## Parked unknowns

- Whether the follow-on extractions are worth doing at all. It is decidable only after this one lands and we can see whether the parity class actually stops recurring in review — not before, and not by argument. What would resolve it: the next few review cycles touching this subsystem, plus whether plan-sync anchor churn measurably drops for work in the extracted region.

## Remaining work

Folded in verbatim from Classic's unfinished tasks (`.flow/tasks/fn-191-flowctl-review-terminal-machinery.<n>.md`) during the port to Flow-Next One; Classic's empty placeholder sections are left out and headings are demoted.

### Task 1: Cross-boundary symbol inventory + extract the region into the package with injected context (satisfies R1, R2)

#### Description
Move the review-terminal region into its own package next to the tracker package, wired by explicit injection so the package never imports the host by name. The inventory of what the moved code reaches is DERIVED mechanically first - a hand-written helper list is how a missing symbol becomes a runtime failure in a rarely-taken branch.

**Size:** M/L (if the inventory shows the region cannot move without dragging a pinned prompt constant, split rather than stretch)
**Files:** NEW package dir beside `plugins/flow-next/scripts/flowctl_tracker/` (implementer names it, e.g. `plugins/flow-next/scripts/flowctl_review/`); `plugins/flow-next/scripts/flowctl.py` (region removed, facade re-exports + lazy load guard added)
**Touches:** [plugins/flow-next/scripts/flowctl.py, plugins/flow-next/scripts/flowctl_review/**]

##### Approach
- **Boundary is the symbol list, re-derived at implementation time.** Reference derivation 2026-08-13 on main @ 9e111db4: region runs from `get_max_review_iterations` (~:9912) through the COMPLETE `build_convergence_ratchet_block` function (def ~:12420, body ends ~:12544) - about 2,633 lines. `build_rereview_preamble` (~:12545) STAYS. The prompt-template loaders and `build_review_prompt` STAY, so no pinned prompt constant moves and `test_prompt_text_pinned` needs no edit. These coordinates drifted 366 lines in nine days - grep the symbols, never trust the numbers.
- **Mechanical inventory before the move:** run an AST or linter pass over the moved region to list every name it resolves outside itself. The obvious helpers (atomic JSON write, timestamp, flow-dir resolution, spec-json lookup, load-or-exit, epic normalization, the cross-process lock error) are a STARTING list only - the region also reaches receipt-recovery paths, receipt locking/preservation, findings validation, and criteria parsing. Record the derived list in the task summary.
- **Wiring direction is one-way and injected.** Host loads the package behind the lazy `sys.path` guard + soft-fail message pattern the tracker package already uses. The package NEVER does `import flowctl`: under direct script invocation the host module is `__main__`, so a by-name import executes a SECOND instance with its own lock and cache singletons - silent split-brain, not an ImportError. Host passes itself (or a narrow context object of the inventoried callables) at wiring time.
- **Facade re-exports:** the host keeps every extracted public symbol reachable under its original name so its own call sites stay verbatim and no unrelated diff appears.
- **Three load identities are three test cases:** host imported through the entry, host run directly as a script, and the authenticated static-help in-memory exec. Do not collapse them.
- Follow the tracker package's contract exactly - deterministic, stdlib-only, no per-command hashing inside the host source (`test_no_per_command_hashing` asserts the manifest literal never appears in flowctl.py).
- Do NOT change behavior. If the move surfaces a latent bug, record it and leave it - a fix inside a 'zero behavior change' extraction is unreviewable.

##### Investigation targets
**Required** (read before coding):
- `plugins/flow-next/scripts/flowctl_tracker/` - the pattern being copied: package layout, lazy load guard, soft-fail message shape, manifest
- `plugins/flow-next/scripts/flowctl.py` at the tracker package's lazy `sys.path.insert` guard sites - the load pattern to mirror
- `plugins/flow-next/tests/test_review_convergence_cap.py` and `test_review_convergence_journal.py` - the white-box invariants (locks, reservations, epochs, atomicity) that must pass unweakened against the new import path

**Optional** (reference as needed):
- `plugins/flow-next/scripts/flowctl_bootstrap.py` - the third load identity

##### Key context
- This region is where review GATING lives; a subtle bug here decides whether work ships. Prefer stopping and reporting over improvising.
- The two convergence test files are the densest coverage in the repo - run them constantly during the move, not at the end.

##### Acceptance
- [ ] Region lives in the new package; symbol list recorded in the task summary as the boundary (re-derived, not copied from stale coordinates); named stay-behind symbols still in the host
- [ ] Mechanical cross-boundary inventory recorded; every injected name traced to it
- [ ] Package contains no `import` of the host module by name; host injects context; missing injected symbol surfaces at wiring time naming the symbol
- [ ] Facade re-exports keep every extracted symbol reachable under its original name
- [ ] Behavior verified under all three load identities (entry-imported, direct script, authenticated static path)
- [ ] `test_prompt_text_pinned` green with unchanged hashes; no prompt constant moved
- [ ] Focused suites green: `cd plugins/flow-next/tests && python3 -m unittest test_review_convergence_cap test_review_convergence_journal test_review_receipt_schema test_review_json_tallies test_flowctl_surface -q`

### Task 2: Distribution integrity contract for the new package (satisfies R3; after task 1)

#### Description
Give the package the same distribution integrity contract the tracker package has: generated manifest, propagation through the existing mechanism to every channel and the committed dogfood copy, an integrity test, and both failure directions (stale install soft-fails; tampered manifest fails closed).

**Size:** M
**Files:** manifest generator (extend the existing one rather than adding a second); `scripts/gen_tracker_manifest.py` or its successor; `scripts/install-codex.sh`; `plugins/flow-next/skills/flow-next-setup/workflow.md`; ralph-init copies; `.flow/bin/` propagation; `plugins/flow-next/tests/` (new integrity test in the shape of `test_tracker_distribution`)
**Touches:** [scripts/gen_tracker_manifest.py, scripts/install-codex.sh, plugins/flow-next/skills/flow-next-setup/workflow.md, plugins/flow-next/skills/flow-next-ralph-init/**, plugins/flow-next/tests/**, .flow/bin/**]

##### Approach
- Extend the EXISTING propagation and manifest mechanism - the installers already rsync a package dir; widen that path, never introduce a parallel one.
- Both failure directions are acceptance criteria, so implement both: a `.flow/bin` copy missing the package after a partial upgrade produces an actionable soft-fail naming the package (mirror the tracker package's message shape, never a bare traceback); a tampered or absent manifest makes the installers fail closed.
- Keep the manifest literal out of the host module's source (`test_no_per_command_hashing`); manifest checks live in the generator and installers only.
- Propagation recipe per the project instruction file (cp the module, rsync the package dirs excluding `__pycache__`, regenerate the manifest, sync-codex twice). Verify a clean tree afterwards.
- Windows matters here: the OS smoke matrix drives the real launcher and the installed layout, so a channel that forgets the package fails there rather than in the field.

##### Investigation targets
**Required** (read before coding):
- `plugins/flow-next/tests/test_tracker_distribution.py` - the integrity-test shape to mirror, including its runtime smoke
- `scripts/gen_tracker_manifest.py` - the generator to extend
- `scripts/install-codex.sh` package-presence guard block - the fail-closed pattern already written for the tracker package

##### Acceptance
- [ ] Manifest generated by the extended existing generator; no second mechanism introduced
- [ ] Package propagates to `.flow/bin/` and every install channel; integrity test asserts the distribution in the shape of the tracker package's
- [ ] Stale install missing the package → soft-fail naming the package and remedy; tampered or absent manifest → installers fail closed (both covered by tests)
- [ ] Manifest literal absent from the host module source (`test_no_per_command_hashing` green)
- [ ] OS smoke matrix green in CI, Windows included

### Task 3: Zero-behavior verification, docs, plan-sync, and the full gate (satisfies R4, R5; after task 2)

#### Description
Prove the extraction changed nothing observable, update the docs that describe module layout and propagation, run plan-sync for the anchor churn this change causes, and take the full gate. No version bump (batched release decision).

**Size:** S/M
**Files:** `plugins/flow-next/docs/flowctl.md` (layout + propagation recipe), `plugins/flow-next/docs/architecture.md` (review-bookkeeping pointer), `agent_docs/local-dev.md` (propagation + integrity recipe), root `CLAUDE.md` (final-gate propagation command), `CHANGELOG.md`
**Touches:** [plugins/flow-next/docs/**, agent_docs/local-dev.md, CLAUDE.md, CHANGELOG.md]

##### Approach
- **Zero-behavior evidence, not assertion:** diff the CLI surface deliberately - a representative set of subcommands' `--help` output, JSON shapes, and exit codes captured before and after on the same inputs. Record what was compared. The white-box suites must pass against the new import path WITHOUT being weakened; if any needed an edit, say exactly which and why in the summary (an easier test after a move is a regression, per G2).
- Docs: describe the new package in the layout tree, extend the propagation recipe, cross-link from the review-bookkeeping section. Remember the docs trees here are test-pinned and classified docs-only by the local gate classifier - run the full suite even though the tier says lint-only (the project instruction file states this).
- **Anchor churn:** this change shifts coordinates in every artifact that referenced the moved region. Run plan-sync after landing, and name the affected open specs in the change entry so the next reader does not read rotted anchors as a defect.
- CHANGELOG under `## Unreleased`, outcome-first: lead with what stops going wrong (a fix landing on one review path while its sibling stays wrong), then the mechanism. Explicitly state the bound - one subsystem, roughly a twentieth of the module, no startup claim, navigation payoff arrives with later extractions.
- Full gate: `python3 scripts/run_tests_parallel.py` with the exit code captured directly, plus `uvx ruff@0.16.0 check .`.

##### Acceptance
- [ ] Before/after CLI surface comparison recorded (subcommand help output, JSON shapes, exit codes); no diffs
- [ ] White-box lock/reservation/epoch/atomicity tests pass against the new import path with no weakening; any test edit justified explicitly in the summary
- [ ] Docs updated: layout tree, propagation recipe, review-bookkeeping cross-link, local-dev recipe, root instruction-file gate command
- [ ] plan-sync run after landing; affected open specs named in the change entry alongside the anchor-churn note
- [ ] `## Unreleased` CHANGELOG entry, outcome-first, stating the one-subsystem bound and making no startup claim; no version bump
- [ ] Full suite + ruff green with exit codes captured directly; OS smoke matrix green
