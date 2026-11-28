# Prime

Make one repository ready for agentic work. Prove each outcome by doing it rather than checking whether files exist; prime gives no score or grade.

## Outcomes

- **Operate** (build, focused test, start, sign in, drive, read logs): prove with clean-tree runs of the build and a focused test, then start the app, sign in, drive one action, and read logs.
- **Detect** (a planted defect gets caught): prove by planting a temporary defect, confirming the check fails clearly, then reverting it and confirming the check passes.
- **Navigate** (only what code cannot show: legacy and frozen areas, owners, misleading spots—never a directory inventory): ask one question for legacy and frozen areas, and prove by verifying each recorded path exists.
- **Constrain** (team rules where agents meet them): prove by checking rules sit in loaded files and existing checks pass in check mode; suggest a mechanical check only where a cheap tool already exists, never building new enforcement or CI.
- **Isolate** (two agents work without colliding): prove by running a build or focused test in a temporary second git worktree to catch env or state collisions, then removing it.
- **Govern** (merge authority, instruction-file owners, and what agents must not read or reach—secrets, production, unnecessary network): prove by checking forge protection, ownership rules, and access limits against what is recorded.

## Order and bounds

Ask first, in one batch and before any proof runs: the legacy and frozen areas, how specs are reviewed, and whether to add the Flow sentence. Read for a minute or two before asking, so the legacy question offers specific candidates with their evidence and the person confirms instead of recalling. If the checkout is behind its remote, say so in that batch and ask whether to update it.

Never pull, fast-forward, or reset the person's branch unasked. New files go on a new branch, uncommitted until the person says; say which branch the checkout is left on.

Run independent proofs at the same time, and stop a proof that has stopped making progress instead of waiting on it. A proof that hangs, or needs access this session lacks, is reported as unproven with what was tried and its output; do not work around it at length.

## Acting and leaving behind

Inside one repo, fill gaps using outcome defaults and stack-fitting tools without installing unchosen tools. Specs live in `.flow/specs/`. Ask once how the team reviews them (in the same PR as the code, in a spec-only PR first, or on the tracker issue), and offer to record the answer; prime recommends, the team decides. Keep `CLAUDE.md` / `AGENTS.md` short, write no version markers, and offer to add this exact sentence:

`Use the Flow skill for development work in this repository.`

Check every statement the instruction file makes about how the code behaves against the code before writing it. Carry nothing over from older documents unchecked.

Leave a verified run-and-prove page, a short instruction file, the legacy zones, and a plain list of anything you could not make work (often sign-in) with what you tried and its output. Re-running prime re-runs the run-and-prove page.

Across several repositories, analyse and recommend without building anything. Recommend one repository first. When an estate cannot be one, recommend a main repository holding the specs and the map (which repository does what, who owns it, how to run it), with one line in each other repository's instruction file pointing to it; each spec there names where its work is with `repo`. Say how this recommendation would fail for this estate; the team decides.
