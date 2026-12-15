#!/usr/bin/env python3
"""Select landing specs from immutable GitHub pull request objects."""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from dataclasses import dataclass
from urllib.parse import quote, urlparse


OID_RE = re.compile(r"^[0-9a-fA-F]{40}$")
ENTRY_MODES = {
    "tree": {0o40000},
    "blob": {0o100644, 0o100755, 0o120000},
    "commit": {0o160000},
}

GRAPHQL_QUERY = """
query ($owner: String!, $name: String!, $commit: String!, $flow: String!, $specs: String!, $tasks: String!) {
  repository(owner: $owner, name: $name) {
    nameWithOwner
    databaseId
    commit: object(expression: $commit) {
      __typename
      ... on Commit {
        oid
        tree {
          __typename
          oid
          entries { name type mode oid }
        }
      }
    }
    flow: object(expression: $flow) {
      __typename
      ... on Tree {
        oid
        entries { name type mode oid }
      }
    }
    specs: object(expression: $specs) {
      __typename
      ... on Tree {
        oid
        entries {
          name
          type
          mode
          oid
          object {
            __typename
            oid
            ... on Blob { byteSize isBinary isTruncated text }
          }
        }
      }
    }
    tasks: object(expression: $tasks) {
      __typename
      ... on Tree {
        oid
        entries { name type mode oid }
      }
    }
  }
}
"""


class SelectorError(Exception):
    """GitHub returned data that cannot establish the selection."""


class ReferenceMoved(Exception):
    """A pull request or relevant branch changed during selection."""


@dataclass
class Spec:
    path: str
    oid: str
    data: dict
    has_task_blob: bool = False

    @property
    def spec_id(self) -> str:
        return self.path.removeprefix(".flow/specs/").removesuffix(".json")

    @property
    def is_closed(self) -> bool:
        return self.data.get("status") == "done" and (
            isinstance(self.data.get("retired"), dict) or self.has_task_blob
        )

    def result(self) -> dict:
        return {"id": self.spec_id, "sha": self.oid, "status": self.data["status"]}


class GitHub:
    def __init__(self, hostname: str):
        self.hostname = hostname

    def request(self, args: list[str], label: str) -> dict:
        try:
            process = subprocess.run(
                args,
                check=False,
                capture_output=True,
                text=True,
                encoding="utf-8",
                timeout=60,
            )
        except (OSError, subprocess.TimeoutExpired, UnicodeError) as exc:
            raise SelectorError(f"GitHub API request failed for {label}: {exc}") from exc
        if process.returncode:
            detail = process.stderr.strip() or f"gh exited {process.returncode}"
            raise SelectorError(f"GitHub API request failed for {label}: {detail}")
        try:
            payload = json.loads(process.stdout)
        except json.JSONDecodeError as exc:
            raise SelectorError(f"GitHub API returned invalid JSON for {label}") from exc
        if not isinstance(payload, dict):
            raise SelectorError(f"GitHub API returned an invalid object for {label}")
        return payload

    def api(self, endpoint: str) -> dict:
        return self.request(
            ["gh", "api", "--hostname", self.hostname, "-X", "GET", endpoint],
            endpoint,
        )

    def flow_snapshot(self, repository: str, repository_id: object, commit_oid: str) -> tuple[dict, dict]:
        owner, name = repository.split("/", 1)
        expressions = {
            "commit": commit_oid,
            "flow": f"{commit_oid}:.flow",
            "specs": f"{commit_oid}:.flow/specs",
            "tasks": f"{commit_oid}:.flow/tasks",
        }
        args = ["gh", "api", "--hostname", self.hostname, "graphql", "-f", f"query={GRAPHQL_QUERY}"]
        for field, value in {
            "owner": owner,
            "name": name,
            **expressions,
        }.items():
            args.extend(["-f", f"{field}={value}"])
        payload = self.request(args, f"GraphQL snapshot {repository}@{commit_oid}")
        errors = payload.get("errors")
        if errors is not None and not isinstance(errors, list):
            raise SelectorError("GitHub GraphQL returned malformed errors")
        if errors:
            messages = [item.get("message", "unknown GraphQL error") for item in errors if isinstance(item, dict)]
            detail = "; ".join(str(message) for message in messages) or "unknown GraphQL error"
            raise SelectorError(f"GitHub GraphQL returned errors: {detail}")
        data = payload.get("data")
        if not isinstance(data, dict) or not isinstance(data.get("repository"), dict):
            raise SelectorError("GitHub GraphQL returned no repository data")
        result = data["repository"]
        if not {"nameWithOwner", "databaseId", "commit", "flow", "specs", "tasks"}.issubset(result):
            raise SelectorError("GitHub GraphQL returned an incomplete repository response")
        name_with_owner = result.get("nameWithOwner")
        if not isinstance(name_with_owner, str) or name_with_owner.casefold() != repository.casefold():
            raise SelectorError(f"GitHub GraphQL returned the wrong repository for {repository}")
        actual_repository_id = result.get("databaseId")
        if (
            not isinstance(actual_repository_id, int)
            or isinstance(actual_repository_id, bool)
            or str(actual_repository_id) != str(repository_id)
        ):
            raise SelectorError(f"GitHub GraphQL returned the wrong repository ID for {repository}")
        commit = result.get("commit")
        if not isinstance(commit, dict) or commit.get("__typename") != "Commit":
            raise SelectorError(f"GitHub did not resolve commit {commit_oid}")
        if require_oid(commit.get("oid"), "GraphQL commit") != commit_oid.lower():
            raise SelectorError(f"GitHub returned the wrong commit object for {commit_oid}")
        root = commit.get("tree")
        root_entries = tree_entries(root, None, "commit root tree")
        flow_entry = root_entries.get(".flow")
        aliases = (result["flow"], result["specs"], result["tasks"])
        if flow_entry is None:
            if any(value is not None for value in aliases):
                raise SelectorError("GitHub returned .flow descendants without a .flow directory")
            return {}, {}
        if flow_entry["type"] != "tree":
            raise SelectorError("The .flow path is not a directory")

        flow = aliases[0]
        flow_entries = tree_entries(flow, flow_entry["oid"], ".flow tree")
        spec_entries = directory_entries(aliases[1], flow_entries, "specs", ".flow/specs")
        task_entries = directory_entries(aliases[2], flow_entries, "tasks", ".flow/tasks")
        for name, entry in spec_entries.items():
            if name.endswith(".json") and entry["type"] != "blob":
                raise SelectorError(f"Spec path {name} is not a blob")
        return (
            spec_entries,
            {f".flow/tasks/{name}": entry for name, entry in task_entries.items()},
        )


def require_oid(value: object, label: str) -> str:
    if not isinstance(value, str) or not OID_RE.fullmatch(value):
        raise SelectorError(f"Missing or invalid full object ID for {label}")
    return value.lower()


def tree_entries(tree: object, expected_oid: str | None, label: str) -> dict[str, dict]:
    if not isinstance(tree, dict) or tree.get("__typename") != "Tree":
        raise SelectorError(f"GitHub did not return a tree for {label}")
    tree_oid = require_oid(tree.get("oid"), label)
    if expected_oid is not None and tree_oid != expected_oid.lower():
        raise SelectorError(f"GitHub returned the wrong tree object for {label}")
    entries = tree.get("entries")
    if not isinstance(entries, list):
        raise SelectorError(f"GitHub returned incomplete entries for {label}")
    result = {}
    for entry in entries:
        if not isinstance(entry, dict):
            raise SelectorError(f"GitHub returned an invalid entry in {label}")
        name, kind, mode = entry.get("name"), entry.get("type"), entry.get("mode")
        if not isinstance(name, str) or not name or "/" in name or name in result:
            raise SelectorError(f"GitHub returned an invalid entry name in {label}")
        if not isinstance(kind, str) or kind not in ENTRY_MODES:
            raise SelectorError(f"GitHub returned an invalid entry type or mode in {label}")
        if not isinstance(mode, int) or isinstance(mode, bool):
            raise SelectorError(f"GitHub returned an invalid entry mode in {label}")
        if mode not in ENTRY_MODES[kind]:
            raise SelectorError(f"GitHub returned an invalid mode for {name} in {label}")
        entry["oid"] = require_oid(entry.get("oid"), f"{label} entry {name}")
        result[name] = entry
    return result


def directory_entries(alias: object, parent: dict[str, dict], name: str, label: str) -> dict[str, dict]:
    directory = parent.get(name)
    if directory is None:
        if alias is not None:
            raise SelectorError(f"GitHub returned {label} without a directory entry")
        return {}
    if directory["type"] != "tree":
        raise SelectorError(f"{label} is not a directory")
    return tree_entries(alias, directory["oid"], f"{label} tree")


def load_spec(path: str, entry: dict, *, validate_branch: bool) -> Spec:
    name = path.removeprefix(".flow/specs/")
    blob = entry.get("object")
    if not isinstance(blob, dict) or blob.get("__typename") != "Blob":
        raise SelectorError(f"Spec blob {name} has an unexpected object type")
    entry_oid = require_oid(entry.get("oid"), f"spec {name}")
    if require_oid(blob.get("oid"), f"spec blob {name}") != entry_oid:
        raise SelectorError(f"Spec blob {name} has inconsistent object IDs")
    text = blob.get("text")
    byte_size = blob.get("byteSize")
    if blob.get("isBinary") is not False:
        raise SelectorError(f"Spec blob {name} is binary or has an unknown encoding")
    if blob.get("isTruncated") is not False:
        raise SelectorError(f"Spec blob {name} is truncated or has unknown completeness")
    if not isinstance(text, str) or not isinstance(byte_size, int) or isinstance(byte_size, bool):
        raise SelectorError(f"Spec blob {name} has no complete text")
    try:
        if len(text.encode("utf-8")) != byte_size:
            raise SelectorError(f"Spec blob {name} text does not match its byte size")
        data = json.loads(text)
    except (UnicodeEncodeError, json.JSONDecodeError) as exc:
        raise SelectorError(f"Spec blob {name} has unreadable JSON text") from exc
    if not isinstance(data, dict):
        raise SelectorError(f"Spec blob {name} is not a JSON object")
    spec_id = name.removesuffix(".json")
    if data.get("id") != spec_id:
        raise SelectorError(f"Spec blob {name} has a missing or mismatched id")
    status = data.get("status")
    if not isinstance(status, str) or status not in {"open", "done"}:
        raise SelectorError(f"Spec blob {name} has a missing or invalid status")
    branch_name = data.get("branch_name")
    if validate_branch and branch_name is not None and not isinstance(branch_name, str):
        raise SelectorError(f"Spec blob {name} has an invalid branch_name")
    return Spec(path=f".flow/specs/{name}", oid=entry_oid, data=data)


def load_specs(entries: dict[str, dict]) -> dict[str, Spec]:
    result = {}
    for name, entry in entries.items():
        if not name.endswith(".json"):
            continue
        if entry["type"] != "blob":
            raise SelectorError(f"Spec path {name} is not a blob")
        spec = load_spec(f".flow/specs/{name}", entry, validate_branch=True)
        result[spec.spec_id] = spec
    return result


def repository_name(value: object, label: str) -> tuple[str, object]:
    if not isinstance(value, dict):
        raise SelectorError(f"GitHub did not identify the {label} repository")
    full_name = value.get("full_name")
    repo_id = value.get("id")
    if (
        not isinstance(full_name, str)
        or full_name.count("/") != 1
        or not all(full_name.split("/"))
        or not isinstance(repo_id, (int, str))
        or isinstance(repo_id, bool)
        or repo_id == ""
    ):
        raise SelectorError(f"GitHub returned an invalid {label} repository")
    return full_name, repo_id


def ref_endpoint(repository: str, ref: str) -> str:
    encoded_ref = quote(f"heads/{ref}", safe="/")
    return f"repos/{repository}/git/ref/{encoded_ref}"


def branch_oid(gh: GitHub, repository: str, ref: str, label: str) -> str:
    data = gh.api(ref_endpoint(repository, ref))
    target = data.get("object")
    if data.get("ref") != f"refs/heads/{ref}" or not isinstance(target, dict) or target.get("type") != "commit":
        raise SelectorError(f"GitHub did not return the {label} branch commit")
    return require_oid(target.get("sha"), f"{label} branch")


def task_paths_for(spec_id: str, tasks: dict[str, dict]) -> list[str]:
    prefix = f".flow/tasks/{spec_id}."
    return [path for path in tasks if path.startswith(prefix)]


def task_changes(spec_id: str, head_tasks: dict[str, dict], base_tasks: dict[str, dict]) -> bool:
    for path in task_paths_for(spec_id, head_tasks):
        head_oid = head_tasks[path]["oid"]
        base_entry = base_tasks.get(path)
        if base_entry is None or base_entry["oid"] != head_oid:
            return True
    return False


def pull_snapshot(payload: dict, repo: str, number: int) -> tuple[dict, dict]:
    if payload.get("number") != number:
        raise SelectorError("GitHub returned a different pull request")
    base = payload.get("base")
    head = payload.get("head")
    if not isinstance(base, dict) or not isinstance(head, dict):
        raise SelectorError("GitHub returned incomplete pull request refs")
    base_repo, base_id = repository_name(base.get("repo"), "base")
    head_repo, head_id = repository_name(head.get("repo"), "head")
    if base_repo.casefold() != repo.casefold():
        raise SelectorError("Pull request base repository does not match its URL")
    head_ref, base_ref = head.get("ref"), base.get("ref")
    if not isinstance(head_ref, str) or not head_ref or not isinstance(base_ref, str) or not base_ref:
        raise SelectorError("GitHub returned an invalid pull request branch name")
    head_oid = require_oid(head.get("sha"), "pull request head")
    state = payload.get("state")
    merged_at = payload.get("merged_at")
    if not isinstance(state, str) or state not in {"open", "closed"}:
        raise SelectorError("GitHub returned an invalid pull request state")
    if state == "open" and merged_at is not None:
        raise SelectorError("GitHub returned inconsistent pull request merge state")
    snapshot = {
        "head": {"repo": head_repo, "repo_id": head_id, "ref": head_ref, "sha": head_oid},
        "base": {"repo": base_repo, "repo_id": base_id, "ref": base_ref, "sha": None},
        "state": "merged" if merged_at is not None else state,
    }
    return snapshot, payload


def read_pr(gh: GitHub, repo: str, number: int) -> dict:
    payload = gh.api(f"repos/{repo}/pulls/{number}")
    return pull_snapshot(payload, repo, number)[0]


def validate_expected_snapshot(value: object) -> dict:
    if not isinstance(value, dict) or set(value) != {"head", "base", "state"}:
        raise SelectorError("Expected snapshot has an invalid shape")
    state = value.get("state")
    if not isinstance(state, str) or state not in {"open", "closed", "merged"}:
        raise SelectorError("Expected snapshot has an invalid state")
    refs = {}
    for name in ("head", "base"):
        ref = value.get(name)
        if not isinstance(ref, dict) or set(ref) != {"repo", "repo_id", "ref", "sha"}:
            raise SelectorError(f"Expected snapshot has an invalid {name} ref")
        repository, repository_id = repository_name(
            {"full_name": ref.get("repo"), "id": ref.get("repo_id")}, name
        )
        branch = ref.get("ref")
        if not isinstance(branch, str) or not branch:
            raise SelectorError(f"Expected snapshot has an invalid {name} branch")
        sha = ref.get("sha")
        if name == "head" or sha is not None:
            sha = require_oid(sha, f"expected {name} snapshot")
        refs[name] = {"repo": repository, "repo_id": repository_id, "ref": branch, "sha": sha}
    return {**refs, "state": value["state"]}


def select(gh: GitHub, repo: str, number: int, expected_snapshot: dict | None = None) -> dict:
    if expected_snapshot is not None:
        expected_snapshot = validate_expected_snapshot(expected_snapshot)
    snapshot = read_pr(gh, repo, number)
    if expected_snapshot is not None:
        expected_pr = {
            **expected_snapshot,
            "base": {**expected_snapshot["base"], "sha": None},
        }
        if snapshot != expected_pr:
            return {"verdict": "RESOLVING", "reason": "pull request refs changed", "snapshot": snapshot}
        expected_base_oid = expected_snapshot["base"]["sha"]
        if expected_base_oid is not None:
            snapshot["base"]["sha"] = branch_oid(
                gh, snapshot["base"]["repo"], snapshot["base"]["ref"], "base"
            )
            if snapshot != expected_snapshot:
                return {"verdict": "RESOLVING", "reason": "pull request or base ref changed", "snapshot": snapshot}
        elif snapshot != expected_snapshot:
            return {"verdict": "RESOLVING", "reason": "pull request refs changed", "snapshot": snapshot}
        return {
            "verdict": "PASS",
            "reason": "pull request snapshot unchanged",
            "snapshot": snapshot,
            "unchanged": True,
        }
    if snapshot["state"] == "closed":
        return {"verdict": "NO_WORK", "reason": "closed unmerged", "snapshot": snapshot}

    head_spec_entries, head_tasks = gh.flow_snapshot(
        snapshot["head"]["repo"], snapshot["head"]["repo_id"], snapshot["head"]["sha"]
    )
    head_specs = load_specs(head_spec_entries)
    branch_matches = sorted(
        spec_id
        for spec_id, spec in head_specs.items()
        if spec.data.get("branch_name") == snapshot["head"]["ref"]
    )
    if branch_matches:
        selected = [head_specs[spec_id] for spec_id in branch_matches]
    elif not head_specs:
        selected = []
    else:
        base_repo = snapshot["base"]["repo"]
        base_ref = snapshot["base"]["ref"]
        base_oid = branch_oid(gh, base_repo, base_ref, "base")
        snapshot["base"]["sha"] = base_oid
        base_spec_entries, base_tasks = gh.flow_snapshot(
            base_repo, snapshot["base"]["repo_id"], base_oid
        )
        candidates = []
        for spec_id, spec in head_specs.items():
            changed = task_changes(spec_id, head_tasks, base_tasks)
            if spec.data["status"] != "done":
                if changed:
                    candidates.append(spec)
                continue
            retired = isinstance(spec.data.get("retired"), dict)
            if not retired and not changed:
                continue
            base_path = f".flow/specs/{spec_id}.json"
            base_entry = base_spec_entries.get(f"{spec_id}.json")
            if base_entry is None:
                candidates.append(spec)
                continue
            base_spec = load_spec(base_path, base_entry, validate_branch=False)
            if base_spec.data["status"] != "done":
                candidates.append(spec)
        selected = candidates

    for spec in selected:
        spec.has_task_blob = any(
            path.endswith(".json") and entry["type"] == "blob"
            for path, entry in head_tasks.items()
            if path.startswith(f".flow/tasks/{spec.spec_id}.")
        )
    open_ids = sorted(spec.spec_id for spec in selected if not spec.is_closed)
    final_snapshot = read_pr(gh, repo, number)
    if not branch_matches and head_specs:
        final_snapshot["base"]["sha"] = branch_oid(
            gh, final_snapshot["base"]["repo"], final_snapshot["base"]["ref"], "base"
        )
    if final_snapshot != snapshot:
        raise ReferenceMoved("pull request or a relevant branch moved during spec selection")
    selected_records = [spec.result() for spec in sorted(selected, key=lambda item: item.spec_id)]
    return {
        "verdict": "BLOCKED" if open_ids else "PASS",
        "reason": "work not finished" if open_ids else "spec selection complete",
        "snapshot": snapshot,
        "selected": selected_records,
        "open_spec_ids": open_ids,
    }


def parse_url(value: str) -> tuple[str, str, int]:
    parsed = urlparse(value)
    parts = [part for part in parsed.path.split("/") if part]
    if parsed.scheme not in {"http", "https"} or not parsed.hostname or len(parts) != 4 or parts[2] != "pull":
        raise SelectorError("Expected a GitHub pull request URL")
    if not parts[3].isdigit():
        raise SelectorError("Pull request URL has an invalid number")
    return parsed.hostname, f"{parts[0]}/{parts[1]}", int(parts[3])


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", required=True, help="the exact named pull request URL")
    parser.add_argument("--expected-snapshot", help="snapshot JSON from an earlier selector run")
    args = parser.parse_args(argv)
    try:
        hostname, repo, number = parse_url(args.url)
        expected = None
        if args.expected_snapshot is not None:
            if not args.expected_snapshot:
                raise SelectorError("Expected snapshot must not be empty")
            expected = json.loads(args.expected_snapshot)
        result = select(GitHub(hostname), repo, number, expected_snapshot=expected)
    except ReferenceMoved as exc:
        result = {"verdict": "RESOLVING", "reason": str(exc)}
    except (SelectorError, json.JSONDecodeError) as exc:
        result = {"verdict": "NEEDS_HUMAN", "reason": str(exc)}
    print(json.dumps(result, sort_keys=True, separators=(",", ":")))
    return 0 if result.get("verdict") in {"PASS", "BLOCKED", "NO_WORK", "RESOLVING"} else 1


if __name__ == "__main__":
    sys.exit(main())
