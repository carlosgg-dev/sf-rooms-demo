"""Fails when a Python file or function in the given folders is longer than its limit."""

import ast
import sys
from pathlib import Path

MAX_FILE_LINES = 300
MAX_FUNCTION_LINES = 40


def violations(path: Path) -> list[str]:
    source = path.read_text(encoding="utf-8")
    found = []
    file_lines = len(source.splitlines())
    if file_lines > MAX_FILE_LINES:
        found.append(f"{path}: {file_lines} lines (max {MAX_FILE_LINES})")
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef):
            lines = (node.end_lineno or node.lineno) - node.lineno + 1
            if lines > MAX_FUNCTION_LINES:
                found.append(
                    f"{path}:{node.lineno} {node.name}: {lines} lines (max {MAX_FUNCTION_LINES})"
                )
    return found


def main(folders: list[str]) -> int:
    files = sorted(file for folder in folders for file in Path(folder).rglob("*.py"))
    if not files:
        print(f"no Python files under {folders}")
        return 1
    found = [violation for file in files for violation in violations(file)]
    print("\n".join(found))
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
