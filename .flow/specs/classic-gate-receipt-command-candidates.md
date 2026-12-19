---
id: classic-gate-receipt-command-candidates
title: Filter gate receipts by command before the bounded walk
---

## Goal

GitHub [issue #685](https://github.com/gmickel/flow-next/issues/685) reports that Flow-Next Classic can rerun a passing full verification command when newer receipts for different commands share its gate ID. The ancestor walk ranks and caps receipts before the shared validator checks the requested command fingerprint. Receipts for other commands can therefore occupy all eight candidate slots even while a recent applicable receipt remains available.

Keep an applicable green receipt discoverable while retaining the existing bound on Git eligibility checks and every receipt freshness and candidate-integrity check.

## Acceptance Criteria

- **R1:** When the exact-HEAD receipt is absent, the ancestor walk filters candidates to the requested gate ID and exact command fingerprint before applying the eight-candidate Git-check bound. In a disposable Git repository, a fresh receipt for command A remains honored after at least eight newer receipts for different commands under the same gate ID and bookkeeping-only commits. `gate check` exits 0 and identifies the honored receipt.
- **R2:** The candidate bound still limits Git ancestry and path checks to the eight newest command-matching candidates, ranked by timestamp descending with filename as the deterministic tie-breaker. Focused tests cover the bound and ordering.
- **R3:** Reuse still passes through the existing receipt validator and candidate checks. Expired, future-dated, malformed, mismatched, or non-ancestor receipts remain ineligible. A tracked product change or execution-affecting `.flow/config.json` change between the receipt and HEAD still makes `gate check` exit 1.
- **R4:** Focused regression tests exercise `flowctl gate receipt` and `flowctl gate check` against disposable Git repositories, count verification executions for the reproduction, and retain relevant existing gate-receipt coverage. The focused suite, full repository tests, and Ruff pass.
- **R5:** Update the canonical gate-check documentation in `plugins/flow-next/docs/flowctl.md` to describe filtering by command fingerprint before the bounded ancestor walk, and regenerate its Codex mirror at `plugins/flow-next/codex/docs/flow-next/flowctl.md`. The mirror check passes.

## Boundaries

- Do not change plan, implementation, or completion review validity, routing, reservations, or round accounting.
- Do not change the receipt schema, expiration, worktree rules, ignored-path rules, or the meaning of a green receipt.
- Do not add a general receipt cache or exempt files based on names or locations.

## Decision Context

The baseline reproduction uses a passing command recorded at one commit, followed by bookkeeping-only commits with eight newer receipts for distinct command variants using the same gate ID. The command's receipt is initially honored, then the unchanged Classic CLI returns exit 1 with `no honorable receipt for HEAD`. Re-running the command increments the fixture's execution count. Filtering by the already-required command fingerprint before the bounded Git checks addresses this miss while leaving the shared validator authoritative.

The existing `test_walk_evaluates_only_eight_newest_candidates` originally used newer receipts for different commands, which encoded the regression case rather than the Git-check bound. It now uses same-command receipts on non-ancestor commits so the cap remains covered independently of command filtering.

The receipt certifies one exact gate and command. Reusing its verification result does not establish any review verdict or change review applicability.

## Quick Commands

```bash
python3 -m unittest discover -s plugins/flow-next/tests -p 'test_gate_receipt.py' -q
python3 scripts/run_tests_parallel.py
uvx ruff@0.16.0 check .
./scripts/sync-codex.sh --check
```

## Digest

Filter the ancestor candidate set by the requested command before applying its existing eight-candidate Git-check bound. **R1–R5** cover receipt reuse, bounded checks, fail-closed validation, CLI regression evidence, and documentation parity. No open questions.
