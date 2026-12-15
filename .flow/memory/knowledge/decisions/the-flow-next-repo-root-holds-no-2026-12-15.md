---
title: "The flow-next repo root holds no Classic-era files that One reads"
date: "2026-12-15"
track: "knowledge"
category: "decisions"
module: "repo layout"
tags: ["flow-next-one", "port", "SPEC.md", "STRATEGY.md", "GLOSSARY.md"]
author: "chat"
session: "s-146"
applies_when: "The flow-next repo root holds no Classic-era files that One reads"
---

When this repository's own development moved to Flow-Next One (2026-12-15), the maintainer decided that nothing Classic-era may stay at the repo root if One reads it or it would steer a One session: no root SPEC.md (One's spec playbook uses a root SPEC.md in place of its own template), no Classic STRATEGY.md or GLOSSARY.md (One's spec playbook reads a root STRATEGY.md and any repo glossary, and raises conflicts against them), and no Classic workflow routing in CLAUDE.md or AGENTS.md. Classic's reference material lives under plugins/flow-next/ (the port moved STRATEGY.md and GLOSSARY.md to plugins/flow-next/docs/).

**Why:** stale Classic templates, direction and vocabulary silently reshape One specs and sessions in this repo.

**How to apply:** before adding or restoring a root-level doc, check whether One reads it (the Flow skill's spec playbook: root SPEC.md, STRATEGY.md, any glossary; plus CLAUDE.md/AGENTS.md). Material that only describes Classic belongs under plugins/flow-next/, not at the root.
