# Flow-Next Claude Code development entry point

Using Flow-Next in another project rather than changing it? This file does not
apply; read [For agents](https://flow-next.dev/for-agents/) instead.

Read [the shared development policy](agent_docs/project.md) before repository
work. It owns architecture, source ownership, verification, and delivery rules.
This file owns host guidance only; keep common rules in that policy.

When changing shipped skills, agents, references or platform behaviour, also read
[adding-skills.md](agent_docs/adding-skills.md).

Use the Flow skill for development work in this repository.

## Host guidance

Classic's `flow-next:flow-next-<name>` skills, if installed, are the product
under development here, not this repository's workflow; do not run them to do
work in this repository. Product source uses Claude-native tool names and
Classic invocations as examples; distinguish those from the tools available to
the current development session.

## Model routing

These are preferences, not facts about this session's model or available tools.
Explicit user routing wins. Verify availability through the active harness.

For a Claude-family writer, the maintainer's preferred tiers are:

```text
reviewer: gpt-6.2-sol at medium
implementer: opus-5.5
fast scout: opus-5.5
thinking scout: opus-5.5
```

Reviews focus on overengineering, slop and YAGNI, and on whether a change to a skill's
contract also updates that skill's checklist in `agent_docs/conduct/`.

If this file is read by an OpenAI-family writer, the reviewer preference is not
independent-family review; choose a reachable reviewer from another family.

Review runs in a fresh context, in a tool-enforced read-only or sandboxed mode,
from another model family. If no
cross-family reviewer is reachable, stop and say so; never review in the same
family or substitute a reviewer silently. For implementation and scouting, an
unreachable preference falls back to the session model with one notice.
Escalate an inadequate cheaper implementation within the authorized scope.
