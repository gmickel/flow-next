# Port

Convert a repository from Flow-Next Classic to Flow as one reviewable change on its own branch. One plugin per repo; specs stay under `.flow/specs/`. Never touch uncommitted files, and delete nothing without the person's yes.

## Specs and open work

For each spec under `.flow/specs/`, copy identity fields from its JSON twin (`id`, `title`, where present `tracker` with `id`, `identifier`, and `url`, and a non-empty `depends_on_epics` as `after`) into YAML frontmatter at the top of the markdown file, leaving the body unchanged. The JSON twin is then no longer needed. Classic keeps open specs beside finished ones. Using each twin's status, move the open specs with `git mv` and no content change: those Classic marked ready to `.flow/specs/open/`, the rest to `.flow/specs/parked/`. Before moving them, show the open specs Classic did not mark ready—newest first, noting any that other open specs wait on—and ask once which are about to be built; move those to `open/` too. Recency and being waited on only order the question and never place a spec in `open/` without the person's answer. Unattended, or with no answer, park them, and say in the report that a parked spec is built only when named or moved to `open/`. Leave finished specs where they are, say which spec went where, and report every file in the repository that cites a moved path.

Check `.flow/tasks/` for unfinished tasks on open specs and move what remains into the spec in the person's words so open work is not silently lost.

## Config, leftovers, and instructions

Keep the `.flow/config.json` keys Flow reads: `tracker.type`, `tracker.readyState`, `tracker.perTracker`, `tracker.resolved`, `tracker.transport`, and `tracker.conflictTiebreak`. Linked issues keep working because `edge` still reads and writes Classic's markers.

List every remaining Classic artefact with what it was for—`.flow/tasks/`, `.flow/memory/`, `.flow/review-receipts/`, `.flow/artifacts/`, `.flow/meta.json`, `.flow/.flow_version`, unused `.flow/config.json` keys, spec JSON twins, and runtime state—and delete only what the person approves; leave `.flow/memory/` when anything in the repository still reads it.

In `CLAUDE.md` / `AGENTS.md`, replace Classic's block with the sentence from `prime.md`: `Use the Flow skill for development work in this repository.`
