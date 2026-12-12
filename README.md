<a id="flow-next"></a>
<a id="faster-than-your-agent-alone-and-better"></a>

# [![Flow-Next. Stop babysitting your coding agents. From spec through build, tests, live QA and review to a pull request with proof.](assets/flow-next-launch.png)](https://flow-next.dev/)

<div align="center">

**[Install](#install)** &nbsp; · &nbsp; **[Try the router](https://flow-next.dev/#router)** &nbsp; · &nbsp; **[One docs](https://flow-next.dev/one/)** &nbsp; · &nbsp; **[Classic docs](https://flow-next.dev/introduction/)** &nbsp; · &nbsp; **[Discord](https://discord.gg/f3DYq8AAm5)**

</div>

Hand Flow-Next **anything**. It picks the right workflow. Come back to a pull request showing what your agent verified, what a second model caught and what still needs you.

Flow-Next is a plugin for your coding agent. It can have Claude Code build a feature and Codex review it. To block the change, the reviewer has to show how it breaks. The builder fixes it and sends the change back for another look.

> **[Why I built Flow-Next One →](https://flow-next.dev/blog/why-i-built-flow-next-one/)**<br>
> "I generally have around 30 agents working at any one time. If I have to sit there and watch one of them work for two hours, what on earth am I going to do with the other 29?"<br>
> [Gordon Mickel](https://x.com/gmickel)

## Install

Use one plugin per repository. We recommend **[Flow-Next One](https://flow-next.dev/one/)** (`flow`). Most new features will land here. A sentence in your repository instructions can change how One handles review, QA or orchestration.

**Claude Code** · Run each line separately in a session.

```text
/plugin marketplace add gmickel/flow-next
/plugin install flow@flow-next
```

**OpenAI Codex** · Run both commands in a terminal.

```bash
codex plugin marketplace add gmickel/flow-next
codex plugin add flow@flow-next-marketplace
```

To make One the default, add this line to `CLAUDE.md` or `AGENTS.md` in your project.

```text
Use the Flow skill for development work in this repository.
```

[All installation options and setup checks](https://flow-next.dev/one/install/) · Cursor, xAI Grok Build, OpenCode, Meta Muse Code, Google Antigravity CLI, pi and Factory Droid

> **Already using [Flow-Next Classic](https://flow-next.dev/introduction/)?** Teams have built entire software factories on Classic (`flow-next`). We'll continue to maintain and improve it. If your automation depends on `flowctl` or review receipts, read the [migration guide](https://flow-next.dev/one/coming-from-classic/) before switching.

<details>
<summary>Install Flow-Next Classic</summary>

<!-- CANONICAL INSTALL BLOCK for Classic. Mirror the commands in plugins/flow-next/docs/platforms.md and https://flow-next.dev/install/. -->

**Claude Code** · Run each line separately.

```text
/plugin marketplace add https://github.com/gmickel/flow-next
/plugin install flow-next
/reload-plugins
/flow-next:setup
```

**OpenAI Codex** · Run in a terminal, once per Codex home. Set `CODEX_HOME` for an alternate home.

```bash
git clone https://github.com/gmickel/flow-next.git
cd flow-next
./scripts/install-codex.sh flow-next
```

Run `$flow-next-setup` in the project's Codex conversation.

**Factory Droid** · Add the marketplace, then install `flow-next` from `/plugins`.

```bash
droid plugin marketplace add https://github.com/gmickel/flow-next
```

[Classic installation for every host](https://flow-next.dev/install/) · [Your first 30 minutes](https://flow-next.dev/first-30-minutes/) · [Platform reference](plugins/flow-next/docs/platforms.md)

</details>

## Start one change

With One, plain language works in every supported agent, including Claude Code. If you prefer a [shortcut](https://flow-next.dev/one/commands-by-host/), use `/flow:go` in Claude Code or `$flow` in Codex.

```text
Add a CSV export to the invoice list. Include every invoice that
matches the current filters, across all pages. Leave the list unchanged.
```

Say the invoice list shows one row per page. You filter it for overdue invoices. A and B are overdue and C has been paid. The download test passes. Every invoice in the file is overdue.

**Which invoices are missing?**

| First build | After review |
| --- | --- |
| The file contains A. The export query still limits the result to one page. | The reviewer spots the page limit. The agent adds a failing test, fixes the export query and downloads the file again. A and B appear exactly once, C is absent and the list still has two pages. |

The pull request tells you what changed, where to begin reading the diff and what decisions remain yours to make. If the agent couldn't sign in to check the download, you'll see that too.

[Try the before and after →](https://flow-next.dev/#example) &nbsp; · &nbsp; [Follow the change from spec to PR →](https://flow-next.dev/one/how-it-works/)

## Why this exists

**[Quality](https://flow-next.dev/one/reviews/).** Renaming the Export button and changing who can download every invoice might each take one line. One can send the label fix straight back on a branch. The permissions change gets three reviewers in parallel.

**[Cognitive overload](https://flow-next.dev/one/pull-requests-and-landing/).** Reading an entire session to make one decision defeats the point of delegating. One groups open questions, puts assumptions first in a visual summary of the spec and points you to the risky changes in the PR.

**[Drift](https://flow-next.dev/one/specs/).** The spec records what you asked for and what must stay the same. Reviewers check both. One flags edits to the linked issue description and looks for docs that could mislead the next agent.

**[Verification](https://flow-next.dev/one/proving-it-works/).** A screenshot of a button tells you very little. Your agent can drive the running app, inspect requests and logs, and check the result. The pull request pairs each requirement with evidence and flags anything the agent couldn't verify.

## One command. Different routes.

Flow-Next adjusts testing and review to the complexity and risk of the change. By default, One looks for a reviewer from another model family. A reviewer rechecks the fixes. You get the disagreements the agents can't settle.

| You say | What One does |
| --- | --- |
| "Invoices crash for customers with no address." | Reproduces the crash, writes a failing test and checks the fix. |
| "Just write the spec for passwordless login." | Flags assumptions, groups open questions and stops at the spec. |
| "Extract the pricing rules into their own module." | Captures current behaviour in tests, moves the code and reruns the same tests unchanged. |
| "Get checkout p95 under 200 ms." | Runs a hill climb. Keeps only correct changes that beat the best result outside normal variation. |
| "Why does the importer retry twice?" | Cites code, Git history and finished specs. Marks inferences and edits nothing. |
| "Move reports and scheduled exports to the new API in separate PRs." | Writes a [goal](https://flow-next.dev/one/goals/) and a spec for each change that can ship independently. After the last merge, One checks the whole migration against the goal. |

[Compare the two plugins by task →](https://flow-next.dev/workflows/)

## Work as autonomously as you want

Start with a change you know how to check. Read the spec, try the result and compare it with the evidence in the pull request. Once you trust the checks to catch a bad change, let the agent go further between decisions.

Give One a [tracker issue](https://flow-next.dev/one/tracker-sync/) overnight. In Claude Code, replace `ENG-142` with your issue key.

```text
/flow:go --auto --from-issue ENG-142
```

If the brief leaves a decision open, One posts the question on the issue and stops. Otherwise it can build the change and leave a pull request for the morning. Naming an issue authorises work even if it isn't marked ready. For a [recurring queue](https://flow-next.dev/one/running-unattended/#connect-a-scheduler), leave out `--from-issue ENG-142`.

[The ladder of autonomy](https://flow-next.dev/one/best-practices/) · [Have one agent run several others](https://flow-next.dev/one/cookbook/#have-one-agent-run-several-harnesses) · [Keep specs in a separate repo](https://flow-next.dev/one/specs/#keep-the-spec-in-a-different-repository)

### Land a pull request

One can handle review comments, wait for CI and merge the exact commit that passed. It needs your permission in the current session or in the request that started the run.

| In Claude Code | One | Classic |
| --- | --- | --- |
| Land a named PR | `/flow:land 214` | `/flow-next:land 214` |
| Let an unattended run merge | Add `through merge` | Add `--until=merge` |

[How One lands a PR](https://flow-next.dev/one/pull-requests-and-landing/#land-the-change) · [How Classic lands a PR](https://flow-next.dev/autonomy/land/)

<a id="how-much-faster-and-how-much-better"></a>

## What the benchmarks show

**One vs Classic.** Earlier builds of both plugins passed every hidden test and earned similar scores on five cases. The [launch post](https://flow-next.dev/blog/why-i-built-flow-next-one/#did-it-work) covers what those runs cost and where the plugins made different decisions.

**Classic vs plain Claude Code.** The comparison covered more than 170 runs on the same model across five cases. Speed measures time to a working change, before review and live QA. Hidden tests checked each result and a blind judge scored the handover.

| Case | Speed on the work | Quality |
| --- | ---: | ---: |
| Large feature | Up to 1.9× faster | +25% |
| Held-out large feature (Rust) | 1.2× faster | +48% |
| Hard bug | About the same | +4% |
| Simple bug | About the same | +9% |
| Small feature | 1.1-1.3× faster | +8% |

[Read the benchmarks and methodology →](https://flow-next.dev/project/evidence/)

## Where it already runs

A small group of early users has tested One on more than 1,000 pull requests.

Teams use Flow-Next in CAD, construction software, property technology and education. Across a portfolio of more than 1,000 developers, teams using the methodology [reported a threefold speed-up](https://flow-next.dev/project/evidence/#field-record) from discovery to merged code. That's their estimate.

<details>
<summary>What developers say about Flow-Next</summary>

> "I am enjoying your version of all these cool new plugins. So far yours has worked the best"
>
> [@patrickmichalina](https://github.com/gmickel/flow-next/issues/5#issuecomment-3734228766)

> "really enjoying this project, thanks for making it and making it public (also huge compliments on your website!)"
>
> [@possibilities](https://github.com/gmickel/flow-next/pull/95), external contributor

> "it's been really useful in my workflow."
>
> [@raydocs](https://github.com/gmickel/flow-next/issues/4)

[Listed in awesome-claude-code-workflows](https://github.com/ithiria894/awesome-claude-code-workflows) · [Community discussion](https://github.com/gmickel/flow-next/issues/96)

</details>

## If you're an agent

Follow the instructions in the project you're working on. This repository's `AGENTS.md` and `CLAUDE.md` are for developing the plugins themselves.

- **One** · Pass the request to the [Flow skill](plugins/flow/skills/flow/SKILL.md). For unattended runs, read the [terminal line](https://flow-next.dev/one/the-terminal-line/) before choosing the next action.
- **Classic** · Run `/flow-next:setup` once. Pass the request verbatim to `/flow-next:flow`. See [For agents](https://flow-next.dev/for-agents/) for host commands, consent and verdicts.

## Where to read more

| [Flow-Next One](https://flow-next.dev/one/) | [Flow-Next Classic](https://flow-next.dev/introduction/) |
| --- | --- |
| [Common flows](https://flow-next.dev/one/common-flows/) · [Cookbook](https://flow-next.dev/one/cookbook/) | [Choosing your route](https://flow-next.dev/choosing-your-route/) · [Skills](https://flow-next.dev/skills/) |
| [Models and orchestration](https://flow-next.dev/one/models-and-orchestration/) | [Model routing](https://flow-next.dev/guides/model-routing/) · [Review backends](https://flow-next.dev/reference/review-backends/) |
| [Running unattended](https://flow-next.dev/one/running-unattended/) · [Goals](https://flow-next.dev/one/goals/) | [Going autonomous](https://flow-next.dev/autonomy/going-autonomous/) · [For teams](https://flow-next.dev/guides/for-teams/) |
| [Commands by host](https://flow-next.dev/one/commands-by-host/) · [FAQ](https://flow-next.dev/one/faq/) | [Configuration](https://flow-next.dev/flowctl/configuration/) · [CLI reference](https://flow-next.dev/flowctl/cli-reference/) · [Regulated environments](https://flow-next.dev/guides/regulated-environments/) |
| [One 1.0.0](https://github.com/gmickel/flow-next/tree/flow-v1.0.0) · [Plugin](plugins/flow/README.md) | [Release highlights](https://flow-next.dev/releases/changelog/) · [Full changelog](CHANGELOG.md) · [Runtime docs](plugins/flow-next/docs/README.md) |

## License

[MIT](LICENSE) · [Contributing](CONTRIBUTING.md) · [CI](https://github.com/gmickel/flow-next/actions) · [Sponsor this project](https://github.com/sponsors/gmickel)

Made by [Gordon Mickel](https://x.com/gmickel) · [mickel.tech](https://mickel.tech) · [gordon@mickel.tech](mailto:gordon@mickel.tech)
