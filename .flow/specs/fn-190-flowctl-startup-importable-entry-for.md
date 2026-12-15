---
id: fn-190-flowctl-startup-importable-entry-for
title: "flowctl startup: importable entry for the main CLI path, one verdict-status site"
---
# fn-190-flowctl-startup-importable-entry-for flowctl startup: importable entry for the main CLI path, one verdict→status site

> **DEFERRED 2026-08-14 (Gordon) — nothing here is must-have.** Kept open, not
> ready. The launcher half is ~0.16s per call on a path nobody waits on, against
> an eight-site drift-guarded artifact graph plus the Windows twin; the
> verdict-map half is prophylactic (all three sites are byte-identical today, so
> there is no live bug). Pick it up when one of these becomes true: something
> else has to edit that region anyway and the dedup can ride along free; the
> per-call cost starts showing up in a real complaint rather than a benchmark; or
> a compiled-binary port gets considered, at which point the launcher half is
> moot and this spec should be re-read before anything is built.
> Validated spike (reference implementation, not for merge): branch
> `spike/fn-190-importable-entry`.

## Goal & Context
<!-- scope: business -->

Every flowctl invocation pays a fixed tax before it does any work, and the pipeline invokes flowctl constantly — per worker task, per pilot tick, per gate probe, and hundreds of times inside the unit suite. Measured on this machine class 2026-08-13 against current main: running flowctl as a script costs **249ms**, importing the same module from cached bytecode costs **109ms**, and a bare interpreter is **16ms**. The gap is not imports (those total ~25ms); it is CPython re-parsing and re-compiling ~51.7k lines on every single call, because a file run as `python3 file.py` is never bytecode-cached — only imported modules get `__pycache__`.

**Size the win honestly, because it is small.** The saving is fixed at roughly 0.16s per call. An agent run making hundreds of flowctl calls recovers tens of seconds against a multi-hour run — immaterial. An interactive command is 0.16s faster — imperceptible. A pre-implementation spike also measured what it does NOT buy: routing spawn-heavy unit-test files through the entry made those files 35% faster, and moved full-suite wall not at all (573.96s before, 598.59s after, on a tree whose own run-to-run variance is +-5%). The wall-setting test files are slow for unrelated reasons.

So this is a **hygiene and cost** change on a hot path, not a speed feature: the mechanism is correct, the behavior is byte-identical, and the tax simply stops being paid. No agent-speed, gate-speed, or end-to-end claim belongs in this spec, its tasks, or its changelog entry. It ships alongside the verdict-map cleanup because both edit the same module; neither alone would justify a release.

Riding along is a small correctness-shaped cleanup in the same file: the verdict→status mapping exists at three Python sites today. All three are currently byte-identical, which is exactly when consolidation is free — it is a deletion, not a new abstraction, and it removes the drift class that cost review rounds when a fix landed on one site and missed a sibling.

## Architecture & Data Models
<!-- scope: technical -->

**Three entry shapes, one added.** The bundled wrapper already selects between two entries: the main CLI entry, and a manifest-authenticated static-help fast path used for bare `usage` / `--help`. This spec adds a third: a thin entry module that

1. contains `sys.path` to its own directory only — never the working directory, never the consumer's repo, so no consumer module can shadow a flowctl import;
2. imports the flowctl module, which is what makes CPython write and reuse its bytecode cache;
3. normalizes `argv[0]` to the flowctl module's own path, so `argparse` derives an unchanged program name;
4. calls the module's `main()` and lets `SystemExit` propagate untouched.

**The authenticated fast path is untouched.** Its deliberate in-memory-exec, never-read-a-pyc design exists because a runtime-written pyc can validate a source hash without proving the executable payload came from that source. That rationale is scoped to the authenticated path — the main CLI path never made a hash-authentication claim; it simply runs the source. After this change it relies on CPython's standard pyc invalidation (source mtime and size embedded in the pyc header), the same trust model every imported module in this repository already uses, including the tracker package.

**The launcher is an artifact graph, not a file.** Launcher text exists on disk in several distribution copies AND as constants embedded in the flowctl module, because `init` restamps launchers from those constants — so a stale constant silently reverts a shipped launcher on the consumer's next init. Any change to the invocation shape updates the whole graph in one change, and the new entry must ride every channel that carries the flowctl module today. The parity tests define the graph; treat them as the inventory, not as an afterthought.

**One mapping site.** The canonical helper already exists; the two inline duplicates route through it and are deleted. Two non-Python analogues stay deliberately independent and get documented at that single site: a generated harness script's inverse status→verdict mapping (different language, different direction) and a hook's verdict validation enum (a hook must not import CLI internals).

## API Contracts
<!-- scope: technical -->

The CLI surface is byte-identical before and after. Specifically, for the same argv:

- same program name in usage and error text;
- same stdout, same stderr, same exit code — including argparse's own error path and every documented non-zero code;
- same JSON shapes and same marker strings;
- `main()` takes no arguments and communicates exclusively through `SystemExit`.

Entry-shape contract for the wrapper: an entry is a file path the wrapper `exec`s with the resolved interpreter, receiving the original argv tail unchanged.

## Edge Cases & Constraints
<!-- scope: technical -->

- **Unwritable or read-only install directory:** CPython silently skips the pyc write. flowctl works exactly as today, just without the speedup. No error surface, no warning — degradation is the correct behavior, not a condition to report.
- **Stale bytecode:** CPython's own source mtime/size invalidation handles it. No hash, no manifest, no custom staleness logic on this path.
- **Module shadowing:** `sys.path` gains the entry's own directory and nothing else.
- **Windows:** the `.cmd` twin changes in lockstep. Interpreter-probe semantics are unchanged, including skipping the Store alias stub and rejecting too-old interpreters with an actionable message.
- **Committed dogfood copy:** importing writes a `__pycache__` directory beside a tracked copy. It must be ignored, and a warm run must leave the working tree clean — a dirty tree here would silently defeat the green-receipt cleanliness probe.
- **Partially upgraded install:** a channel that shipped without the new entry must fail with a message naming the missing entry and the remedy, never a traceback.
- **Verdict-map unification is conditional:** the three sites must be verified equivalent *including* unknown-verdict fallback semantics before any deletion. Divergence is a finding to surface, not something to unify — unifying divergent behavior would be a behavior change wearing a refactor's clothes.
- **Frozen prompt text:** no embedded prompt constant moves; the prompt-pin hashes stay identical.
- Standing criteria in `.flow/criteria.md` apply as written and are not restated here.

## Acceptance Criteria
<!-- scope: both -->

- **R1:** The main CLI path executes from cached bytecode, and warm per-invocation startup drops by **at least 0.12s** on the same machine class, measured at BOTH boundaries — direct module invocation and through the bundled wrapper — with method and before/after numbers recorded in the task summary and the PR. The **saving is the contract; the ratio is reported, never gated** (a pre-implementation spike measured 1.4x-3.3x for the same fixed saving, because the ratio only reflects how much real work the command does around it). Errors: unwritable directory → pyc write skipped, command succeeds unaccelerated; stale pyc → standard CPython invalidation; a distribution channel missing the entry → wrapper falls back to the source script (today's behavior, no speedup), and an orphaned entry with no source beside it exits non-zero with a message naming the expected path and remedy, never a traceback.
- **R2:** The CLI surface is unchanged. For at least a non-root subcommand's `--help` and a deliberate argparse error, stdout, stderr, and exit code are identical to invoking the module directly, program name included; JSON shapes and marker strings are untouched. Errors: no error surface beyond R1.
- **R3:** The manifest-authenticated static-help path keeps its in-memory-exec design, and the recorded bytecode-cache rejection is **rewritten** (not appended to) so it scopes that rationale to the authenticated path and states the main path's standard-invalidation trust model. Errors: no error surface.
- **R4:** The launcher artifact graph stays coherent: on-disk launcher copies remain byte-identical to the embedded constants, `init` restamping reproduces the shipped launcher, every distribution channel that carries the flowctl module also carries the new entry, and an installed-layout smoke invokes a **non-static** subcommand through the wrapper (proving the entry actually shipped, which bare `usage` cannot prove because it takes the authenticated path). Errors: stale embedded constant → restamp reverts the launcher, caught by the launcher parity tests rather than in the field.
- **R5:** Exactly one Python verdict→status mapping site remains; the former inline duplicates route through it; the harness-script inverse mapping and the hook validation enum are documented at that site as deliberate independents with their reason. Errors: any pre-unification divergence in fallback semantics is surfaced for decision and left unmerged.
- **R6:** New `__pycache__` locations are git-ignored and a warm run leaves the working tree clean; full suite, lint, and the OS smoke matrix are green; prompt-pin hashes unchanged. Errors: no error surface beyond the gate itself.

## Boundaries
<!-- scope: business -->

- No package extraction and no module reorganization — that is its own spec, sequenced after this one.
- No language port. The measured alternative (a compiled single binary) is a distribution and release-pipeline decision, not a refactor; recorded in Decision Context, deliberately not scoped here.
- No change to the authenticated fast path's trust model, and no removal of the interpreter probe.
- No new config keys, no new subcommands, no changes to gate classification or any other taxonomy.
- No agent-speed or end-to-end wall-clock claim anywhere in the change, the CHANGELOG, or the docs — the measured claim is per-invocation startup and its effect on the local gate.
- **The wrapper's own floor is out of scope.** Measured 2026-08-13: shell spawn ~60ms plus the interpreter probe ~33ms ≈ 93ms, which after this change is roughly a third of a warm read-only call. Recorded because it bounds the achievable ratio and explains why the contract is an absolute saving; not addressed here, and the probe is not weakened to chase it (it exists so a Store alias stub or a too-old interpreter fails with a real message).

## Decision Context
<!-- scope: both -->

This spec is the low-risk half of an earlier combined spec, split 2026-08-13 so the measured startup win can land without waiting on a package extraction whose justification is different (parity and navigation) and whose risk is higher. Its research — the artifact graph, the authenticated-path scoping, the program-name parity trap — survives the split and is carried in the task files.

**Why an entry file rather than an inline interpreter one-liner in each launcher:** one quoting-safe implementation instead of two, and a single place to normalize the program name. The one-liner shape also reports its program name as the interpreter flag, which is a frozen-surface diff.

**Why not fix this by making the file smaller:** the compile cost is paid per invocation on whatever the entry script contains, so extracting a subsystem does not reduce it — an extraction of roughly a twentieth of the file would leave the tax essentially intact. Modularity and startup are independent problems with independent fixes.

**Why not port to a compiled binary now:** measured 2026-08-13, a compiled single-file build of the same shape starts in ~14ms and would delete the interpreter probe entirely, but each platform artifact is 62-94MB (23-36MB compressed) with size set by the embedded runtime rather than by our code. That means release-asset distribution plus a per-release build, sign, and publish pipeline, and — because a fresh implementation cannot inherit the white-box half of the current suite — a differential-testing harness before "no behavior change" would mean anything. Worth revisiting only as a deliberate product decision about install story, not as an implementation detail of this spec.

**Pre-implementation spike, 2026-08-13 (main @ 9e111db4) — this spec's numbers are measured, not projected.** A throwaway worktree built the entry and routed the shell wrappers through it. Results: a differential parity sweep over 63 cases (root, all 52 subcommand `--help`, and 9 error/runtime paths) came back byte-identical on stdout, stderr, and exit code; the full suite stayed green at 4,527 tests with the wrapper live; stale-pyc invalidation behaved correctly after touching the source; an orphaned entry with no source beside it exited 1 with an actionable message and no traceback. Timings — direct invocation 0.510s → 0.247s on a write command and 0.217s → 0.067s on `--help`; through the wrapper 0.434s → 0.266s on a read-only JSON command; one representative test dropped 1.586s → 0.922s once it resolved flowctl through the entry.

Two things the spike changed in this spec, and the reason it was worth running instead of a review: **the original ">=2x" acceptance gate was unachievable through the wrapper** (the fixed ~0.16s saving is diluted by the wrapper's own ~93ms floor and by whatever real work the command does), so R1 now contracts on the absolute saving; and **the suite would not have collected the win at all** without R7, because tests resolve flowctl through their own per-file constant rather than through the wrapper. A plan review reading the same design would have had no way to notice either.

**Why the verdict-map cleanup rides along:** it edits the same file as the launcher constants, so pairing them avoids two serialized passes over one file; and its precondition (all three sites byte-identical) is satisfied today, which is not guaranteed to stay true.

## Remaining work

Folded in verbatim from Classic's unfinished tasks (`.flow/tasks/fn-190-flowctl-startup-importable-entry-for.<n>.md`) during the port to Flow-Next One; Classic's empty placeholder sections are left out and headings are demoted.

### Task 1: One verdict→status site: route the two inline duplicates through the canonical helper (satisfies R5)

#### Description
Delete the two duplicated inline verdict→status dicts and route both call sites through the canonical helper that already exists. Deletion and rerouting only - no new abstraction, no signature change. Ordered FIRST because it edits the same module the launcher task edits, and serializing the two avoids a same-file conflict.

**Size:** S
**Files:** `plugins/flow-next/scripts/flowctl.py`; `.flow/bin/flowctl.py` (propagated copy)
**Touches:** [plugins/flow-next/scripts/flowctl.py, .flow/bin/flowctl.py, plugins/flow-next/scripts/flowctl_tracker/MANIFEST.json, .flow/bin/flowctl_tracker/MANIFEST.json]

##### Approach
- Coordinates below were re-derived 2026-08-13 on main @ 9e111db4 and WILL drift - re-grep `_REVIEW_VERDICT_STATUS` and `"MAJOR_RETHINK": "needs_work"` before editing (expect exactly 3 hits for the latter).
- FIRST, verify equivalence including unknown-verdict fallback semantics across all three sites: canonical `_REVIEW_VERDICT_STATUS` + `_review_status_from_verdict` (~:10485-10495), the inline dict inside `_record_review_attempt_locked` (def at ~:10858, dict at ~:11287), and the inline dict inside `_self_write_review_status` (def at ~:41829, dict at ~:41843). As of 2026-08-13 all three are byte-identical with the same `.get()`-returns-None fallback - confirm that still holds and record the check in the task summary. Any divergence: STOP and surface it (R5's error clause), do not unify.
- Delete the two inline dicts, call the helper instead. Then grep exhaustively for remaining SHIP/NEEDS_WORK/MAJOR_RETHINK/NEEDS_HUMAN → status literals to prove none survive.
- At the single site, add a short comment naming the two deliberate independents and why they are NOT consumers: the generated harness template's inverse status→VERDICT bash mapping (`skills/flow-next-ralph-init/templates/ralph.sh`, ~:1278) and its verdict-set validation enum (~:944) - a bash hook must not import CLI internals, and the direction is inverted.
- Leave `_REVIEW_REPLAY_PRECEDENCE` alone: adjacent, not a mapping site, and its ordering comment is load-bearing.
- Propagate per the project instruction file: `cp plugins/flow-next/scripts/flowctl.py .flow/bin/flowctl.py`, then `python3 scripts/gen_tracker_manifest.py` (the manifest hashes flowctl.py), then `./scripts/sync-codex.sh` twice.

##### Investigation targets
**Required** (read before coding):
- `plugins/flow-next/scripts/flowctl.py` around `_REVIEW_VERDICT_STATUS` - canonical helper + docstring
- the two inline-dict bodies inside `_record_review_attempt_locked` and `_self_write_review_status` - the fallback semantics to compare

**Optional** (reference as needed):
- `plugins/flow-next/skills/flow-next-ralph-init/templates/ralph.sh` - the inverse bash mapping (do NOT touch)

##### Key context
- Test production `cmd_*` paths, not parallel reconstructions of the mapping.
- Zero behavior change; this is frozen-CLI-surface territory.

##### Acceptance
- [ ] Exactly one Python verdict→status mapping site remains; both inline duplicates deleted and routed through the helper (grep for the mapping literal returns 1 hit)
- [ ] Equivalence check recorded in the task summary (all three dicts identical incl. fallback), or divergence surfaced and left unmerged
- [ ] Comment at the single site names the harness inverse mapping and the hook enum as deliberate independents, with the reason
- [ ] Focused suites green: `cd plugins/flow-next/tests && python3 -m unittest test_review_convergence_cap test_review_convergence_journal test_review_receipt_schema test_flowctl_surface -q`
- [ ] Propagation done (cp flowctl.py, gen_tracker_manifest.py, sync-codex.sh x2) and the tree is clean afterwards

### Task 2: Importable entry for the main CLI path + the whole launcher artifact graph (satisfies R1, R2, R3, R4; after task 1)

#### Description
Make the main CLI path import flowctl as a module so CPython's bytecode cache applies, keeping the CLI surface byte-identical and the authenticated static-help path untouched. The launcher is a drift-guarded artifact GRAPH plus embedded constants that `init` restamps - update every site in this one change or a consumer's next `init` silently reverts it.

**Size:** M
**Files:** NEW thin entry beside the module (implementer names it, e.g. `plugins/flow-next/scripts/flowctl_entry.py`); `plugins/flow-next/scripts/flowctl` and `flowctl.cmd`; `plugins/flow-next/bin/flowctl`; embedded `LAUNCHER_SH`/`LAUNCHER_CMD` constants in `plugins/flow-next/scripts/flowctl.py` (~:19847-19960, behind a DRIFT GUARD comment); `.flow/bin/flowctl`; `scripts/install-codex.sh` (copy block ~:250-260); `plugins/flow-next/skills/flow-next-setup/workflow.md` copy steps; ralph-init launcher copies; staged-layout smoke fixtures; `.gitignore`; `plugins/flow-next/docs/flowctl.md`
**Touches:** [plugins/flow-next/scripts/**, plugins/flow-next/bin/flowctl, plugins/flow-next/skills/flow-next-setup/workflow.md, plugins/flow-next/skills/flow-next-ralph-init/**, plugins/flow-next/docs/flowctl.md, plugins/flow-next/tests/**, scripts/install-codex.sh, .flow/bin/**, .gitignore]

##### Approach
**A validated spike exists: worktree `/tmp/fn190-spike`, branch `spike/fn-190-importable-entry` (built on main @ 9e111db4, 2026-08-13).** It contains a working entry, the four bash launcher copies routed through it, a green full suite, and a 63-case parity sweep harness. Read it first: it is the reference implementation for the mechanism, and it is deliberately INCOMPLETE — missing the `.cmd` twin, install-codex/setup/ralph-init channels, smoke fixtures, `.gitignore`, and the docs rewrite. Do not merge it; reproduce it properly.

Findings from that spike that are now requirements:
- **The wrapper must FALL BACK, not fail:** prefer the entry when the file exists beside the source, else use the source script. A stale install then behaves exactly as today (no speedup, no error), and the orphan case is covered by the entry's own message. This is simpler and safer than making the wrapper detect a broken install.
- **Editing the embedded launcher constants breaks the distribution manifest** (it hashes the module), so `test_startup_bootstrap`'s manifest-source-sha assertion fails until `python3 scripts/gen_tracker_manifest.py` runs. Propagation for THIS task is: copy the module AND the new entry into `.flow/bin/`, regenerate the manifest, then `./scripts/sync-codex.sh` twice.
- **Parity is mechanically checkable across the whole surface** — enumerate subcommands from root `--help`, run each `--help` plus a set of error/runtime paths through both entries, diff stdout/stderr/exit code. The spike's sweep found zero diffs over 63 cases; reproduce it as a test rather than a one-off script.

- Entry does exactly four things (spec's Architecture section is the contract): contain `sys.path` to its own directory ONLY, import the flowctl module, set `sys.argv[0]` to the sibling module path BEFORE dispatch, call `main()` and let `SystemExit` propagate. `main()` is at ~:48695 and the `__main__` guard at ~:51691 - re-grep.
- **argv[0] is a frozen-surface trap:** argparse derives `prog` from `sys.argv[0]`, so a naive entry yields `usage: flowctl_entry.py ...` and an inline `python3 -c` yields `usage: -c ...`. The authenticated bootstrap already performs exactly this normalization (`flowctl_bootstrap.py` ~:174) - copy that behavior. Add tests asserting stdout/stderr/exit-code parity against direct module invocation for (a) a NON-root subcommand's `--help` and (b) a deliberate argparse error.
- **Enumerate the artifact graph mechanically before editing:** `grep -rln 'FLOWCTL_ENTRY\|flowctl_bootstrap' .` plus the assertions inside `test_bin_launcher_parity.py` and `test_init_stamp_launchers.py` - those tests DEFINE the graph. The on-disk launchers must stay byte-identical to `LAUNCHER_SH`/`LAUNCHER_CMD`; LAUNCHER_CMD is stored LF and written CRLF.
- **The new entry must ride every channel that carries flowctl.py today** (setup workflow, install-codex.sh, ralph-init, `.flow/bin/`). With the fallback above, a channel that forgets it degrades to today's speed rather than breaking - which is safe but SILENT, so the installed-layout smoke has to assert the entry actually shipped (measure or assert the resolved entry, not just a zero exit). The entry's own missing-source message covers only the orphan case (entry present, module absent).
- Do NOT touch `flowctl_bootstrap.py`'s in-memory exec (~:110) or the launcher's static-help dispatch: bare `usage`/`--help` keep the authenticated path. That is also why the smoke must invoke a NON-static subcommand - `usage` would pass even if the entry never shipped.
- fn-77 contract: launchers stay bash/.cmd and may gain lines; NEVER overwrite `.flow/bin/flowctl` with Python source. The interpreter probe (PYTHON_BIN → py -3 → python3 → python, 3.11+ functional check, Store-stub rejection) stays exactly as-is.
- `.gitignore`: cover the new `__pycache__` locations, including one beside the COMMITTED `.flow/bin/` copy; verify `git status` is clean after a warm run (a dirty tree there would defeat the green-receipt cleanliness probe).
- Rewrite (do not append to) the bytecode-rejection paragraph in `docs/flowctl.md` (~:125). Today it reads as if no CLI path may ever use a pyc; it must scope that to the manifest-AUTHENTICATED static-help path and state the main path's standard source-mtime/size invalidation trust model.
- Measure R1 at BOTH boundaries on the pre-change tree and after, warm loop, median of >=6: direct module invocation and through the wrapper. Spike reference numbers (same machine class): direct 0.510s -> 0.247s (`memory add`), 0.217s -> 0.067s (`--help`); wrapper 0.434s -> 0.266s (`show --json`), 0.545s -> 0.385s (`status`).
- **EARLY PROOF POINT (restated after the spike):** the gate is the ABSOLUTE saving, >=0.12s per call. Do NOT gate on a ratio - through the wrapper the ratio lands 1.4x-1.6x because the wrapper's own floor (shell spawn ~60ms + interpreter probe ~33ms) and the command's real work dilute a fixed saving. If the absolute saving comes in under 0.12s, STOP and report.

##### Investigation targets
**Required** (read before coding):
- `plugins/flow-next/bin/flowctl` (49 lines) - the wrapper, its FLOWCTL_ENTRY selection, and the static-help dispatch
- `plugins/flow-next/scripts/flowctl.py` at the LAUNCHER_SH/LAUNCHER_CMD drift-guard block - restamp source of truth
- `plugins/flow-next/tests/test_bin_launcher_parity.py`, `test_init_stamp_launchers.py` - they define the graph the change must keep coherent
- `plugins/flow-next/scripts/flowctl_bootstrap.py` - the deliberate no-cache exec and the argv[0] normalization to copy (do NOT change its design)
- `plugins/flow-next/docs/flowctl.md` bytecode-rejection paragraph - the rewrite target

**Optional** (reference as needed):
- `scripts/install-codex.sh` copy block - one channel that must learn the entry
- `plugins/flow-next/skills/flow-next-setup/workflow.md` copy steps - another channel

##### Key context
- `test_tracker_distribution`'s runtime smoke drives the real launcher including `.cmd` on Windows CI - the OS matrix is the honest gate for this task.
- Read-only install dirs get no pyc and must keep working unaccelerated: that is correct behavior, not a warning surface.

##### Acceptance
- [ ] Warm per-invocation saving >=0.12s, measured at BOTH boundaries (direct + through the wrapper), method and numbers in the task summary and PR; ratios reported, not gated
- [ ] Parity tests assert identical stdout/stderr/exit code vs direct module invocation for a non-root subcommand `--help` and an argparse error, program name included
- [ ] Entry contains sys.path to its own directory only; `SystemExit` propagation unchanged
- [ ] Full artifact graph updated in this change and enumerated in the summary: both scripts/ launchers, embedded LAUNCHER_SH/LAUNCHER_CMD, bin/flowctl, .flow/bin/flowctl, install-codex.sh, setup workflow, ralph-init copies, smoke fixtures
- [ ] `init` restamping reproduces the shipped launchers (test_init_stamp_launchers green); `.flow/bin/flowctl` is still bash (fn-77)
- [ ] Installed-layout smoke invokes a NON-static subcommand through the wrapper and succeeds; a stale install missing the entry falls back to the source script silently; an orphaned entry with no source beside it exits non-zero naming the expected path, never a traceback
- [ ] Manifest regenerated after touching the embedded launcher constants (`gen_tracker_manifest.py`), entry copied into `.flow/bin/`, sync-codex run twice; `test_startup_bootstrap` green
- [ ] Differential parity test covers the whole subcommand surface (every subcommand's `--help` plus error/runtime paths), asserting identical stdout/stderr/exit code between entry and direct invocation
- [ ] `flowctl_bootstrap.py` and the static-help dispatch untouched; docs bytecode paragraph REWRITTEN to scope the rejection to the authenticated path
- [ ] `.gitignore` covers the new `__pycache__` locations; `git status` clean after a warm run
- [ ] Focused suites green: `cd plugins/flow-next/tests && python3 -m unittest test_bin_launcher_parity test_init_stamp_launchers test_startup_bootstrap test_tracker_distribution test_flowctl_surface -q`

### Task 3: Measurement record, CHANGELOG entry, and the full gate (satisfies R6; after task 2, 4)

#### Description
Close the change out: the recorded measurement, the outcome-first CHANGELOG entry under `## Unreleased`, and the full gate including the OS smoke matrix. No version bump (batched release decision per the project instruction file).

**Size:** S
**Files:** `CHANGELOG.md`; `plugins/flow-next/docs/flowctl.md` (only if task .2 left a gap); task summaries
**Touches:** [CHANGELOG.md]

##### Approach
- CHANGELOG entry under `## Unreleased`, in the register documented in `agent_docs/releasing.md`. Lead with the hygiene outcome - a hot path stops recompiling ~51.7k lines on every call - then the mechanism, then the numbers. **Do NOT claim faster runs, a faster gate, or faster anything the spike disproved:** measured, full-suite wall did not move and an agent run recovers tens of seconds against multi-hour wall. The honest sentence is that the cost stops being paid, not that anything a user waits on got quicker.
- Include the deliberate non-gain: read-only install dirs stay at today's speed by design.
- Verify prompt-pin hashes are unchanged (`test_prompt_text_pinned`) - nothing in this spec should move an embedded prompt constant, so an unchanged hash is the proof, not a formality.
- Full gate: `python3 scripts/run_tests_parallel.py` (capture the exit code directly, never via a pipe) plus `uvx ruff@0.16.0 check .`. Confirm the tree is clean after a warm run so no `__pycache__` leaks into the commit.

##### Acceptance
- [ ] `## Unreleased` CHANGELOG entry present, outcome-first, with the startup numbers and the explicit no-end-to-end-claim bound; no version bump
- [ ] `test_prompt_text_pinned` green with unchanged hashes
- [ ] Full suite + ruff green, exit codes captured directly; OS smoke matrix green in CI
- [ ] Working tree clean after a warm flowctl run (no untracked `__pycache__`)

### Task 4: Route the unit suite's flowctl invocations through the entry (satisfies R7; after task 2) — cut before implementation (see its Done summary)

#### Description
Point the unit suite's flowctl invocations at the entry so the local gate actually collects the saving. Measured on the spike: a representative memory test went 1.586s -> 0.922s (-42%) purely by resolving flowctl through the entry. Without this task the wrapper is faster but the suite is not, because tests spawn the module directly through their own per-file constant.

**Size:** S/M (mechanical, but wide: ~74 files define the constant)
**Files:** `plugins/flow-next/tests/*.py` (the per-file `FLOWCTL_PY` constants); a shared helper if one is warranted
**Touches:** [plugins/flow-next/tests/**]

##### Approach
- The constant appears in ~74 test files as `FLOWCTL_PY = HERE.parent.parent / "scripts" / "flowctl.py"` (re-grep for the exact spelling; some files differ). Prefer introducing ONE shared resolver the tests import over 74 independent edits - fewer places for the next change to miss - but do not restructure the test tree to get it.
- **Deliberate exceptions, keep pointing at the source script and say so in a comment:** tests that assert on the bootstrap/static-help path, launcher parity, init restamping, or the manifest source hash. Those exist to cover the direct-invocation contract; routing them through the entry would test the wrong thing.
- Measure before/after wall for the two spawn-heaviest files (~181 and ~168 flowctl spawns for 69 and 53 tests) and for the whole suite via the parallel entrypoint. Report the suite number honestly: wall is set by the slowest file at 14 jobs, so the total moves less than the per-file numbers suggest.
- Do not weaken or reshape any assertion. This task changes how tests reach the CLI, never what they assert (G2).

##### Investigation targets
**Required** (read before coding):
- `plugins/flow-next/tests/test_memory_core.py` - the constant's canonical spelling and how helpers consume it
- `plugins/flow-next/tests/test_startup_bootstrap.py`, `test_bin_launcher_parity.py`, `test_init_stamp_launchers.py` - the deliberate exceptions

##### Key context
- A test that gets FASTER but also gets EASIER has been broken, not optimized - the assertion set must be identical before and after.

#### Acceptance
- [ ] Suite invocations resolve flowctl through the entry (shared resolver preferred over per-file edits); assertion set unchanged
- [ ] Bootstrap / launcher-parity / init-restamp / manifest-hash tests still invoke the source script directly, each with a comment saying why
- [ ] Before/after wall recorded for the two spawn-heaviest test files and for the full parallel suite; the suite number reported with the slowest-file bound stated
- [ ] Full suite green (`python3 scripts/run_tests_parallel.py`, exit code captured directly) + `uvx ruff@0.16.0 check .`

#### Done summary
CUT before implementation, 2026-08-13 — measured to do nothing at the level it claimed.

This task existed to make the unit suite collect the startup saving. A spike applied the correct transform (spawn sites only; the same per-file constant also feeds `spec_from_file_location` module loads, so a blind switch broke 1,534 tests): the two spawn-heaviest files dropped 35% (75.7s->48.0s, 74.3->48.2s, both green), but FULL-SUITE WALL DID NOT MOVE — 573.96s before, 598.59s after, against +-5% run-to-run variance on the same tree. Only 18 of 193 files matched the reroute, spawn sites are spelled many ways, and the wall-setting files (one is 354s for 29 tests) have 1-2 spawn shapes and are slow for reasons unrelated to flowctl startup.

Not implemented. If focused-suite latency ever matters on its own, the transform is known-good and narrow: add a spawn-only constant beside the import constant and reroute `[sys.executable, str(FLOWCTL_PY)` argv construction only. The real suite lever is whatever costs the chart tests ~12s per test - a different investigation.
