---
title: "MergeFoundry reads only Flow-Next One state, never Classic's spec JSON files"
date: "2026-12-15"
track: "knowledge"
category: "decisions"
module: "port"
tags: ["mergefoundry", "port", "flow-next-one", "classic"]
author: "chat"
session: "s-146"
applies_when: "MergeFoundry reads only Flow-Next One state, never Classic's spec JSON files"
---

MergeFoundry works only with Flow-Next One. It does not read Classic's per-spec JSON files (`.flow/specs/<id>.json`), `.flow/tasks/`, receipts or other Classic state, so deleting them in a port cannot break MergeFoundry. The maintainer confirmed this during this repository's port to One (2026-12-15).

**Why:** the port builder could not check MergeFoundry's source on this machine and flagged the JSON deletion as a risk.

**How to apply:** in a Classic-to-One port, do not keep Classic state files for MergeFoundry's sake. It does read `.flow/memory/` for project memory, so that stays.
