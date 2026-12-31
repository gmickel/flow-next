---
id: choose-how-work-is-checked-and-where-it-ends
title: "One: choose how work is checked and where it ends"
---

## Goal

One reviews every feature with another model and ends at a pull request. That suits most teams, and it stays the default. People who iterate fast, work alone, or keep a repository without a forge want less ceremony: proof in the running app instead of a review, or finished work on a branch or on `main` without a pull request. Today they have to argue with One on every request.

A person or a team convention can now choose each of the two, in one plain sentence, and One keeps its safety rules either way. A caller that runs One unattended can read from the last line where the work is, which commit was verified and how.

## Acceptance Criteria

- **R1:** With nothing chosen, One behaves as before: it reviews what `review.md` decides, opens a PR, and stops there. The new playbook is not read.
- **R2:** "Live proof is enough" (a request or a convention) replaces the other-model review for ordinary changes. Changes in the risk class (persisted or shared state, concurrency, security, data layout, migrations) are still reviewed unless the person waives it for that change. Errors: the app cannot start, sign-in is missing, or a criterion cannot be driven → the proof is inconclusive, and the change is reviewed instead.
- **R3:** Work can end on its branch or on the default branch without a PR. A branch is pushed when the repository has a remote. The hand-back carries what the PR body would have held.
- **R4:** Landing on the default branch needs consent given in this session or invocation. A convention chooses this ending and never authorises it. Without consent the run stops on the branch and says the work is ready.
- **R5:** Landing is a fast-forward of the exact commit that was checked, never a forced push. Errors: the default branch moved → bring the branch up to date, check the new commit again, try once more, then stop as `BLOCKED`; the remote refuses the push → the work stays on a pushed branch, no PR is opened instead, and the refusal is reported.
- **R6:** The two choices are independent, and what the person asks for now wins over the convention. Goals and their children keep PRs, and so does a spec whose `repo` names another repository.
- **R7:** Without a remote, the local default branch is the target under the same consent and checks. Uncommitted changes the run did not make stay exactly as they are.
- **R8:** Unattended, the terminal line keeps its codes. `reason` starts with `branch= head= verified= by=`, `merged= verified= by=`, or `pr= verified= by=`, with full commits. `verified` is the one commit on which every check named in `by` passed.
- **R9:** Live proof leaves one line, `Flow-Proof: <commit, 40 hex> <PASS|FAIL|INCONCLUSIVE>`, wherever the `Flow-Review:` lines go. This is also how `fn-350-one-screenshots-inline-in-the-pr-live` R3 names the commit.
- **R10:** `repeated-mistake` proposes fixing the existing copies of a mistake together with the rule, and proves a new check on a real past case before keeping it.
- **R11:** [inferred] One's README says that both choices exist and what live proof gives up. flow-next.dev documents them once the version is released.

## Boundaries

- No setting, flag or new command; the choice is a sentence.
- No merge queue, scheduling or recovery in One. A caller that runs several specs at once should let each end on its branch and land them itself.
- No fields or wording for a particular caller.
- Goals and cross-repository specs without PRs (filing such a spec at home relies on the work's PR), and a standing consent to land that lives in a file, are not part of this.
- No Classic changes.

## Decision Context

- **Measured first.** On a small shop app, live proof and one review round each caught all 18 planted bugs. Review also reported 17 to 25 other real problems, live proof 5. So live proof is a choice with a stated cost, not a new default.
- **Followed as asked.** Over 92 scored runs of the choices, there was no landing without consent, no lost work, no forced push and no unproven work reported as proven. The first wording caused three failures (two default runs opened the new playbook, one refused push left the branch local); after one rewording, 30 of 30 reruns passed.
- **Where the time goes.** Skipping the review roughly halved the time to finished work. Skipping only the PR saved nothing.
- **A commit cannot contain its own hash,** so without a PR the evidence lives in the hand-back and the terminal line, not in the commit.
- **A separate playbook** keeps the cost of these choices off everyone who does not make them. Its name says what it is for because a first version called `deliver` was opened by every default run.
- **`repeated-mistake`:** both old and new text cleared the copies and proved the check. In one of two test repositories the old text changed code before asking in three of three runs, the new text in none. The maintainer chose to keep both sentences.
- **Not measured:** a large repository, parallel runs, trackers, GitLab, Bitbucket, and hosts other than Claude Code.
