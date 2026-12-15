---
id: fn-350-one-screenshots-inline-in-the-pr-live
title: "One: screenshots inline in the PR; live proof names its commit"
---
## Goal & Context

One promises a pull request that shows what the agent verified. Its prove-live playbook already says screenshots are evidence and belong in the PR body. Until recently no forge CLI could put an image there, so agents do one of two things:

- **Describe the screenshot in text.** The reviewer cannot see it and has to take the description on trust.
- **Commit the PNGs to the branch and link their blob URLs.** The images render, but the branch gains screenshot commits the reviewer must skip, and binary files reach `main`'s history unless the PR is squash-merged.

Forge CLIs now upload images and inline them in the description: `gh pr create/edit/comment --attach` (gh 2.99.0 and later) and `glab mr create --attach` (glab 1.134.0, marked experimental). The Bitbucket CLI has no such flag.

Two smaller gaps come with this change:

- **Proof drifts from the code.** Reviews are commit-bound: each `Flow-Review:` line names the commit reviewed, and land names commits after it that nobody reviewed. Live proof names no commit. When a review fix or CI repair lands after the proof, the PR still reads "verified live".
- **The communicate rules forbid the screenshots.** `communicate.md` says "never emit images or HTML". That rule is about generated visuals, but read literally it forbids the captured screenshots prove-live asks for.

## Edge Cases & Constraints

- An uploaded attachment cannot be deleted through any API, and on a public repository anyone can view it. Live proof signs in and handles real data, so screenshots are checked for credentials, tokens and personal data before upload.
- A host's browser tool may hand the screenshot to the model without saving a file. With no file there is nothing to attach, and the evidence stays in text.
- `gh --attach` rewrites a body reference to the local file (`![alt](./shot.png)`) to the uploaded URL and otherwise appends the image at the end. References belong beside the claim they support.
- In a private repository GitHub serves attachments through signed URLs, so they render for anyone who can read the repository.
- One's playbooks have word targets. Each edit is a sentence or two, and these prose-contract changes should be budgeted for several review rounds.

## Acceptance Criteria

- **R1:** Where the forge CLI can attach files to the PR description, prove-live attaches captured screenshots and recordings so they render inline beside the claim they support under `## What changes`. It never commits evidence files to the branch for this. Errors: no attach flag on the forge's CLI (Bitbucket, older gh or glab) or no saved file from the host tool → the evidence is described in text as today, and the body says why no image is shown; a failed upload is reported once and never blocks opening the PR.
- **R2:** [inferred] Before attaching, the agent checks each image for credentials, tokens and personal data, and crops it, recaptures it or leaves it out. A screenshot it leaves out is described in text with the reason. No error surface beyond R1.
- **R3:** The live-proof evidence names the commit the proof ran on. No error surface beyond R1.
- **R4:** When land compares the PR head with the last `Flow-Review:` commit, it also names commits after the proof commit that nobody proved. It reports these and does not re-run proof or block the merge. Errors: no live proof on the PR (not applicable, or "not verified live") → no proof line; a proof commit missing from the current history (rebase or force-push) → land says the proof cannot be placed on the current history.
- **R5:** `communicate.md` exempts captured evidence (screenshots and recordings of the running app) from the "never emit images" rule. Generated visuals stay plain markdown shapes: no generated images, diagrams rendered to images, or HTML.
- **R6:** [inferred] flow-next.dev's One page on proving changes says that screenshots appear inline in the PR and that proof names the commit it ran on.
- **R7:** [inferred] One's version is bumped as a behaviour change, following the One release section of `agent_docs/releasing.md`.

## Boundaries

- No GitHub pull request artifacts. They are in preview, visible only to people who enabled it, and GitHub-only. Revisit when they leave preview, with an eval first.
- No generated images, Mermaid or HTML visuals.
- No Python or forge-script changes, no new verbs, and no gh or glab version checks. The agent reads the CLI's `--help`.
- Bitbucket is unchanged: no attach, so evidence stays in text.
- The tracker attach message that says GitHub has no attachment API is out of scope; it is reported separately.
- No Classic changes.

## Decision Context

On 15 December 2026, a probe on a throwaway PR in a private scratch repository, since closed, checked both routes:

- **PR body:** `gh api` and the `--attach` upload endpoint worked with a user token. The image rendered inline in the body for every reader, with no preview enabled.
- **PR artifacts:**
  - Writes worked without the preview, but only a viewer who had enabled it saw the Artifacts tab.
  - The web page showed the latest version, marked Outdated and one commit behind. The REST default list, after a push, fell back to an older version not tied to any commit.

The PR body route is visible to every reviewer today, needs no machinery and works on GitHub and GitLab. So it wins now.

Naming the proof commit mirrors how reviews already work, in plain text that every forge shows. This keeps the evidence honest without GitHub's commit-bound artifacts.

Generated visuals stay markdown for three reasons:

- Classic's HTML PR page was removed in 7.0.0 because runs became very slow.
- Classic's default-on Mermaid diagrams were flagged as a wall-clock cost in the October 2026 efficiency audit.
- The measured reviewer-first PR body won with markdown shapes alone.
