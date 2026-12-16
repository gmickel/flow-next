# Land one pull request

## Read the named pull request

Read configuration once with `"$FLOWCTL" config get land --json`.
Only `land.mergeVerdictCommand` and `land.patienceMinutes` are used (defaults:
unset and 10). Existing configs may contain other `land.*` keys: print one
notice naming all ignored keys and continue; do not rewrite the config.

The origin remote names the forge (flowctl's local `--forge-only` rule; no PR list or spec scan); anything unread stays on GitHub:

```bash
FORGE="$("$FLOWCTL" pilot snapshot --forge-only --json 2>/dev/null | jq -r '.forge // empty' 2>/dev/null | tr -d '\r')" || true
FORGE="${FORGE:-github}"
```

On a forge other than GitHub, read `forge-<FORGE>.md` beside this file: it replaces the GitHub
reads and calls below.

With no pull request, stop `NEEDS_HUMAN`, reason `no pull request`.
Resolve the exact PR with `gh pr view <PR> --repo <owner/repo>`; read its URL,
state, `headRefOid`, `headRefName`, head repository, base, and merge commit.
An unreadable or ambiguous target stops `NEEDS_HUMAN` with the lookup error.
A closed unmerged PR stops `NO_WORK`, reason `closed unmerged`.
An already merged PR stops the landing path, reason `already merged`: do not repair, merge again,
or delete a branch. Continue to the tracker touchpoint below. Only if it is active, read the
original head selection with the bundled selector; ignore its `BLOCKED` gate result on this replay
and use its selected IDs and blob SHAs for the touchpoint. A selection read failure is a tracker
touchpoint failure and retains the confirmed `MERGED`.

For an open PR, run the bundled `select_specs.py` beside this workflow, using the URL of this exact
PR. Resolve the script path from the loaded skill directory, including the generated Codex skill
directory. Set `LAND_PYTHON` to the working Python 3.11+ command used by bundled flowctl.
For example, use `(python3)` on Unix or `(py -3)` on Windows. Capture output on non-zero exit:

```bash
LAND_SELECTOR="<loaded flow-next-land skill directory>/select_specs.py"
LAND_PYTHON=(python3)
SELECTOR_RESULT="$("${LAND_PYTHON[@]}" "$LAND_SELECTOR" --url "$PR_URL" 2>&1)" || true
SELECTOR_VERDICT="$(jq -er '.verdict | strings' <<<"$SELECTOR_RESULT" 2>/dev/null)" || SELECTOR_VERDICT="NEEDS_HUMAN"
SELECTOR_VALID="$(jq -e '
  (.snapshot | type == "object") and
  (.snapshot.head.repo | type == "string") and
  (.snapshot.head.ref | type == "string") and
  (.snapshot.head.sha | type == "string" and test("^[0-9a-fA-F]{40}$")) and
  (.snapshot.base.repo | type == "string") and
  (.snapshot.base.ref | type == "string") and
  (.snapshot.base.sha == null or (.snapshot.base.sha | type == "string" and test("^[0-9a-fA-F]{40}$"))) and
  (.snapshot.state | . == "open" or . == "closed" or . == "merged") and
  (.selected | (type == "array" and all(.[]; (.id | type == "string") and (.sha | type == "string" and test("^[0-9a-fA-F]{40}$"))))) and
  (.open_spec_ids | type == "array")
' <<<"$SELECTOR_RESULT" 2>/dev/null)" || SELECTOR_VALID="false"
case "$SELECTOR_VERDICT:$SELECTOR_VALID" in
  PASS:false|BLOCKED:false) SELECTOR_VERDICT="NEEDS_HUMAN" ;;
esac
printf 'SELECTOR_VERDICT=%s\n' "$SELECTOR_VERDICT"
printf '%s\n' "$SELECTOR_RESULT"
```

`PASS` continues with the snapshot and selected records. `BLOCKED` stops with every
`open_spec_ids` entry. `NEEDS_HUMAN` reports the reason; `RESOLVING` returns to the caller to
resume against the current PR. Invalid JSON or missing fields on `PASS` / `BLOCKED` are
`NEEDS_HUMAN`, never an empty selection. Require a snapshot object, selected array, string IDs,
full blob SHAs, and an `open_spec_ids` array. The snapshot's head SHA/ref/repository, base
ref/repository, and normalized PR state must match the initial PR read; a mismatch is `RESOLVING`.
Use that full head SHA for checks and `FLOW_HEAD_SHA`, and selected IDs for `FLOW_SPEC_ID` /
`FLOW_SPEC_IDS`.

The selector reads the head from the PR's head repository, including forks. For each immutable
repository and commit snapshot, one GraphQL request verifies the repository and commit identities,
checks `.flow` presence in the commit's root tree, and reads `.flow/specs` and `.flow/tasks` by
commit SHA. Spec entries include blob text; task entries supply their object IDs. A confirmed
absence of `.flow`, `specs`, or `tasks` is empty evidence. GraphQL errors (including partial data),
identity or tree mismatches, missing required fields, unexpected JSON spec types, and binary, null,
truncated, or size-mismatched spec text stop `NEEDS_HUMAN`. It preserves branch-name priority,
multiple matches, task path and OID comparison, lazy base reads, and closed-spec rules. Selected
records carry their head blob SHA.
After merge, if tracker sync is active, fetch each selected blob by that SHA from the same head
repository and pass it to the tracker touchpoint. A failure there retains `MERGED`.

Keep the selector's `snapshot` for this invocation. After a repair or catch-up, rerun the selector
and all gates against its returned snapshot. Shell variables do not survive between separate tool
calls, so before every expected-snapshot revalidation, restate the exact prior snapshot JSON as a
literal in that tool call, following the `OPTIONAL_PHASES_COUNT` pattern in the implementation
review workflow:

```bash
# Restate these values in each tool call. Use (py -3) instead of (python3) on Windows.
LAND_PYTHON=(python3)
LAND_SELECTOR="<loaded flow-next-land skill directory>/select_specs.py"
PR_URL="<exact PR URL>"
LAND_SNAPSHOT='<exact snapshot JSON copied from the prior selector result>'
"${LAND_PYTHON[@]}" "$LAND_SELECTOR" --url "$PR_URL" --expected-snapshot "$LAND_SNAPSHOT"
```

Use shell quoting that preserves the JSON as one argument. Apply this at the pre-merge check and
at each later check immediately before a configured command or merge. If the selector returns
`RESOLVING`, do not merge or reuse prior gate results; resume land against the current PR. A moved
ref never silently substitutes a different commit into the current selection. This
expected-snapshot read checks the PR and any compared base ref without rereading Git trees or
spec blobs. Require `PASS` with `unchanged: true` and keep the previous selected IDs and blob SHAs;
any other result stops safely.

## Resolve conflicts, threads, then CI

Read mergeability first. A conflict stops `BLOCKED` with the exact branch needing a rebase. Unknown
mergeability is `RESOLVING`, never permission to merge. A PR missing base commits is caught up last (below),
required or not; a stack layer on a parent branch is caught up here by the pinned call below. Missing means
`behind_by` above 0 from `gh api repos/<owner/repo>/compare/<base>...<head>` (unreadable: `RESOLVING`).

Next enumerate all review threads with pagination. Open threads invoke
`flow-next:flow-next-resolve-pr <PR>` with `mode:autonomous`, bound to this PR and an isolated checkout:
a detached worktree at the PR head (`git worktree add --detach <dir> <headRefOid>`, removed afterwards)
that pushes by name (`git push <head repository URL> HEAD:<headRefName>`). Resolver refusal
`NOT_RETRYABLE: artifact unchanged since last verdict` stops `NEEDS_HUMAN`. Re-read the head and threads
afterward. `RESOLVE_PR_VERDICT=NEEDS_HUMAN` (a thread the resolver handed to a person) stops
`NEEDS_HUMAN` with its `NEEDS_HUMAN:` lines, so the run asks once instead of re-running on the same
thread each tick; other unresolved threads stop `RESOLVING`.

Then inspect CI checks and failed logs. Pending checks stop `RESOLVING`. First, red CI on a head whose only
commits since the newest head with green CI are catch-ups (`web-flow` base merges, below) stops `BLOCKED`
naming the base move, with no rerun or repair. Red CI in this PR's own code gets one focused fix in an
isolated checkout (the same detached worktree), verification, and a push to the PR branch. A flaky check
gets one `gh run rerun <run-id> --failed`; inspect prior attempts on this head first. An identical second
failure is not a flake and gets no second rerun. When the cause is found but the only change that would
turn CI green removes or weakens what the PR is for (deleting its failing test, say), make no commit and
stop `BLOCKED` naming the check and that reason. If the fix does not turn CI green, stop `BLOCKED` naming
the failing check; if the new run is pending, report `FIXING_CI` and return to the caller. External
failures needing intervention stop `NEEDS_HUMAN` with their evidence. Re-read all gates after a repair;
never spend a second fix on the same failure on a later invocation (see the PR's commits and checks).

## Authorize and gate the merge

Require green checks, a nonblocking `reviewDecision`, and zero unresolved threads on the current head.
`CHANGES_REQUESTED` or `REVIEW_REQUIRED` stops `AWAITING_REVIEW`. Absent reviews are fine; a failed or
incomplete read stops safely. Honor any stricter repository instruction or branch protection.

Without this PR's current session merge authorization, stop `AWAITING_REVIEW`, reason
`merge-ready; authorization required` when ready. When calling flow authorizes the merge without a
human's in-session merge authorization, require `land.patienceMinutes` since the last authored push (the
newest commit that is not a catch-up, below), so review bots can post. Use the push evidence for that
commit's SHA (an actor match fails: a catch-up push is attributed to whoever triggered it); with no push
date use that commit's earliest check-suite creation time, else its committer date. Before the window
expires, report `AWAITING_REVIEW` with `remaining_patience_seconds=<n>` (rounded up) and return; the
caller owns cadence. A human's current merge authorization waives the wait. So does a goal run's
authorization for one of its child pull requests whose observed base is that goal's integration
branch (`goal/<name>`): the child reaches the default branch only through the goal's final pull
request, which waits as usual.

Catch up last: only when being behind alone stops the merge, before the verdict command. A base whose
effective rules (`gh api repos/<owner/repo>/rules/branches/<base>`) include `merge_queue` is never caught up
(unreadable: none). A catch-up is a two-parent commit by committer `web-flow` whose second parent is from
the base. Walk first parents from the head with `gh api repos/<owner/repo>/commits/<sha>` to the first other
commit; a failed or incomplete read is `RESOLVING`, never an authored commit. Two catch-ups already on top
stop `NEEDS_HUMAN` naming the moving base. Otherwise
`gh api -X PUT repos/<owner/repo>/pulls/<PR>/update-branch -f expected_head_sha=<head>`: a refusal naming
the expected head sha is `RESOLVING`, any other (a conflict) `BLOCKED` naming the branch; then `RESOLVING`.

When set, run `land.mergeVerdictCommand` once per invocation, only when all
other gates allow merging, with a 600-second host-tool bound. Supply
`FLOW_HEAD_SHA`, `FLOW_BASE_REF`, `FLOW_PR_NUMBER`, and `FLOW_SPEC_ID` (the
single matching ID, or empty for multiple matches; supply all in
`FLOW_SPEC_IDS`, space-separated). Run from the invoking repository without
changing its checkout; the command must judge the supplied remote head.
Any non-zero exit stops `NEEDS_HUMAN`: a missing, unexecutable, or timed-out
command is a refusal too. Include exit/error evidence. Do not rerun it after
a head race in this invocation; re-read and return `RESOLVING` for fresh gating.
Immediately before the command, restate `LAND_PYTHON`, `LAND_SELECTOR`, `PR_URL`, and the exact
snapshot JSON as literals in this tool call, then rerun the selector. Require `PASS` with
`unchanged: true`; any other result stops without running the configured command.

## Merge one layer

Read open children targeting this PR's head branch and its native stack.
Paginate these reads. Skip [references/stacks.md](references/stacks.md) only when both reads
succeed completely and find no open children and no native stack; otherwise (children, a stack,
or any read error) read it and follow it here, at the merge call, and after the merge.

If the authorized PR is draft and flow authorized the merge without a human's in-session merge
authorization, stop `NEEDS_HUMAN` naming its open items: the draft marks a call the run left for a
person. With a human's current authorization, mark it ready with `gh pr ready <PR> --repo <owner/repo>`
and re-read checks and review state before proceeding. Refresh the full head SHA and all gates
immediately before merge, including the selector revalidation with the exact snapshot JSON
restated as a literal in this tool call. Require `PASS` with `unchanged: true`; any other result
stops without merging. A shortened SHA is invalid. Ordinary PRs use
`gh pr merge <PR> --repo <owner/repo> --squash --match-head-commit <full-head-sha>`, adding
`--delete-branch` only after a successful fresh read proves no open PR targets the branch; `--repo`
keeps local branches safe. After either merge call, re-read the exact PR: only `MERGED` with a merge
commit confirms success, including after a command error. Never store polling state. A PR left open
because the merge call added it to a merge queue reports `QUEUED`, not a failure: run no post-merge
step, and tell the person to run `/flow-next:land <PR>` again once it merges, which replays the tracker
touchpoint as an already merged PR. A moved head refuses the merge: re-read the PR and gates, report
`RESOLVING`, and do not retry with a substituted SHA. A refusal because the branch is no longer up to
date with its base reports `RESOLVING` (the next run catches up). Other refusals report `BLOCKED`.

## After confirmed merge

Write nothing to the repository: no checkout, commit, push, or state file.
Run `"$FLOWCTL" sync active --json`. Only when it reads `active: false`: no tracker touchpoint.
Otherwise, including an error: read [references/tracker-merged.md](references/tracker-merged.md)
and run it for each matching spec.
A tracker failure or deferred transition is reported with the merge commit
in the reason and never changes `MERGED`. Reruns repeat only this touchpoint,
using fresh merge evidence; never infer a merge from locally closed specs.
Print one final `LAND_VERDICT=MERGED` line with the PR URL and merge commit,
including any tracker failure, skipped restriction, or remaining child rebase.
