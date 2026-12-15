"""Regression tests for the GitHub-backed land spec selector."""

from __future__ import annotations

import contextlib
import copy
import hashlib
import io
import json
import subprocess
import unittest
from collections import defaultdict, deque
from pathlib import Path
import sys
from unittest.mock import patch

SELECTOR = Path(__file__).resolve().parents[1] / "skills" / "flow-next-land" / "select_specs.py"
sys.path.insert(0, str(SELECTOR.parent))
import select_specs


def oid(letter: str) -> str:
    return letter * 40


def as_oid(value: str) -> str:
    return value if len(value) == 40 else oid(value)


def tree_oid(commit: str, name: str) -> str:
    return hashlib.sha1(f"{commit}:{name}".encode("ascii")).hexdigest()


def spec_blob(spec_id: str, status: str, branch: str | None = None, **fields) -> dict:
    return {"id": spec_id, "status": status, "branch_name": branch, **fields}


def pull(
    head_sha: str,
    *,
    head_repo: str = "julie/fork",
    head_ref: str = "feature",
    base_sha: str = "e",
) -> dict:
    return {
        "number": 7,
        "state": "open",
        "merged_at": None,
        "base": {
            "repo": {"full_name": "owner/project", "id": 10},
            "ref": "main",
            "sha": oid(base_sha),
        },
        "head": {
            "repo": {"full_name": head_repo, "id": 20},
            "ref": head_ref,
            "sha": oid(head_sha),
        },
    }


def tree_entry(name: str, sha: str, kind: str = "blob") -> dict:
    return {
        "name": name,
        "type": kind,
        "mode": {"blob": 0o100644, "tree": 0o40000, "commit": 0o160000}[kind],
        "oid": as_oid(sha),
    }


def tree(sha: str, entries: list[dict]) -> dict:
    return {"__typename": "Tree", "oid": sha, "entries": entries}


class FakeGitHub:
    """Serve pull, ref and immutable GraphQL snapshot fixtures."""

    repository_ids = {"owner/project": 10, "julie/fork": 20}

    def __init__(self):
        self.pulls: deque[dict] = deque()
        self.refs: dict[str, deque[dict]] = defaultdict(deque)
        self.snapshots: dict[tuple[str, str], dict] = {}
        self.graphql_responses: deque[dict] = deque()
        self.calls: list[list[str]] = []

    def add_ref(self, repository: str, ref: str, sha: str) -> None:
        endpoint = f"repos/{repository}/git/ref/heads/{ref}"
        self.refs[endpoint].append(
            {"ref": f"refs/heads/{ref}", "object": {"type": "commit", "sha": oid(sha)}}
        )

    def add_pr_reads(self, *values: dict) -> None:
        self.pulls.extend(values)

    def add_snapshot(
        self,
        repository: str,
        commit: str,
        specs: list[tuple[str, str, dict]],
        tasks: list[tuple[str, str, str]],
        *,
        include_flow: bool = True,
        include_specs: bool = True,
        include_tasks: bool = True,
    ) -> None:
        root_oid = tree_oid(commit, "root")
        flow_oid = tree_oid(commit, ".flow")
        specs_oid = tree_oid(commit, ".flow/specs")
        tasks_oid = tree_oid(commit, ".flow/tasks")
        root_entries = [tree_entry(".flow", flow_oid, "tree")] if include_flow else []
        flow_entries = []
        spec_entries = []
        task_entries = []
        for directory, enabled, directory_oid in (
            ("specs", include_specs, specs_oid),
            ("tasks", include_tasks, tasks_oid),
        ):
            if enabled:
                flow_entries.append(tree_entry(directory, directory_oid, "tree"))
        for spec_id, blob_oid, data in specs:
            text = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
            spec_entries.append(
                {
                    **tree_entry(f"{spec_id}.json", oid(blob_oid)),
                    "object": {
                        "__typename": "Blob",
                        "oid": oid(blob_oid),
                        "byteSize": len(text.encode("utf-8")),
                        "isBinary": False,
                        "isTruncated": False,
                        "text": text,
                    },
                }
            )
        for path, task_oid, kind in tasks:
            task_name = path.removeprefix(".flow/tasks/")
            task_entries.append(tree_entry(task_name, oid(task_oid), kind))
        root = tree(root_oid, root_entries)
        flow = tree(flow_oid, flow_entries) if include_flow else None
        spec_tree = tree(specs_oid, spec_entries) if include_flow and include_specs else None
        task_tree = tree(tasks_oid, task_entries) if include_flow and include_tasks else None
        self.snapshots[(repository, commit)] = {
            "data": {
                "repository": {
                    "nameWithOwner": repository,
                    "databaseId": self.repository_ids[repository],
                    "commit": {"__typename": "Commit", "oid": commit, "tree": root},
                    "flow": flow,
                    "specs": spec_tree,
                    "tasks": task_tree,
                }
            }
        }

    def run(self, args, **kwargs):
        self.calls.append(args)
        if "graphql" in args:
            fields = {
                argument.split("=", 1)[0]: argument.split("=", 1)[1]
                for index, flag in enumerate(args[:-1])
                if flag == "-f"
                for argument in [args[index + 1]]
            }
            if self.graphql_responses:
                payload = self.graphql_responses.popleft()
            else:
                repository = f"{fields['owner']}/{fields['name']}"
                payload = self.snapshots[(repository, fields["commit"])]
            return subprocess.CompletedProcess(args, 0, json.dumps(payload), "")
        endpoint = args[args.index("GET") + 1]
        try:
            if endpoint == "repos/owner/project/pulls/7":
                response = self.pulls.popleft()
            elif "/git/ref/" in endpoint:
                response = self.refs[endpoint].popleft()
            else:
                return subprocess.CompletedProcess(args, 1, "", f"unexpected endpoint {endpoint}")
        except (KeyError, IndexError):
            return subprocess.CompletedProcess(args, 1, "", f"missing fixture for {endpoint}")
        return subprocess.CompletedProcess(args, 0, json.dumps(response), "")

    def graphql_calls(self) -> list[list[str]]:
        return [call for call in self.calls if "graphql" in call]


def run_selector_args(gh: FakeGitHub, args: list[str]) -> dict:
    stdout = io.StringIO()
    with patch.object(select_specs.subprocess, "run", gh.run), contextlib.redirect_stdout(stdout):
        code = select_specs.main(args)
    result = json.loads(stdout.getvalue())
    result["_exit_code"] = code
    return result


def run_selector(gh: FakeGitHub, expected: dict | None = None) -> dict:
    args = ["--url", "https://github.com/owner/project/pull/7"]
    if expected is not None:
        args.extend(["--expected-snapshot", json.dumps(expected)])
    return run_selector_args(gh, args)


def snapshot(repo_sha: str = "a", base_sha: str | None = None) -> dict:
    return {
        "head": {"repo": "julie/fork", "repo_id": 20, "ref": "feature", "sha": oid(repo_sha)},
        "base": {"repo": "owner/project", "repo_id": 10, "ref": "main", "sha": None if base_sha is None else oid(base_sha)},
        "state": "open",
    }


class LandGitHubSpecSelectorTest(unittest.TestCase):
    def configure_pull(self, gh: FakeGitHub, head: str = "a", **kwargs) -> None:
        gh.add_pr_reads(pull(head, **kwargs), pull(head, **kwargs))

    def test_graphql_reads_head_and_base_once_at_immutable_repository_snapshots(self):
        gh = FakeGitHub()
        self.configure_pull(gh)
        task = ".flow/tasks/fn-17.1.json"
        gh.add_snapshot("julie/fork", oid("a"), [("fn-17", "b", spec_blob("fn-17", "open"))], [(task, "c", "blob")])
        gh.add_ref("owner/project", "main", "d")
        gh.add_ref("owner/project", "main", "d")
        gh.add_snapshot("owner/project", oid("d"), [("fn-17", "e", spec_blob("fn-17", "open"))], [(task, "f", "blob")])

        result = run_selector(gh)

        self.assertEqual(result["verdict"], "BLOCKED")
        self.assertEqual(result["selected"], [{"id": "fn-17", "sha": oid("b"), "status": "open"}])
        calls = gh.graphql_calls()
        self.assertEqual(len(calls), 2)
        fields = [
            {args[index + 1].split("=", 1)[0]: args[index + 1].split("=", 1)[1] for index, flag in enumerate(args[:-1]) if flag == "-f"}
            for args in calls
        ]
        self.assertEqual({(item["owner"], item["name"], item["commit"]) for item in fields}, {
            ("julie", "fork", oid("a")),
            ("owner", "project", oid("d")),
        })
        self.assertFalse(any("/git/trees/" in " ".join(call) or "/git/blobs/" in " ".join(call) for call in gh.calls))

    def test_branch_name_selects_every_match_without_reading_base(self):
        gh = FakeGitHub()
        self.configure_pull(gh, head_ref="topic")
        gh.add_snapshot(
            "julie/fork",
            oid("a"),
            [
                ("fn-20", "b", spec_blob("fn-20", "open", "topic")),
                ("fn-21", "c", spec_blob("fn-21", "done", "topic")),
            ],
            [(".flow/tasks/fn-21.1.json", "d", "blob")],
        )

        result = run_selector(gh)

        self.assertEqual(result["verdict"], "BLOCKED")
        self.assertEqual([item["id"] for item in result["selected"]], ["fn-20", "fn-21"])
        self.assertEqual(len(gh.graphql_calls()), 1)
        self.assertFalse(any("/git/ref/" in " ".join(call) for call in gh.calls))

    def test_task_fallback_uses_base_repository_and_task_object_ids(self):
        gh = FakeGitHub()
        self.configure_pull(gh)
        task = ".flow/tasks/fn-17.1.json"
        gh.add_snapshot("julie/fork", oid("a"), [("fn-17", "b", spec_blob("fn-17", "open", "other"))], [(task, "c", "blob")])
        gh.add_ref("owner/project", "main", "d")
        gh.add_ref("owner/project", "main", "d")
        gh.add_snapshot("owner/project", oid("d"), [("fn-17", "e", spec_blob("fn-17", "open"))], [(task, "c", "blob")])

        unchanged = run_selector(gh)
        self.assertEqual(unchanged["verdict"], "PASS")
        self.assertEqual(unchanged["selected"], [])
        self.assertEqual(len(gh.graphql_calls()), 2)

        gh = FakeGitHub()
        self.configure_pull(gh)
        gh.add_snapshot("julie/fork", oid("a"), [("fn-17", "b", spec_blob("fn-17", "open", "other"))], [(task, "c", "blob")])
        gh.add_ref("owner/project", "main", "d")
        gh.add_ref("owner/project", "main", "d")
        gh.add_snapshot("owner/project", oid("d"), [("fn-17", "e", spec_blob("fn-17", "open"))], [(task, "f", "blob")])

        changed = run_selector(gh)
        self.assertEqual(changed["verdict"], "BLOCKED")
        self.assertEqual([item["id"] for item in changed["selected"]], ["fn-17"])

    def test_completed_fallback_checks_only_the_matching_base_spec_status(self):
        task = ".flow/tasks/fn-17.1.json"
        gh = FakeGitHub()
        self.configure_pull(gh)
        gh.add_snapshot("julie/fork", oid("a"), [("fn-17", "b", spec_blob("fn-17", "done", "other"))], [(task, "c", "blob")])
        gh.add_ref("owner/project", "main", "d")
        gh.add_ref("owner/project", "main", "d")
        gh.add_snapshot("owner/project", oid("d"), [("fn-17", "e", spec_blob("fn-17", "done", 12))], [(task, "f", "blob")])

        unchanged = run_selector(gh)
        self.assertEqual(unchanged["verdict"], "PASS")
        self.assertEqual(unchanged["selected"], [])

        gh = FakeGitHub()
        self.configure_pull(gh)
        gh.add_snapshot("julie/fork", oid("a"), [("fn-17", "b", spec_blob("fn-17", "done", "other"))], [(task, "c", "blob")])
        gh.add_ref("owner/project", "main", "d")
        gh.add_ref("owner/project", "main", "d")
        gh.add_snapshot("owner/project", oid("d"), [("fn-17", "e", spec_blob("fn-17", "open"))], [(task, "f", "blob")])

        changed = run_selector(gh)
        self.assertEqual(changed["verdict"], "PASS")
        self.assertEqual([item["id"] for item in changed["selected"]], ["fn-17"])

    def test_closed_spec_with_task_or_retirement_is_selected_but_unblocked(self):
        gh = FakeGitHub()
        self.configure_pull(gh, head_ref="topic")
        gh.add_snapshot(
            "julie/fork",
            oid("a"),
            [
                ("fn-16", "b", spec_blob("fn-16", "done", "topic")),
                ("fn-16-retired", "f", spec_blob("fn-16-retired", "done", "topic", retired={"reason": "superseded"})),
            ],
            [(".flow/tasks/fn-16.1.json", "c", "blob")],
        )

        result = run_selector(gh)

        self.assertEqual(result["verdict"], "PASS")
        self.assertEqual([item["id"] for item in result["selected"]], ["fn-16", "fn-16-retired"])
        self.assertEqual(result["open_spec_ids"], [])

    def test_absent_flow_and_missing_flow_directories_are_empty_selections(self):
        for options in ({"include_flow": False}, {"include_specs": False, "include_tasks": False}):
            with self.subTest(options=options):
                gh = FakeGitHub()
                self.configure_pull(gh)
                gh.add_snapshot("julie/fork", oid("a"), [], [], **options)

                result = run_selector(gh)

                self.assertEqual(result["verdict"], "PASS")
                self.assertEqual(result["selected"], [])
                self.assertIsNone(result["snapshot"]["base"]["sha"])
                self.assertEqual(len(gh.graphql_calls()), 1)
                self.assertFalse(any("/git/ref/" in " ".join(call) for call in gh.calls))

    def test_missing_one_flow_directory_is_empty_when_confirmed_by_parent_tree(self):
        gh = FakeGitHub()
        self.configure_pull(gh)
        gh.add_snapshot("julie/fork", oid("a"), [], [], include_tasks=False)

        result = run_selector(gh)

        self.assertEqual(result["verdict"], "PASS")
        self.assertEqual(result["selected"], [])

    def test_incomplete_or_inconsistent_graphql_evidence_fails_closed(self):
        gh = FakeGitHub()
        self.configure_pull(gh)
        gh.add_snapshot("julie/fork", oid("a"), [], [])
        fixture = gh.snapshots[("julie/fork", oid("a"))]
        gh.graphql_responses.append({**copy.deepcopy(fixture), "errors": [{"message": "partial result"}]})
        self.assertEqual(run_selector(gh)["verdict"], "NEEDS_HUMAN")

        gh = FakeGitHub()
        self.configure_pull(gh)
        gh.add_snapshot("julie/fork", oid("a"), [], [])
        fixture = copy.deepcopy(gh.snapshots[("julie/fork", oid("a"))])
        fixture["errors"] = 1
        gh.graphql_responses.append(fixture)
        self.assertEqual(run_selector(gh)["verdict"], "NEEDS_HUMAN")

        gh = FakeGitHub()
        self.configure_pull(gh)
        gh.add_snapshot("julie/fork", oid("a"), [], [])
        fixture = copy.deepcopy(gh.snapshots[("julie/fork", oid("a"))])
        del fixture["data"]["repository"]["tasks"]
        gh.graphql_responses.append(fixture)
        self.assertEqual(run_selector(gh)["verdict"], "NEEDS_HUMAN")

        for field, invalid in (
            ("nameWithOwner", None),
            ("nameWithOwner", "other/repository"),
            ("databaseId", 10),
            ("commit", {"__typename": "Blob"}),
            ("commit", {"__typename": "Commit", "oid": oid("z"), "tree": {}}),
        ):
            with self.subTest(field=field):
                gh = FakeGitHub()
                self.configure_pull(gh)
                gh.add_snapshot("julie/fork", oid("a"), [], [])
                fixture = copy.deepcopy(gh.snapshots[("julie/fork", oid("a"))])
                fixture["data"]["repository"][field] = invalid
                gh.graphql_responses.append(fixture)
                self.assertEqual(run_selector(gh)["verdict"], "NEEDS_HUMAN")

    def test_missing_or_mismatched_flow_and_task_entries_are_not_absence(self):
        gh = FakeGitHub()
        self.configure_pull(gh)
        gh.add_snapshot("julie/fork", oid("a"), [], [])
        fixture = copy.deepcopy(gh.snapshots[("julie/fork", oid("a"))])
        fixture["data"]["repository"]["flow"] = None
        gh.graphql_responses.append(fixture)
        self.assertEqual(run_selector(gh)["verdict"], "NEEDS_HUMAN")

        gh = FakeGitHub()
        self.configure_pull(gh)
        gh.add_snapshot("julie/fork", oid("a"), [], [])
        fixture = copy.deepcopy(gh.snapshots[("julie/fork", oid("a"))])
        fixture["data"]["repository"]["tasks"]["oid"] = oid("z")
        gh.graphql_responses.append(fixture)
        self.assertEqual(run_selector(gh)["verdict"], "NEEDS_HUMAN")

        gh = FakeGitHub()
        self.configure_pull(gh)
        gh.add_snapshot("julie/fork", oid("a"), [], [])
        fixture = copy.deepcopy(gh.snapshots[("julie/fork", oid("a"))])
        fixture["data"]["repository"]["specs"]["entries"] = [tree_entry("fn-18.json", "b", "tree")]
        gh.graphql_responses.append(fixture)
        self.assertEqual(run_selector(gh)["verdict"], "NEEDS_HUMAN")

    def test_binary_null_truncated_oversized_and_malformed_spec_blobs_fail_closed(self):
        mutations = (
            lambda blob: blob.update(isBinary=True),
            lambda blob: blob.update(text=None),
            lambda blob: blob.update(isTruncated=True),
            lambda blob: blob.update(byteSize=blob["byteSize"] + 1),
            lambda blob: blob.update(text="{"),
            lambda blob: blob.update(__typename="Tree"),
            lambda blob: blob.update(oid=oid("z")),
        )
        for mutate in mutations:
            with self.subTest(mutation=mutate):
                gh = FakeGitHub()
                self.configure_pull(gh)
                gh.add_snapshot("julie/fork", oid("a"), [("fn-18", "b", spec_blob("fn-18", "done"))], [])
                fixture = copy.deepcopy(gh.snapshots[("julie/fork", oid("a"))])
                mutate(fixture["data"]["repository"]["specs"]["entries"][0]["object"])
                gh.graphql_responses.append(fixture)
                self.assertEqual(run_selector(gh)["verdict"], "NEEDS_HUMAN")

    def test_task_entries_need_valid_types_modes_and_oids(self):
        gh = FakeGitHub()
        self.configure_pull(gh)
        gh.add_snapshot("julie/fork", oid("a"), [], [(".flow/tasks/fn-18.1.json", "b", "blob")])
        fixture = copy.deepcopy(gh.snapshots[("julie/fork", oid("a"))])
        fixture["data"]["repository"]["tasks"]["entries"][0]["oid"] = "bad"
        gh.graphql_responses.append(fixture)

        self.assertEqual(run_selector(gh)["verdict"], "NEEDS_HUMAN")

    def test_head_or_base_movement_during_selection_returns_resolving(self):
        gh = FakeGitHub()
        gh.add_pr_reads(pull("a"), pull("f"))
        gh.add_snapshot("julie/fork", oid("a"), [], [])
        self.assertEqual(run_selector(gh)["verdict"], "RESOLVING")

        gh = FakeGitHub()
        gh.add_pr_reads(pull("a"), pull("a"))
        gh.add_snapshot("julie/fork", oid("a"), [("fn-19", "b", spec_blob("fn-19", "open"))], [(".flow/tasks/fn-19.1.json", "c", "blob")])
        gh.add_ref("owner/project", "main", "d")
        gh.add_snapshot("owner/project", oid("d"), [], [])
        gh.add_ref("owner/project", "main", "f")
        self.assertEqual(run_selector(gh)["verdict"], "RESOLVING")

    def test_expected_snapshot_empty_malformed_unchanged_and_moved_cases(self):
        args = ["--url", "https://github.com/owner/project/pull/7", "--expected-snapshot"]
        for value in ("{", json.dumps({"head": {}, "base": {}, "state": "open"}), json.dumps({"head": {}, "base": {"repo": "owner/project", "repo_id": 10, "ref": "main"}, "state": []})):
            with self.subTest(value=value):
                gh = FakeGitHub()
                self.assertEqual(run_selector_args(gh, args + [value])["verdict"], "NEEDS_HUMAN")
                self.assertEqual(gh.calls, [])

        gh = FakeGitHub()
        self.configure_pull(gh)
        gh.add_ref("owner/project", "main", "d")
        expected = snapshot(base_sha="d")
        result = run_selector(gh, expected)
        self.assertEqual(result["verdict"], "PASS")
        self.assertTrue(result["unchanged"])
        self.assertEqual(result["snapshot"], expected)
        self.assertFalse(gh.graphql_calls())

        gh = FakeGitHub()
        gh.add_pr_reads(pull("f"))
        self.assertEqual(run_selector(gh, expected)["verdict"], "RESOLVING")
        self.assertFalse(gh.graphql_calls())

    def test_expected_snapshot_without_base_sha_key_is_malformed(self):
        expected = snapshot()
        del expected["base"]["sha"]
        gh = FakeGitHub()
        result = run_selector(gh, expected)
        self.assertEqual(result["verdict"], "NEEDS_HUMAN")
        self.assertEqual(gh.calls, [])

    def test_explicit_empty_expected_snapshot_does_not_run_full_selection(self):
        gh = FakeGitHub()
        self.configure_pull(gh)
        gh.add_snapshot("julie/fork", oid("a"), [], [])
        result = run_selector_args(
            gh,
            ["--url", "https://github.com/owner/project/pull/7", "--expected-snapshot", ""],
        )
        self.assertEqual(result["verdict"], "NEEDS_HUMAN")
        self.assertEqual(result["_exit_code"], 1)
        self.assertEqual(gh.calls, [])


if __name__ == "__main__":
    unittest.main()
