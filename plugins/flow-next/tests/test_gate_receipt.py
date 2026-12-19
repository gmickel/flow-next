"""Hermetic green-receipt and honor-probe tests for `flowctl gate` (fn-102).

Every assertion drives the production CLI surface (`cmd_gate_receipt` /
`cmd_gate_check`) against a temporary real git repository. Default path is
in-process (fn-119.2 diet: amortize flowctl load + avoid per-call spawn);
PATH-shim cases still subprocess. No network, no package installation, no
shared mutable state across tests.
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from contextlib import redirect_stderr, redirect_stdout
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Optional
from unittest import mock

# fn-139.1: the tracker package sits beside flowctl.py; under a test module
# sys.path[0] is THIS directory, not scripts/, so it would not import.
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))


FLOWCTL_PY = Path(__file__).resolve().parent.parent / "scripts" / "flowctl.py"
COMMAND = "python3 -m unittest discover -s plugins/flow-next/tests -p 'test_gate_*.py' -q"
GATE_ID = "full-gate"

_FLOWCTL_MOD = None
_GATE_TEMPLATE_ROOT: Optional[Path] = None
_GATE_TEMPLATE_REPO: Optional[Path] = None


def _load_flowctl():
    global _FLOWCTL_MOD
    if _FLOWCTL_MOD is None:
        spec = importlib.util.spec_from_file_location("flowctl_gate_under_test", FLOWCTL_PY)
        mod = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = mod
        spec.loader.exec_module(mod)
        _FLOWCTL_MOD = mod
    return _FLOWCTL_MOD


def _pinned_env() -> dict:
    env = dict(os.environ)
    env["GIT_AUTHOR_DATE"] = "2026-01-01T00:00:00Z"
    env["GIT_COMMITTER_DATE"] = "2026-01-01T00:00:00Z"
    return env


def _ensure_gate_template() -> Path:
    """One seeded git repo for the module; tests copytree it (fn-119.2)."""
    global _GATE_TEMPLATE_ROOT, _GATE_TEMPLATE_REPO
    if _GATE_TEMPLATE_REPO is not None:
        return _GATE_TEMPLATE_REPO
    _GATE_TEMPLATE_ROOT = Path(tempfile.mkdtemp(prefix="gate-tmpl-")).resolve()
    repo = _GATE_TEMPLATE_ROOT / "repo"
    repo.mkdir()
    prev = Path.cwd()
    try:
        os.chdir(repo)
        subprocess.run(
            ["git", "init", "-q"], check=True, capture_output=True, env=_pinned_env()
        )
        subprocess.run(
            ["git", "config", "user.email", "gate@example.com"],
            check=True,
            capture_output=True,
            env=_pinned_env(),
        )
        subprocess.run(
            ["git", "config", "user.name", "Gate Test"],
            check=True,
            capture_output=True,
            env=_pinned_env(),
        )
        # Background auto-maintenance drops transient .git lock files that race
        # copytree (seen: macos-latest, objects/maintenance.lock vanished mid-copy).
        subprocess.run(
            ["git", "config", "gc.auto", "0"],
            check=True,
            capture_output=True,
            env=_pinned_env(),
        )
        subprocess.run(
            ["git", "config", "maintenance.auto", "false"],
            check=True,
            capture_output=True,
            env=_pinned_env(),
        )
        path = repo / "src" / "app.py"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("print('seed')\n", encoding="utf-8")
        subprocess.run(
            ["git", "add", "-A"], check=True, capture_output=True, env=_pinned_env()
        )
        subprocess.run(
            ["git", "commit", "-qm", "seed"],
            check=True,
            capture_output=True,
            env=_pinned_env(),
        )
    finally:
        os.chdir(prev)
    _GATE_TEMPLATE_REPO = repo
    return repo


class GateReceiptHarness(unittest.TestCase):
    """Temporary git repo with helpers that invoke the public CLI wire.

    Carries NO test_* methods - concrete test classes inherit it so unittest
    discovery never runs a shared case twice (PR #213 P3).

    Module-level seeded template is copytree'd per test (fn-119.2): one
    `git init` + seed commit for the file, not one per method.
    """

    @classmethod
    def setUpClass(cls) -> None:
        cls.flowctl = _load_flowctl()
        _ensure_gate_template()

    def setUp(self) -> None:
        parent = Path(tempfile.mkdtemp(prefix="gate-case-")).resolve()
        self._tmpdir_parent = parent
        self.tmpdir = parent / "repo"
        shutil.copytree(
            _ensure_gate_template(),
            self.tmpdir,
            ignore=shutil.ignore_patterns("*.lock"),
        )
        self.prev_cwd = Path.cwd()
        os.chdir(self.tmpdir)

    def tearDown(self) -> None:
        os.chdir(self.prev_cwd)
        shutil.rmtree(self._tmpdir_parent, ignore_errors=True)

    def _git(self, *args: str) -> str:
        result = subprocess.run(
            ["git"] + list(args),
            cwd=self.tmpdir,
            capture_output=True,
            text=True,
            check=True,
            env=_pinned_env(),
        )
        return result.stdout.strip()

    def _commit(self, rel: str, content: str, message: str) -> str:
        path = self.tmpdir / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
        self._git("add", "-A")
        self._git("commit", "-qm", message)
        return self._git("rev-parse", "HEAD")

    def _flowctl(
        self, *args: str, cwd: Optional[Path] = None, env: Optional[dict] = None
    ) -> subprocess.CompletedProcess:
        # PATH-shim / custom-env cases need a real subprocess so the shim is
        # visible to child `git` lookups. Everything else runs in-process.
        if env is not None:
            return subprocess.run(
                [sys.executable, str(FLOWCTL_PY), "gate"] + list(args),
                cwd=cwd or self.tmpdir,
                capture_output=True,
                text=True,
                env=env,
            )
        return self._flowctl_inprocess(*args, cwd=cwd or self.tmpdir)

    def _flowctl_inprocess(
        self, *args: str, cwd: Path
    ) -> subprocess.CompletedProcess:
        """Dispatch cmd_gate_* against cwd; capture stdout/stderr + exit code."""
        parser = argparse.ArgumentParser()
        parser.add_argument("gate_cmd")
        parser.add_argument("--gate", dest="gate_id", required=True)
        parser.add_argument("--command", required=True)
        parser.add_argument("--json", action="store_true")
        ns = parser.parse_args(list(args))
        func = (
            self.flowctl.cmd_gate_receipt
            if ns.gate_cmd == "receipt"
            else self.flowctl.cmd_gate_check
        )
        out_buf = io.StringIO()
        err_buf = io.StringIO()
        prev = Path.cwd()
        code = 0
        try:
            os.chdir(cwd)
            with redirect_stdout(out_buf), redirect_stderr(err_buf):
                try:
                    func(ns)
                except SystemExit as exc:
                    raw = 0 if exc.code is None else exc.code
                    code = int(raw)
        finally:
            os.chdir(prev)
        return subprocess.CompletedProcess(
            args=["gate"] + list(args),
            returncode=code,
            stdout=out_buf.getvalue(),
            stderr=err_buf.getvalue(),
        )

    def _receipt(self, gate_id: str = GATE_ID, command: str = COMMAND) -> None:
        result = self._flowctl("receipt", "--gate", gate_id, "--command", command)
        self.assertEqual(result.returncode, 0, result.stderr or result.stdout)

    def _outside_repo(self) -> tuple[Path, Path]:
        """A cwd with NO repository, isolated from whatever sits above tempdir.

        Returns (ceiling, cwd). Pin `GIT_CEILING_DIRECTORIES=ceiling` around
        the probe: git will not climb into the ceiling, and flowctl's
        metadata-presence walk mirrors that boundary, so a stray `.git`
        anywhere above (a real `/tmp/.git` did this on one dev host) cannot
        flip the not-a-repo classification. The directory is removed in
        tearDown with the rest of the case tree.
        """
        ceiling = self._tmpdir_parent / "outside-root"
        cwd = ceiling / "outside"
        cwd.mkdir(parents=True)
        return ceiling, cwd

    def _check(
        self, gate_id: str = GATE_ID, command: str = COMMAND, env: Optional[dict] = None
    ) -> subprocess.CompletedProcess:
        return self._flowctl("check", "--gate", gate_id, "--command", command, env=env)

    def _patched_git_status(self, side_effect):
        """Injectable status-call seam: patch the production module's
        subprocess.run so `git status` invocations hit `side_effect` while
        every other command delegates to the real subprocess.run.

        Returns (context_manager, invoked_list). A PATH shim cannot express
        this on Windows: production resolves `git` via
        `subprocess.run([...], shell=False)`, which CreateProcess maps to
        `git.exe` — a PATH-preceding `git.cmd`/`#!/bin/sh` double is never
        executed (fn-120 R2), so the seam is the cross-platform double and
        `invoked` proves it actually ran.
        """
        real_run = subprocess.run
        invoked: list = []

        def dispatch(cmd, *args, **kwargs):
            if isinstance(cmd, (list, tuple)) and list(cmd[:2]) == ["git", "status"]:
                invoked.append(list(cmd))
                return side_effect(real_run, cmd, *args, **kwargs)
            return real_run(cmd, *args, **kwargs)

        return mock.patch.object(
            self.flowctl.subprocess, "run", side_effect=dispatch
        ), invoked

    def _receipt_path(self, gate_id: str = GATE_ID) -> Path:
        return self.tmpdir / ".flow" / "tmp" / "green-receipts" / f"{self._git('rev-parse', 'HEAD')[:8]}-{gate_id}.json"

    def _rewrite_receipt(self, **updates: object) -> None:
        path = self._receipt_path()
        receipt = json.loads(path.read_text(encoding="utf-8"))
        receipt.update(updates)
        path.write_text(json.dumps(receipt), encoding="utf-8")

    def _receipt_dir(self) -> Path:
        path = self.tmpdir / ".flow" / "tmp" / "green-receipts"
        path.mkdir(parents=True, exist_ok=True)
        return path

    def _write_receipt(
        self,
        head_sha: str,
        *,
        command: str = COMMAND,
        timestamp: Optional[str] = None,
        filename_sha8: Optional[str] = None,
    ) -> Path:
        sha8 = filename_sha8 if filename_sha8 is not None else head_sha[:8]
        path = self._receipt_dir() / f"{sha8}-{GATE_ID}.json"
        path.write_text(
            json.dumps({
                "schema": 1,
                "head_sha": head_sha,
                "gate_id": GATE_ID,
                "command_sha256": hashlib.sha256(command.encode("utf-8")).hexdigest(),
                "timestamp": timestamp or datetime.now(timezone.utc).isoformat(),
            }),
            encoding="utf-8",
        )
        return path


class GateReceiptTestCase(GateReceiptHarness):
    """Base receipt/check contract cases."""

    def test_receipt_round_trip_body_and_path(self) -> None:
        self._receipt()
        path = self._receipt_path()
        self.assertTrue(path.is_file())
        receipt = json.loads(path.read_text(encoding="utf-8"))
        head = self._git("rev-parse", "HEAD")
        self.assertEqual(
            set(receipt),
            {"schema", "head_sha", "gate_id", "command_sha256", "timestamp"},
        )
        self.assertEqual(receipt["schema"], 1)
        self.assertEqual(receipt["head_sha"], head)
        self.assertEqual(receipt["gate_id"], GATE_ID)
        self.assertEqual(
            receipt["command_sha256"],
            hashlib.sha256(COMMAND.encode("utf-8")).hexdigest(),
        )

    def test_check_honors_fresh_matching_clean_receipt(self) -> None:
        self._receipt()
        result = self._check()
        self.assertEqual(result.returncode, 0, result.stderr or result.stdout)
        self.assertIn("HONORED:", result.stdout)

    def test_check_rejects_dirty_tracked_code(self) -> None:
        self._receipt()
        (self.tmpdir / "src" / "app.py").write_text("print('dirty')\n", encoding="utf-8")
        self.assertEqual(self._check().returncode, 1)

    def test_check_rejects_dirty_flow_bin(self) -> None:
        self._receipt()
        path = self.tmpdir / ".flow" / "bin" / "flowctl.py"
        path.parent.mkdir(parents=True)
        path.write_text("dirty\n", encoding="utf-8")
        self.assertEqual(self._check().returncode, 1)

    def test_check_rejects_dirty_flow_config(self) -> None:
        self._receipt()
        path = self.tmpdir / ".flow" / "config.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("{}\n", encoding="utf-8")
        self.assertEqual(self._check().returncode, 1)

    def test_check_ignores_flow_state_outside_bin_and_config(self) -> None:
        self._receipt()
        path = self.tmpdir / ".flow" / "tasks" / "x.md"
        path.parent.mkdir(parents=True)
        path.write_text("state\n", encoding="utf-8")
        self.assertEqual(self._check().returncode, 0)

    def test_check_rejects_moved_head(self) -> None:
        self._receipt()
        self._commit("docs/next.md", "next\n", "next")
        self.assertEqual(self._check().returncode, 1)

    def test_check_rejects_different_command(self) -> None:
        self._receipt()
        self.assertEqual(self._check(command="different command").returncode, 1)

    def test_check_rejects_stale_receipt(self) -> None:
        self._receipt()
        self._rewrite_receipt(
            timestamp=(datetime.now(timezone.utc) - timedelta(hours=25)).isoformat()
        )
        self.assertEqual(self._check().returncode, 1)

    def test_check_rejects_future_receipt(self) -> None:
        self._receipt()
        self._rewrite_receipt(
            timestamp=(datetime.now(timezone.utc) + timedelta(hours=1)).isoformat()
        )
        self.assertEqual(self._check().returncode, 1)

    def test_check_rejects_bad_schema(self) -> None:
        self._receipt()
        self._rewrite_receipt(schema=2)
        self.assertEqual(self._check().returncode, 1)

    def test_check_rejects_malformed_receipt_without_traceback(self) -> None:
        self._receipt()
        self._receipt_path().write_bytes(b"not json")
        result = self._check()
        self.assertEqual(result.returncode, 1)
        self.assertNotIn("Traceback", result.stdout + result.stderr)

    def test_check_rejects_missing_receipts_directory(self) -> None:
        self._receipt()
        shutil.rmtree(self.tmpdir / ".flow" / "tmp" / "green-receipts")
        self.assertEqual(self._check().returncode, 1)

    def test_non_git_repo_check_is_run_and_receipt_is_error(self) -> None:
        ceiling, non_repo = self._outside_repo()
        with mock.patch.dict(os.environ, {"GIT_CEILING_DIRECTORIES": str(ceiling)}):
            check = self._flowctl("check", "--gate", GATE_ID, "--command", COMMAND, cwd=non_repo)
            receipt = self._flowctl("receipt", "--gate", GATE_ID, "--command", COMMAND, cwd=non_repo)
        self.assertEqual(check.returncode, 1, check.stderr or check.stdout)
        self.assertEqual(receipt.returncode, 2, receipt.stderr or receipt.stdout)
        # Classification, not git's wording: outside a repo is the quiet
        # not-a-repo path, never the "metadata present but unusable" error.
        self.assertNotIn("metadata present", receipt.stderr)

    def test_check_rejects_leading_space_flow_lookalike_dirt(self) -> None:
        # A path in a directory literally named " .flow" (leading space) is
        # NOT the ignorable .flow/ state dir. Normalization must preserve the
        # whitespace so the dirt fails the probe (review round 1 fail-open).
        self._receipt()
        path = self.tmpdir / " .flow" / "tasks" / "x.md"
        path.parent.mkdir(parents=True)
        path.write_text("dirt\n", encoding="utf-8")
        result = self._check()
        self.assertEqual(result.returncode, 1, result.stderr or result.stdout)

    def test_check_rejects_extreme_offset_timestamp_without_traceback(self) -> None:
        # Parseable-but-overflowing value: year 1 with a +23:59 offset raises
        # OverflowError in astimezone(); must fail closed, never crash.
        self._receipt()
        self._rewrite_receipt(timestamp="0001-01-01T00:00:00+23:59")
        result = self._check()
        self.assertEqual(result.returncode, 1)
        self.assertNotIn("Traceback", result.stdout + result.stderr)

    def test_check_git_status_failure_is_error_exit_2(self) -> None:
        # A failing `git status` inside a resolvable repo is a real tooling
        # error (exit 2+), not the ordinary run-the-full-gate exit 1. The
        # failing double is injected at the production seam (module
        # subprocess.run) so the case runs on every OS — a PATH shim cannot
        # intercept shell=False `git` lookups on Windows (fn-120 R2).
        self._receipt()

        def failing_status(real_run, cmd, *args, **kwargs):
            return subprocess.CompletedProcess(
                cmd, 128, stdout="", stderr="fatal: injected status failure"
            )

        patcher, invoked = self._patched_git_status(failing_status)
        with patcher:
            result = self._flowctl_inprocess(
                "check", "--gate", GATE_ID, "--command", COMMAND, cwd=self.tmpdir
            )
        self.assertEqual(result.returncode, 2, result.stderr or result.stdout)
        self.assertTrue(invoked, "failing git status double was not invoked")

    def test_gate_id_validation_at_both_boundaries(self) -> None:
        # Batch in-process (fn-119.2): same `_gate_id_is_valid` the CLI uses;
        # avoids 18 subprocess spawns for a pure predicate.
        invalid_ids = ["../x", "a/b", "..\\x", ".", "..", "", "a" * 65, "-x", ".x"]
        for gate_id in invalid_ids:
            self.assertFalse(
                self.flowctl._gate_id_is_valid(gate_id),
                gate_id,
            )
        self.assertTrue(self.flowctl._gate_id_is_valid(GATE_ID))
        # One subprocess smoke each side still exercises the CLI exit-2 path.
        for command in ("receipt", "check"):
            result = self._flowctl(
                command, "--gate", "../x", "--command", COMMAND
            )
            self.assertEqual(result.returncode, 2, result.stderr or result.stdout)


class GateReceiptAncestorWalkTestCase(GateReceiptHarness):

    def test_full_sha_regex_accepts_sha256_object_format(self) -> None:
        # `git init --object-format=sha256` repos have 64-hex HEADs; the walk
        # must not reject their receipts pre-canonicalization.
        import importlib.util
        spec = importlib.util.spec_from_file_location(
            "flowctl_sha_probe", str(FLOWCTL_PY))
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        self.assertIsNotNone(mod.GATE_FULL_SHA_RE.fullmatch("a" * 40))
        self.assertIsNotNone(mod.GATE_FULL_SHA_RE.fullmatch("a" * 64))
        self.assertIsNone(mod.GATE_FULL_SHA_RE.fullmatch("a" * 41))
        self.assertIsNone(mod.GATE_FULL_SHA_RE.fullmatch("HEAD"))

    def test_walk_survives_non_utf8_flow_path(self) -> None:
        # A committed .flow filename with non-UTF-8 bytes must skip the
        # candidate (fail closed), never traceback.
        import os as _os
        self._receipt()
        raw = _os.path.join(str(self.tmpdir), ".flow", "tasks")
        _os.makedirs(raw, exist_ok=True)
        bad = _os.path.join(raw.encode(), b"\xff.md")
        try:
            with open(bad, "wb") as fh:
                fh.write(b"x")
        except (OSError, ValueError):
            self.skipTest("filesystem refuses non-UTF-8 filenames")
        self._git("add", "-A")
        self._git("commit", "-qm", "hostile path")
        result = self._check()
        self.assertIn(result.returncode, (0, 1), result.stderr or result.stdout)
        self.assertNotIn("Traceback", (result.stderr or "") + (result.stdout or ""))

    def test_walk_skips_suffix_colliding_gate_id(self) -> None:
        # "gate" must never honor a "full-gate" receipt even though the glob
        # pattern *-gate.json matches the longer filename; the receipt body's
        # gate_id is the authoritative identity.
        self._receipt(gate_id="full-gate")
        self._commit(".flow/tasks/x.md", "state", "flow-only move")
        result = self._flowctl("check", "--gate", "gate", "--command", COMMAND)
        self.assertEqual(result.returncode, 1, result.stderr or result.stdout)

    """fn-116 ancestor-walk and receipt-retention contract matrix."""

    def test_ancestor_receipt_honors_after_flow_only_commit(self) -> None:
        self._receipt()
        receipt_head = self._git("rev-parse", "HEAD")
        self._commit(".flow/tasks/state.md", "state\n", "flow state")
        result = self._check()
        self.assertEqual(result.returncode, 0, result.stderr or result.stdout)
        self.assertIn(receipt_head[:8], result.stdout)

    def test_walk_filters_command_before_eight_candidate_bound(self) -> None:
        base_timestamp = datetime.now(timezone.utc) - timedelta(minutes=5)
        eligible_head = self._git("rev-parse", "HEAD")
        self._write_receipt(
            eligible_head,
            timestamp=base_timestamp.isoformat(),
        )
        for index in range(8):
            receipt_head = self._commit(
                f".flow/tasks/variant-{index}.md",
                f"state {index}\n",
                f"flow variant {index}",
            )
            self._write_receipt(
                receipt_head,
                command=f"{COMMAND} variant {index}",
                timestamp=(base_timestamp + timedelta(seconds=index + 1)).isoformat(),
            )
        self._commit(".flow/tasks/final.md", "final\n", "final flow state")

        result = self._check()

        self.assertEqual(result.returncode, 0, result.stderr or result.stdout)
        self.assertIn(eligible_head[:8], result.stdout)

    def test_walk_rejects_non_ignored_commit_path(self) -> None:
        self._receipt()
        self._commit("docs/next.md", "next\n", "docs change")
        self.assertEqual(self._check().returncode, 1)

    def test_walk_rejects_diverged_sibling_receipt(self) -> None:
        starting_branch = self._git("branch", "--show-current")
        self._git("checkout", "-qb", "receipt-branch")
        receipt_head = self._commit(".flow/tasks/receipt.md", "receipt\n", "receipt branch")
        self._write_receipt(receipt_head)
        self._git("checkout", "-q", starting_branch)
        self._commit(".flow/tasks/current.md", "current\n", "current branch")
        self.assertEqual(self._check().returncode, 1)

    def test_walk_skips_filename_body_sha_mismatch(self) -> None:
        receipt_head = self._git("rev-parse", "HEAD")
        forged_prefix = "0" * 8 if receipt_head[:8] != "0" * 8 else "1" * 8
        self._write_receipt(receipt_head, filename_sha8=forged_prefix)
        self._commit(".flow/tasks/state.md", "state\n", "flow state")
        self.assertEqual(self._check().returncode, 1)

    def test_corrupt_candidate_does_not_abort_later_valid_candidate(self) -> None:
        self._receipt()
        receipt_head = self._git("rev-parse", "HEAD")
        self._commit(".flow/tasks/state.md", "state\n", "flow state")
        (self._receipt_dir() / f"corrupt-{GATE_ID}.json").write_text("not json", encoding="utf-8")
        result = self._check()
        self.assertEqual(result.returncode, 0, result.stderr or result.stdout)
        self.assertIn(receipt_head[:8], result.stdout)

    def test_walk_skips_symlinked_candidate(self) -> None:
        self._receipt()
        path = self._receipt_path()
        outside = Path(tempfile.mkdtemp()).resolve()
        try:
            target = outside / "receipt.json"
            target.write_text(path.read_text(encoding="utf-8"), encoding="utf-8")
            path.unlink()
            path.symlink_to(target)
            self._commit(".flow/tasks/state.md", "state\n", "flow state")
            self.assertEqual(self._check().returncode, 1)
        finally:
            shutil.rmtree(outside, ignore_errors=True)

    def test_walk_evaluates_only_eight_newest_candidates(self) -> None:
        starting_branch = self._git("branch", "--show-current")
        base_timestamp = datetime.now(timezone.utc) - timedelta(minutes=5)
        eligible_head = self._git("rev-parse", "HEAD")
        self._git("checkout", "-qb", "ineligible-receipts", starting_branch)
        ineligible_heads = []
        for index in range(8):
            receipt_head = self._commit(
                f".flow/tasks/ineligible-{index}.md",
                f"state {index}\n",
                f"ineligible receipt {index}",
            )
            ineligible_heads.append(receipt_head)
        self._git("checkout", "-q", starting_branch)
        self._commit(".flow/tasks/final.md", "final\n", "final flow state")
        self._write_receipt(eligible_head, timestamp=base_timestamp.isoformat())
        for index, receipt_head in enumerate(ineligible_heads):
            self._write_receipt(
                receipt_head,
                timestamp=(base_timestamp + timedelta(seconds=index + 1)).isoformat(),
            )
        self.assertEqual(len(list(self._receipt_dir().glob(f"*-{GATE_ID}.json"))), 9)
        result = self._check()
        self.assertEqual(result.returncode, 1, result.stderr or result.stdout)
        self.assertNotIn(eligible_head[:8], result.stdout)

    def test_walk_tries_next_candidate_after_command_fingerprint_mismatch(self) -> None:
        older_head = self._git("rev-parse", "HEAD")
        self._write_receipt(older_head)
        newer_head = self._commit(".flow/tasks/newer.md", "newer\n", "newer state")
        self._write_receipt(newer_head, command="mismatched command")
        self._commit(".flow/tasks/final.md", "final\n", "final state")
        result = self._check()
        self.assertEqual(result.returncode, 0, result.stderr or result.stdout)
        self.assertIn(older_head[:8], result.stdout)

    def test_walk_tied_timestamps_use_filename_order(self) -> None:
        first_head = self._git("rev-parse", "HEAD")
        self._write_receipt(first_head)
        second_head = self._commit(".flow/tasks/second.md", "second\n", "second state")
        tied_timestamp = datetime.now(timezone.utc).isoformat()
        self._write_receipt(first_head, timestamp=tied_timestamp)
        self._write_receipt(second_head, timestamp=tied_timestamp)
        self._commit(".flow/tasks/final.md", "final\n", "final state")
        result = self._check()
        self.assertEqual(result.returncode, 0, result.stderr or result.stdout)
        self.assertIn(min(first_head[:8], second_head[:8]), result.stdout)

    def test_receipt_prunes_old_receipts_but_keeps_fresh_ones(self) -> None:
        old_head = self._git("rev-parse", "HEAD")
        old_path = self._write_receipt(
            old_head,
            timestamp=(datetime.now(timezone.utc) - timedelta(hours=25)).isoformat(),
        )
        fresh_head = self._commit(".flow/tasks/state.md", "state\n", "flow state")
        fresh_path = self._write_receipt(fresh_head, filename_sha8="ffffffff")
        self._receipt()
        self.assertFalse(old_path.exists())
        self.assertTrue(fresh_path.exists())

    def test_walk_skips_symbolic_head_sha(self) -> None:
        self._write_receipt("HEAD", filename_sha8="HEAD")
        self._commit(".flow/tasks/state.md", "state\n", "flow state")
        self.assertEqual(self._check().returncode, 1)

    def test_walk_skips_abbreviated_head_sha(self) -> None:
        self._write_receipt(self._git("rev-parse", "HEAD")[:8])
        self._commit(".flow/tasks/state.md", "state\n", "flow state")
        self.assertEqual(self._check().returncode, 1)

    def test_walk_skips_non_commit_object_sha(self) -> None:
        tree_sha = self._git("rev-parse", "HEAD^{tree}")
        self._write_receipt(tree_sha)
        self._commit(".flow/tasks/state.md", "state\n", "flow state")
        self.assertEqual(self._check().returncode, 1)

    def test_exact_receipt_ttl_evaluated_after_status(self) -> None:
        """A receipt that ages past 24h during a slow `git status` must reject.

        The delayed double sleeps briefly on `git status`; the receipt is 24h
        minus half that sleep old at launch, so it is fresh at the pre-status
        probe but stale by the post-status verdict. Caching the pre-status age
        would wrongly honor it. The delay is injected at the production seam
        (module subprocess.run) — cross-platform, and `invoked` proves the
        double ran (fn-120 R2). (Sleep kept short for suite wall time; race
        shape unchanged; in-process launch overhead is negligible, so the
        half-sleep margin comfortably covers the pre-status probe.)
        """
        sleep_s = 2.0
        head = self._git("rev-parse", "HEAD")
        almost_stale = (
            datetime.now(timezone.utc)
            - timedelta(hours=24)
            + timedelta(seconds=sleep_s / 2)
        ).isoformat()
        self._write_receipt(head, timestamp=almost_stale)

        def slow_status(real_run, cmd, *args, **kwargs):
            time.sleep(sleep_s)
            return real_run(cmd, *args, **kwargs)

        patcher, invoked = self._patched_git_status(slow_status)
        with patcher:
            result = self._flowctl_inprocess(
                "check", "--gate", GATE_ID, "--command", COMMAND, cwd=self.tmpdir
            )
        self.assertEqual(result.returncode, 1, result.stderr or result.stdout)
        self.assertIn("stale", result.stdout + result.stderr)
        self.assertTrue(invoked, "delayed git status double was not invoked")

    @unittest.skipUnless(hasattr(os, "mkfifo"), "requires POSIX FIFOs")
    def test_walk_skips_fifo_candidate_without_hanging(self) -> None:
        self._receipt()
        receipt_head = self._git("rev-parse", "HEAD")
        self._commit(".flow/tasks/state.md", "state\n", "flow state")
        os.mkfifo(self._receipt_dir() / f"eeeeeeee-{GATE_ID}.json")
        result = self._check()
        self.assertEqual(result.returncode, 0, result.stderr or result.stdout)
        self.assertIn(receipt_head[:8], result.stdout)

    def test_walk_skips_oversized_candidate(self) -> None:
        self._receipt()
        receipt_head = self._git("rev-parse", "HEAD")
        self._commit(".flow/tasks/state.md", "state\n", "flow state")
        oversized = {
            "schema": 1,
            "head_sha": "f" * 40,
            "gate_id": GATE_ID,
            "command_sha256": hashlib.sha256(COMMAND.encode("utf-8")).hexdigest(),
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "padding": "x" * 70000,
        }
        (self._receipt_dir() / f"ffffffff-{GATE_ID}.json").write_text(
            json.dumps(oversized), encoding="utf-8"
        )
        result = self._check()
        self.assertEqual(result.returncode, 0, result.stderr or result.stdout)
        self.assertIn(receipt_head[:8], result.stdout)

    def test_walk_skips_deeply_nested_json_candidate(self) -> None:
        self._receipt()
        receipt_head = self._git("rev-parse", "HEAD")
        self._commit(".flow/tasks/state.md", "state\n", "flow state")
        (self._receipt_dir() / f"dddddddd-{GATE_ID}.json").write_text(
            "[" * 60000 + "]" * 60000, encoding="utf-8"
        )
        result = self._check()
        self.assertEqual(result.returncode, 0, result.stderr or result.stdout)
        self.assertIn(receipt_head[:8], result.stdout)

    @unittest.skipUnless(hasattr(os, "mkfifo"), "requires POSIX FIFOs")
    def test_receipt_prune_survives_hostile_siblings(self) -> None:
        """Prune-on-write must skip FIFOs, nested JSON, and oversized files."""
        receipt_dir = self._receipt_dir()
        os.mkfifo(receipt_dir / "fifo.json")
        (receipt_dir / "nested.json").write_text(
            "[" * 60000 + "]" * 60000, encoding="utf-8"
        )
        (receipt_dir / "oversized.json").write_text(
            json.dumps({"padding": "x" * 70000}), encoding="utf-8"
        )
        old_head = self._git("rev-parse", "HEAD")
        old_path = self._write_receipt(
            old_head,
            filename_sha8="00000000",
            timestamp=(datetime.now(timezone.utc) - timedelta(hours=25)).isoformat(),
        )
        self._receipt()
        self.assertFalse(old_path.exists())
        self.assertTrue(self._receipt_path().exists())


class GateReceiptCompletionRegressionsTestCase(GateReceiptHarness):
    """fn-102 completion-review regressions: full-sha compare, backslash, git errors."""

    def test_check_fails_closed_on_full_head_sha_mismatch_same_path(self) -> None:
        # Rewrite head_sha IN PLACE (path/sha8 unchanged) so the probe reaches
        # the full-SHA comparison rather than missing on the filename lookup.
        self._receipt()
        real_head = self._git("rev-parse", "HEAD")
        forged = real_head[:8] + ("0" * (len(real_head) - 8))
        self.assertNotEqual(forged, real_head)
        self._rewrite_receipt(head_sha=forged)
        result = self._check()
        self.assertEqual(result.returncode, 1, result.stderr or result.stdout)

    @unittest.skipUnless(
        os.name == "posix",
        "literal backslash is a path separator on Windows, not a filename character",
    )
    def test_check_counts_literal_backslash_path_as_dirty(self) -> None:
        # ".flow\tasks\x.md" on POSIX is a root-level FILE whose name contains
        # backslashes; normalization must not alias it into the .flow/ ignore set.
        self._receipt()
        (self.tmpdir / ".flow\\tasks\\x.md").write_text("dirt", encoding="utf-8")
        result = self._check()
        self.assertEqual(result.returncode, 1, result.stderr or result.stdout)

    def test_repo_probe_distinguishes_git_errors_from_not_a_repo(self) -> None:
        # Our branch logic, probed in-process: rev-parse failures whose stderr
        # is NOT "not a git repository" (dubious ownership, corruption,
        # permissions) must surface the "git error:" sentinel that the CLI
        # maps to exit 2+, never the quiet exit-1 "not a git repo" fallback.
        # (git itself reports broken gitdir pointers and unreadable .git dirs
        # as "not a git repository", so those legitimately stay exit 1 - the
        # taxonomy is git's; this pins OUR mapping of everything else.)
        import importlib.util
        from unittest import mock

        spec = importlib.util.spec_from_file_location(
            "flowctl_gate_repo_probe", str(FLOWCTL_PY)
        )
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)

        def fake_run(cmd, **kwargs):
            return subprocess.CompletedProcess(
                cmd, 128, stdout="",
                stderr="fatal: detected dubious ownership in repository at '/x'",
            )

        with mock.patch.object(mod.subprocess, "run", side_effect=fake_run):
            root, head, err = mod._gate_repo_and_head()
        self.assertIsNone(root)
        self.assertTrue(err and err.startswith("git error:"), err)

        # Both phrasings git has used for the absent-repository case. The
        # classification keys on the stable "not a git repository" prefix,
        # never on the tail, so a future rewording does not land here.
        not_a_repo_phrasings = (
            # git <= 2.54
            "fatal: not a git repository (or any of the parent directories): .git",
            # git 2.55
            "fatal: not a git repository (or any parent up to mount point /)\n"
            "Stopping at filesystem boundary (GIT_DISCOVERY_ACROSS_FILESYSTEM not set).",
        )
        # The genuinely-outside case must be probed from a cwd with NO .git
        # on the upward walk up to the ceiling (the presence check is cwd-based).
        ceiling, outside = self._outside_repo()
        for phrasing in not_a_repo_phrasings:
            def fake_run_outside(cmd, _stderr=phrasing, **kwargs):
                return subprocess.CompletedProcess(cmd, 128, stdout="", stderr=_stderr)

            try:
                os.chdir(outside)
                with mock.patch.dict(os.environ, {"GIT_CEILING_DIRECTORIES": str(ceiling)}), \
                        mock.patch.object(mod.subprocess, "run", side_effect=fake_run_outside):
                    root, head, err = mod._gate_repo_and_head()
            finally:
                os.chdir(self.tmpdir)
            self.assertIsNone(root)
            self.assertEqual(err, "not a git repo", phrasing)

    def test_check_broken_git_metadata_exits_2(self) -> None:
        # A .git FILE with an invalid gitdir target: git reports "not a git
        # repository", but metadata EXISTS - our walk detects it and maps to
        # a real error (exit 2+), never the quiet run-full-gates fallback.
        self._receipt()
        git_dir = self.tmpdir / ".git"
        backup = self.tmpdir / ".git-backup"
        git_dir.rename(backup)
        (self.tmpdir / ".git").write_text("gitdir: /nonexistent/broken\n", encoding="utf-8")
        try:
            result = self._check()
            self.assertGreaterEqual(result.returncode, 2, result.stderr or result.stdout)
        finally:
            (self.tmpdir / ".git").unlink()
            backup.rename(git_dir)

    def test_check_dangling_git_symlink_exits_2(self) -> None:
        # .git as a DANGLING symlink: present-but-broken metadata. exists()
        # would follow the link and report absent; lexists must catch it.
        self._receipt()
        git_dir = self.tmpdir / ".git"
        backup = self.tmpdir / ".git-backup"
        git_dir.rename(backup)
        (self.tmpdir / ".git").symlink_to("/nonexistent/broken-target")
        try:
            result = self._check()
            self.assertGreaterEqual(result.returncode, 2, result.stderr or result.stdout)
        finally:
            (self.tmpdir / ".git").unlink()
            backup.rename(git_dir)

    def test_receipt_refuses_symlinked_receipts_dir(self) -> None:
        # A symlinked .flow/tmp would redirect the receipt write outside the
        # workspace - the containment guard must refuse (exit 2), never write.
        outside = Path(tempfile.mkdtemp()).resolve()
        try:
            flow_tmp = self.tmpdir / ".flow" / "tmp"
            flow_tmp.parent.mkdir(parents=True, exist_ok=True)
            if flow_tmp.exists():
                shutil.rmtree(flow_tmp)
            flow_tmp.symlink_to(outside, target_is_directory=True)
            result = self._flowctl("receipt", "--gate", GATE_ID, "--command", COMMAND)
            self.assertGreaterEqual(result.returncode, 2, result.stderr or result.stdout)
            self.assertFalse(list(outside.rglob("*.json")), "receipt escaped the workspace")
            self.assertFalse((outside / "green-receipts").exists(),
                             "mkdir side-effect escaped the workspace before the guard")
        finally:
            shutil.rmtree(outside, ignore_errors=True)

    def test_receipt_refuses_dirty_tree(self) -> None:
        # Gates on a dirty tree exercised HEAD+dirt, not HEAD - the receipt
        # must be refused (exit 1, nothing written). Ignore-set dirt (.flow
        # scratch) does not block.
        (self.tmpdir / "src" / "app.py").write_text("print('dirty')\n", encoding="utf-8")
        result = self._flowctl("receipt", "--gate", GATE_ID, "--command", COMMAND)
        self.assertEqual(result.returncode, 1, result.stderr or result.stdout)
        self.assertFalse(self._receipt_path().exists())
        self._git("checkout", "--", "src/app.py")
        scratch = self.tmpdir / ".flow" / "tmp" / "scratch.txt"
        scratch.parent.mkdir(parents=True, exist_ok=True)
        scratch.write_text("ok", encoding="utf-8")
        self._receipt()
        self.assertTrue(self._receipt_path().exists())

    def test_check_refuses_symlinked_receipts_dir(self) -> None:
        # Read-side symmetry: a symlinked .flow/tmp pointing at a shared dir
        # holding a VALID receipt must not be honored (exit 1).
        self._receipt()
        outside = Path(tempfile.mkdtemp()).resolve()
        try:
            flow_tmp = self.tmpdir / ".flow" / "tmp"
            shutil.move(str(flow_tmp), str(outside / "tmp"))
            flow_tmp.symlink_to(outside / "tmp", target_is_directory=True)
            result = self._check()
            self.assertEqual(result.returncode, 1, result.stderr or result.stdout)
        finally:
            if flow_tmp.is_symlink():
                flow_tmp.unlink()
                shutil.move(str(outside / "tmp"), str(flow_tmp))
            shutil.rmtree(outside, ignore_errors=True)

    def test_check_refuses_symlinked_receipt_file(self) -> None:
        self._receipt()
        path = self._receipt_path()
        real = path.with_suffix(".real.json")
        path.rename(real)
        path.symlink_to(real)
        result = self._check()
        self.assertEqual(result.returncode, 1, result.stderr or result.stdout)

    def test_check_outside_repo_exits_1(self) -> None:
        ceiling, outside = self._outside_repo()
        with mock.patch.dict(os.environ, {"GIT_CEILING_DIRECTORIES": str(ceiling)}):
            result = self._flowctl("check", "--gate", GATE_ID, "--command", COMMAND, cwd=outside)
        self.assertEqual(result.returncode, 1, result.stderr or result.stdout)

    def test_check_ignores_git_metadata_above_ceiling(self) -> None:
        # Real git, no mocks. A broken `.git` (empty dir) sits in the PARENT of
        # cwd. With that parent pinned as a ceiling, git never examines it and
        # reports not-a-repo; flowctl's presence walk must stop at the same
        # boundary and classify quietly (exit 1), not blame metadata git never
        # looked at. Without the ceiling the same tree IS present-but-unusable
        # metadata and stays a tooling error (exit 2+).
        parent = self._tmpdir_parent / "ceiled"
        cwd = parent / "child"
        cwd.mkdir(parents=True)
        (parent / ".git").mkdir()
        with mock.patch.dict(os.environ, {"GIT_CEILING_DIRECTORIES": str(parent)}):
            ceiled = self._flowctl("check", "--gate", GATE_ID, "--command", COMMAND, cwd=cwd)
        self.assertEqual(ceiled.returncode, 1, ceiled.stderr or ceiled.stdout)
        with mock.patch.dict(os.environ):
            os.environ.pop("GIT_CEILING_DIRECTORIES", None)
            unceiled = self._flowctl("check", "--gate", GATE_ID, "--command", COMMAND, cwd=cwd)
        self.assertGreaterEqual(unceiled.returncode, 2, unceiled.stderr or unceiled.stdout)
        self.assertIn("metadata present but unusable", unceiled.stderr)
