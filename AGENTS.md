# Flow-Next Agent development entry point

Using Flow-Next in another project rather than changing it? This file does not
apply; read [For agents](https://flow-next.dev/for-agents/) instead.

Read [the shared development policy](agent_docs/project.md) before repository
work. It owns architecture, source ownership, verification, and delivery rules.
This file owns host guidance only; keep common rules in that policy.

When changing shipped skills, agents, references or platform behaviour, also read
[adding-skills.md](agent_docs/adding-skills.md).

Use the Flow skill for development work in this repository.

## Host guidance

Classic's `$flow-next-<name>` skills, and their equivalents on other hosts, if
installed, are the product under development here, not this repository's
workflow; do not run them to do work in this repository.
Use the current harness's actual tool interfaces. Canonical product prose may
use Claude names because the Codex mirror is generated; that is not an
instruction to call unavailable tools in this development session.

## Model routing

These are preferences, not facts about this session's model or available tools.
Explicit user routing wins. Verify availability through the active harness.

For an OpenAI-family writer, prefer a reachable Claude-family reviewer. Do not
reuse the Claude entry point's OpenAI-family reviewer preference as an
independent-family reviewer here. No reviewer model is pinned in this entry
point: resolve an explicit reachable cross-family reviewer before dispatch.

Reviews focus on overengineering, slop and YAGNI, and on whether a change to a skill's
contract also updates that skill's checklist in `agent_docs/conduct/`.

Review runs in a fresh context, in a tool-enforced read-only or sandboxed mode,
from another model family. If no cross-family reviewer is reachable, stop and
say so; never review in the same family or substitute a reviewer silently. For
implementation and scouting, an unreachable preference falls back to the
session model with one notice. Escalate an inadequate cheaper implementation
within the authorized scope.
