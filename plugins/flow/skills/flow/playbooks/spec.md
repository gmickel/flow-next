# Spec

## Writing

A spec's id is its title as a short slug—prefixed with the tracker key when from an issue, never a number—and its file is `<id>.md`. Before writing, check existing specs across branches and every spec folder in one git command and read any matches. Use each id once; on a clash, add a distinguishing word.

Finished specs—and specs shipping in the same PR as their work—go straight in `.flow/specs/` so nothing moves. Put a spec in `.flow/specs/open/` only when it lands on the default branch before its work is done (a spec-only PR, backlog, or goal parent). Kept-but-unstarted specs (ideas, undecided drafts) go in `.flow/specs/parked/`, where nothing picks them up or asks about them; a parked spec may be just a title and a paragraph. Only a person, or an attended session they ask, queues one by moving it to `open/` with `git mv` and the same id; parking a linked spec also moves its tracker issue out of ready. Read a spec's folder from the default branch, never a feature branch, and refer to specs by id, not path.

A spec may wait on others with a frontmatter `after` line; read `waiting.md` before writing one or starting a spec with one. A spec changes one repository; work across several is separate specs ordered with `after`, under a goal when they belong together. When a spec's work is in another repository than the one holding it, one frontmatter line says where: `repo: <owner/name>`, one value in the form the forge writes it.

Use `templates/spec.md` beside the router unless a root `SPEC.md` exists, which wins. Read `STRATEGY.md` and any repo glossary (whatever its name) when present; turn conflicts with direction or terms into open questions. When a first term is settled without a glossary, offer to create a root `GLOSSARY.md` holding that one term—only on first need with the person's yes. Read existing decision files and record new ones in the repo's form; otherwise `## Decision Context` is the record, and never create a decisions directory.

When intent cannot yet be stated as criteria, draft a spec with open questions as the decisions and settle those first. Split only by independently shippable outcome, not size. Tag any requirement the person did not state as `[inferred]`, and keep requirement IDs append-only: a changed requirement gets a new ID.

Each open question names its owner role; leave other roles' questions open and speak to product owners in plain language. When running something settles a technical unknown, run it and record the result under `## Decision Context` instead.

End every spec write with a compact visual digest leading with `[inferred]` items. Review a spec with another model only when asked, on high design risk, or before sharing with others—never by default.

## Handover

Deliver the spec by the team's convention (spec-only PR if specs are approved by PR); with none recorded, an attended run asks and offers only what it can do. A product owner's session ends here; someone who cannot push delivers on the tracker issue or as a local file, never a PR.

## Building

Settle open questions with their owners, build against the criteria, and commit the spec on the same branch as the code. For a spec from a tracker issue, snapshot the issue into the spec at build start and save the tracker read's `snapshot` value in frontmatter; if a later read differs, the issue changed—ask the person and never merge them.

Only the invocation makes a spec a working copy of one living in another repository; a run never decides that itself. Read it from the local file instead of the default branch, build from it, and edit it as usual (`## Decision Context`, a tracker snapshot), but never commit or move it—overriding the default-branch-folder and commit-with-code rules above. Name the spec id and its home repository in the PR body; whoever started the run files it in its home repository after the merge.
