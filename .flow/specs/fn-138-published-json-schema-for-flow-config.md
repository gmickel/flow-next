---
id: fn-138-published-json-schema-for-flow-config
title: Published JSON Schema for flow config
tracker:
  id: "17d71170-3dd6-40db-b301-b08ee602622f"
  identifier: "FLOW-87"
  url: "https://linear.app/gmickel/issue/FLOW-87"
after: [fn-139-tracker-determinism-a-transport]
---
# Published JSON Schema for .flow/config.json

## Goal & Context
<!-- scope: business -->

`.flow/config.json` has grown a real surface (review.backend spec grammar, pipeline.qa, work.delegate, artifacts.html, tracker settings, ...) documented only in prose. T3 Code ships `t3.json` with a published JSON Schema so editors give completion, validation, and hover docs via `$schema` - the pattern costs little and makes the config self-teaching. This spec does the same for flow-next: a generated, published JSON Schema for `.flow/config.json`, kept honest by tests against the real config reader.

## Scope
<!-- scope: technical -->

- Schema source of truth: a deterministic generator (pure-stdlib python in flowctl/scripts) that emits draft 2020-12 JSON Schema for the full documented config surface (keys, types, enums like backend names, spec-grammar patterns like `backend[:model[:effort]]`, descriptions lifted from the docs) - hand-maintained descriptions in one structured table, never scattered.
- Schema shape contract (decided at spec level so review does not relitigate it): the root declares a `$schema` string property (a stamped config must validate against its own schema); `additionalProperties` is CLOSED at leaf namespaces the code fully owns and OPEN where keys are machine-written or evolve by ceremony (`tracker.resolved` is a permissive object with typed known leaves - `scopeResolvedAt` keyed by the four scopes, boolean `capabilities`, nullable `resolvedAt` - and NO per-provider `required`, because destination fields vary by tracker type); open maps (`models.roles.<role>.<backend>`, `labelMap`/`priorityMap`/`statusMap`) use `patternProperties`/typed `additionalProperties`, fixed nested families (`tracker.perEvent.*`) are enumerated from defaults. Schema `default` annotations MUST equal `get_default_config()` leaves, asserted by test.
- Publication: the schema ships in-repo (e.g. `plugins/flow-next/schema/flow-config.schema.json`) and is published at a stable URL via the docs site (flow-next.dev/schema/... - the docs-site half is the standing downstream-walk item, noted for the release walk, not implemented from this repo); setup writes `$schema` into scaffolded/refreshed config files pointing at the published URL (offline-tolerant: just a string).
- Honesty tests: every key the config READER consumes appears in the schema and vice versa (a drift test that walks the reader's accepted keys against the schema - additions fail the gate until the schema learns them); valid/invalid fixture configs validated in tests (stdlib-only structural validation is acceptable; no new dependency).
- Docs: flowctl.md config section links the schema; CHANGELOG Unreleased entry.

## Boundaries / non-goals

- No config format changes, no new keys, no migration.
- No runtime schema validation in flowctl beyond what exists (editors are the consumer; flowctl keeps its current tolerant reads).
- The docs-site upload/URL wiring happens in the downstream walk (maintainer property), not from this repo's tasks beyond emitting the file.

## Acceptance Criteria

- **R1:** The generator deterministically emits a draft 2020-12 schema covering the full documented config surface with descriptions; byte-stable across runs (committed artifact + regen test).
- **R2:** Drift test: reader-accepted keys and schema keys match in both directions; a new config key without a schema entry fails the suite.
- **R3:** Setup stamps `$schema` on configs it writes (scaffold + refresh paths) pointing at the stable URL; existing configs untouched unless refreshed.
- **R4:** Fixture validation tests (valid + invalid configs incl. the backend spec grammar pattern) pass stdlib-only; no new dependencies.
- **R5:** Docs + Unreleased CHANGELOG updated; the downstream-walk note lists the docs-site publication step.

## Cross-spec dependency (added 2026-07-26; SATISFIED 2026-07-31)

**Depended on [[fn-139-tracker-sync-determinism-flowctl-owns]] - landed** (3.5.2, republished 3.6.0), with fn-140/fn-141 completing the tracker facade batch and fn-146 (3.6.1) wiring `tracker.conflictTiebreak` into status policy. The `tracker.resolved` block (discovery-written destination + capability cache; atomic, lock-protected, partially-absent-by-design during migration) is settled and documented in flowctl.md § config alongside `tracker.conflictTiebreak`. The schema table must cover both from day one; the documented surface is now ~44 dotted keys (was ~39 at speccing), also including `models.roles.*` / `models.verifiedAt` / `models.verifiedWith` (fn-115), `land.cleanReviewCommentPattern` (fn-65.1), and `pilot.gateClasses` (fn-68). Authority split: **code is authoritative for keys, types, and defaults** (`get_default_config()` leaves plus the machine-written/validated-only allowlist); **docs supply descriptions** - flowctl.md § config for settings-table keys, and flowctl.md § flowctl tracker ("Resolve persisted runtime facts") for `tracker.resolved.*`, which is deliberately NOT in the settings table or the defaults. Known doc bug to fix alongside: flowctl.md documents `memory.enabled` and `planSync.enabled` defaults as false; code defaults are true. The .2 reader-walk guard keeps the inventory honest, not this paragraph.
