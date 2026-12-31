# Skip Review or the PR

Read this when the request or the team's convention asks for live proof in place of review, or for an ending other than an open PR. The two choices are independent: take only the one that was asked for and keep the default for the other. What the person asks for now wins over the convention. Where this file and another playbook differ on that choice, this file applies. Goals and their children keep PRs, and so does a spec whose `repo` names another repository.

## Live proof in place of review

Run `prove-live.md` on the committed change and drive every criterion a user can observe. A failure is fixed, committed and proven again. Proof that passes replaces the review, also for a multi-file feature. A change that touches persisted or shared state, concurrency, security, data layout or migrations is still reviewed, unless the person waives review for this change in this session or invocation; a convention cannot waive it.

Proof counts only when it passed on the exact commit being delivered, so make every other commit first, filing the spec included. When the app cannot start, sign-in is missing, or a criterion could not be driven, it is inconclusive: run the review instead, even for a change `review.md` would leave unreviewed, and say so. A criterion with nothing to observe is covered by its tests, named as such.

Record the `Flow-Proof:` line from `prove-live.md`, beside `Flow-Review: <same commit> UNREVIEWED` when no review ran.

## Ending without a PR

Do everything `pr.md` asks for before opening one, including filing the spec, and check the resulting commit: that commit is the one delivered. Open no PR. The hand-back carries what the PR body would have held: why, what needs the person, what changed with its evidence, and the review and proof lines.

- **On a branch:** push the branch when the repository has a remote, then stop. Its head is the checked commit. This holds whenever work stops on a branch, also when landing lacked consent or was refused.
- **On the default branch:** land only on current consent that names it, from this session or invocation; a convention chooses this ending but never authorises it, so without consent stop on the branch and say it is ready. Fetch first. The checked commit must already contain the default branch's latest remote head; push that commit as a fast-forward and confirm the remote default branch now holds it. When the default branch has moved, bring the branch up to date, check the new commit again the same way, and try once more; when it has moved again, stop. Never force a push, and when the remote refuses direct pushes, stop on the branch and say so; do not open a PR instead. With no remote, the local default branch is the target: the same consent and checks apply, and it is fast-forwarded. Leave uncommitted changes you did not make exactly as they are. Then run `land.md`'s after-merge steps.

## Unattended

The terminal line keeps its codes. Put these in `reason`, first and in this order, with full 40-hex commits; describe anything else after them:

- Finished on a branch: `DEFERRED_TO_LAND`, `stage=review`, `branch=<name> head=<sha> verified=<sha> by=<checks>`.
- Landed on the default branch: `ADVANCED`, `stage=land`, `merged=<sha> verified=<sha> by=<checks>`.
- An open PR, by live proof or the review that replaced it: `DEFERRED_TO_LAND`, `stage=pr`, `pr=<number> verified=<sha> by=<checks>`.

`verified` is the one commit on which every check named in `by` passed. `by` is `live`, `review`, `live+review`, or `none` when `review.md` leaves the change unreviewed and nothing was proven; then omit `verified`. The default branch moving twice ends as `BLOCKED`. A refused push, or inconclusive proof with no reviewer to reach, ends as `NEEDS_HUMAN`. Name the branch and head in both, so the work can be picked up: when an invocation says the finished work is on that branch and asks to land it, check its head again and land it. The spec's id alone does not say so, even when the branch has the same name; `unattended.md`'s rule on another run's work then applies.
