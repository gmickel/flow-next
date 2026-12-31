# Flow-Next One

Give your coding agent a feature in your own words. Flow-Next One writes a [spec](https://flow-next.dev/one/specs/) you can correct before the build, checks the change in the running app and gets a second model to review it when available. The [pull request](https://flow-next.dev/one/pull-requests-and-landing/) shows what your agent verified, what the reviewer caught and where it still needs your judgement.

[Install](#install) · [Try a request](#command-spelling) · [Coming from Classic](#if-you-also-use-flow-next-classic) · [One docs](https://flow-next.dev/one/) · [Cookbook](https://flow-next.dev/one/cookbook/)

## Install

If you already use Classic, [switch it off in this repository](#if-you-also-use-flow-next-classic) before enabling One. You can keep your existing specs when you move.

### Claude Code

Run each line separately in Claude Code.

```text
/plugin marketplace add gmickel/flow-next
/plugin install flow@flow-next
```

To try One in just this checkout, add the marketplace first, then run this in a terminal in your project instead of the second line.

```sh
claude plugin install flow@flow-next --scope local
```

### Codex

Run both commands in a terminal.

```sh
codex plugin marketplace add gmickel/flow-next
codex plugin add flow@flow-next-marketplace
```

<details>
<summary><strong>Cursor, Grok Build, OpenCode, Muse Code, Antigravity CLI, pi and Factory Droid</strong></summary>

For Factory Droid, add `gmickel/flow-next` as a marketplace and install `flow@flow-next`.

For the remaining hosts, start with a checkout of this repository.

```sh
git clone https://github.com/gmickel/flow-next.git
cd flow-next
```

Run the command for your agent from the root of the checkout.

| Host | Install |
| --- | --- |
| Cursor | Copy `./plugins/flow` to `~/.cursor/plugins/local/flow` and restart Cursor. For one session, start Cursor with `--plugin-dir ./plugins/flow`. |
| Grok Build | `grok plugin install ./plugins/flow --trust` |
| OpenCode | `./plugins/flow/install/install.sh opencode` |
| Muse Code | `muse plugins install ./plugins/flow --scope user` or `./plugins/flow/install/install.sh muse` |
| Antigravity CLI | `./plugins/flow/install/install.sh antigravity` |
| pi | `./plugins/flow/install/install.sh pi` |

For pi in a single repository, link `plugins/flow/skills/flow` into your project's `.agents/skills/` directory instead. Start pi with project files trusted.

</details>

## Recommended repo line

One works as soon as your agent can load the [Flow skill](skills/flow/SKILL.md). To make it the default even for small fixes, add this line to `CLAUDE.md` or `AGENTS.md`.

```text
Use the Flow skill for development work in this repository.
```

If you ask One to [prime the repository](https://flow-next.dev/one/proving-it-works/#prepare-the-repository), it will offer to add the instruction. For your first run, you can ask One to [check your setup](https://flow-next.dev/one/install/#check-your-setup).

```text
Use the Flow skill to check my setup.
```

## Command spelling

**Plain language works in every supported agent, including Claude Code.** You can ask for just the spec if you want to read it before anyone writes code. These requests all stop at the same point.

| Agent | Request |
| --- | --- |
| Any agent | `Use the Flow skill. Write just the spec for a CSV export of filtered invoices.` |
| Claude Code shortcut | `/flow:spec Add a CSV export of filtered invoices.` |
| Codex shortcut | `$flow Write just the spec for a CSV export of filtered invoices.` |

Say a customer filters for overdue invoices and clicks Export on page one. **Should the CSV include the invoices on page two?** That's a decision for you. Once you've decided, the agent can [download the file](https://flow-next.dev/one/proving-it-works/) and check which invoices made it in.

```text
Include every matching invoice across all pages. Leave the list
on screen unchanged. Build the export and open a pull request.
```

[Follow the example](https://flow-next.dev/one/how-it-works/) · [Commands by host](https://flow-next.dev/one/commands-by-host/)

<details>
<summary>Router and stage shortcuts</summary>

| Host | Start a request |
| --- | --- |
| Claude Code, Factory Droid, Grok Build | `/flow:go` |
| Cursor | `/flow-go` or `/flow:go` |
| Codex | `$flow` |
| OpenCode, Muse Code | `Use the Flow skill.` |
| Antigravity CLI | `/flow:flow` |
| pi | `/skill:flow` |

Claude Code and Grok Build also offer `/flow:spec`, `/flow:review`, `/flow:pr`, `/flow:feedback`, `/flow:land`, `/flow:prime` and `/flow:doctor`. Cursor also accepts the hyphenated forms, such as `/flow-spec` and `/flow-land`.

</details>

## How much review does a change need?

One can change the label on the Export button and hand you the branch. Changing who can export invoices might also take a single line. That gets [three reviewers in parallel](https://flow-next.dev/one/reviews/#when-review-runs). They check the result, the API contract and how the parts work together.

By default, One looks for a model from a different vendor. If you name a specific reviewer and One can't reach it, it will stop and tell you. You can set [model preferences and effort](https://flow-next.dev/one/models-and-orchestration/) in the same file as the repo instruction. One reads these preferences and never edits them.

```text
Review with another vendor's model at medium effort.
```

Set the effort for all delegated work with `Budget: medium` in your instruction file. The options are `small`, `medium` and `large`.

For work spanning multiple pull requests, give One a [goal](https://flow-next.dev/one/goals/). Each change gets its own spec and pull request. One needs your permission to [merge](https://flow-next.dev/one/pull-requests-and-landing/#land-the-change). When the last PR merges, One checks the whole result against the goal.

## Working without a review or a pull request

A second model reviews your features and the work ends at a pull request, unless you say otherwise. You can change either one for a single request, or for the whole team with a line in `CLAUDE.md` or `AGENTS.md`.

```text
Live proof is enough to check ordinary changes.
We work without pull requests: finished work goes straight to main.
```

- **Live proof instead of review.** One runs your app, tries every requirement and names the commit it tested. This is faster and sees less: in our test on a small app, both caught every planted bug, but the review also found several times as many other problems. One still gets a review for anything touching stored data, concurrency, security or migrations, and whenever the app won't start.
- **No pull request.** Work can end on its branch or on `main`. One only lands on `main` when you ask in the request or the session, for example "build this and land it on main". A line in a file is never enough. It lands the exact commit it checked and never forces a push. If `main` is protected, you get the finished branch and the reason. To land a branch that an unattended run finished earlier, say so: "the finished work is on branch invoice-export, land it on main".

This also works in a repository with no remote.

## If you also use Flow-Next Classic

Use one plugin per repository, One (`flow`) or Classic (`flow-next`). In Claude Code, merge the following settings into `.claude/settings.local.json`. Leave the rest of your settings as they are.

```json
{
  "enabledPlugins": {
    "flow-next@flow-next": false,
    "flow@flow-next": true
  }
}
```

On other hosts, install only the plugin you intend to use. **Leave `.flow/` in place.** One needs those files to [bring your specs and unfinished work across](https://flow-next.dev/one/coming-from-classic/).

## Specs in one repository, code in another

If you keep specs together and each service has its own code, name the service repository in the spec's header with `repo: <owner/name>`.

```yaml
repo: example/billing
```

Start One in the repository that contains the spec. It builds in the service repository, follows its instructions and opens a pull request there. When the code merges, that run or the next one merges the finished spec back into its home repository.

One looks up the path you give in your instructions, then searches neighbouring directories for a matching Git origin. If One can't find the checkout, it asks for a path or permission to clone. [Unattended](https://flow-next.dev/one/running-unattended/), it skips that spec. The session needs write access to the checkout and read access to the remote.

## Pinning a release

If your host lets you pin a checkout or marketplace to a Git tag, use `flow-v<version>`, for example [`flow-v1.0.0`](https://github.com/gmickel/flow-next/tree/flow-v1.0.0/plugins/flow). One gets its tag after its tests pass on the commit on `main` that sets the version. Tags starting with `flow-next-v` belong to Classic.

## If Flow is not being picked up

- Check the [repo instruction](#recommended-repo-line) or name the skill in your request, for example `Use the Flow skill to fix the login bug.`
- Check which model your agent chose. An older or smaller model may miss the instruction.
- On Muse Code, trust the workspace so it can read your repository instructions.

## Host notes

One uses the [`edge` helper](skills/flow/scripts/edge) for calls to the tracker and the service hosting your code. It requires Python 3.11 or newer.

- In Codex, [unattended runs](https://flow-next.dev/one/running-unattended/) need permission to write to Git and use the network. In `workspace-write`, creating a branch requires approval.
- On pi, naming the review command in your instructions saves the agent having to find it. The review finishes before you get the result.
- One moves a [linked issue](https://flow-next.dev/one/tracker-sync/) to *In progress*, *In review* and *Done*. If your tracker has several states for work in progress, tell One which state means the change is in review.

## Exercised hosts

On Claude Code, Codex, Cursor, OpenCode, Grok Build, Muse Code, Antigravity CLI and pi, the plugin has taken a real change through a fix, a test and a review by another model. Claude Code has had the most use, including tracker-linked and unattended runs through merge.
