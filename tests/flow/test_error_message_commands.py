"""Every command an edge message names must be one edge can run."""

from __future__ import annotations

import ast
import re
import shlex
import sys
import unittest
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[2] / "plugins" / "flow" / "skills" / "flow" / "scripts"
sys.path.insert(0, str(SCRIPTS))

import edge  # noqa: E402


class _Strings(ast.NodeVisitor):
    """String literals a person can be shown: docstrings are left out, and an
    f-string counts once with `<value>` for each interpolation."""

    def __init__(self) -> None:
        self.found: list[tuple[int, str]] = []

    def visit_Expr(self, node: ast.Expr) -> None:
        if not isinstance(node.value, ast.Constant):
            self.generic_visit(node)

    def visit_JoinedStr(self, node: ast.JoinedStr) -> None:
        self.found.append((node.lineno, "".join(
            str(v.value) if isinstance(v, ast.Constant) else "<value>"
            for v in node.values)))

    def visit_Constant(self, node: ast.Constant) -> None:
        if isinstance(node.value, str):
            self.found.append((node.lineno, node.value))


def _messages():
    for path in sorted(SCRIPTS.rglob("*.py")):
        visitor = _Strings()
        visitor.visit(ast.parse(path.read_text(encoding="utf-8")))
        for line, text in visitor.found:
            yield f"{path.relative_to(SCRIPTS).as_posix()}:{line}", text


class NamedCommands(unittest.TestCase):
    def test_no_message_names_flowctl(self) -> None:
        named = [f"{where}: {text}" for where, text in _messages()
                 if re.search(r"\bflowctl ", text)]
        self.assertEqual(named, [])

    def test_every_named_edge_command_parses(self) -> None:
        commands = [(where, command) for where, text in _messages()
                    for command in re.findall(r"`(edge [^`]+)`|^(edge .+)$", text)]
        self.assertTrue(commands)
        for where, groups in commands:
            command = groups[0] or groups[1]
            with self.subTest(where=where, command=command):
                try:
                    edge.build_parser().parse_args(shlex.split(command)[1:])
                except SystemExit:
                    self.fail(f"{where}: edge cannot parse {command!r}")


if __name__ == "__main__":
    unittest.main()
