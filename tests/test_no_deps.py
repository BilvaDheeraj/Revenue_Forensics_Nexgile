"""AST import guard and offline static asset audit tests."""

from __future__ import annotations

import ast
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STDLIB = set(sys.stdlib_module_names)
ANALYSIS_ALLOWED = STDLIB | {"analysis", "pandas", "numpy", "duckdb"}
APP_ALLOWED = STDLIB | {"app", "fastapi", "starlette", "pydantic", "uvicorn"}


def _imported_roots(py_file: Path) -> set[str]:
    tree = ast.parse(py_file.read_text(encoding="utf-8"), filename=str(py_file))
    roots: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                roots.add(alias.name.split(".")[0])
        elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            roots.add(node.module.split(".")[0])
    return roots


class DependencyAndOfflineTests(unittest.TestCase):
    def test_analysis_imports_strict(self) -> None:
        for py in (ROOT / "analysis").rglob("*.py"):
            bad = _imported_roots(py) - ANALYSIS_ALLOWED
            self.assertEqual(bad, set(), f"Forbidden imports in {py}: {bad}")

    def test_app_imports_strict(self) -> None:
        for py in (ROOT / "app").rglob("*.py"):
            bad = _imported_roots(py) - APP_ALLOWED
            self.assertEqual(bad, set(), f"Forbidden imports in {py}: {bad}")

    def test_static_frontend_fully_offline_and_csp_clean(self) -> None:
        static_dir = ROOT / "app" / "static"
        remote_pat = re.compile(r"https?://", re.I)
        inline_handler_pat = re.compile(r"\son[a-z]+\s*=", re.I)
        inline_script_pat = re.compile(r"<script(?![^>]*\bsrc=)[^>]*>", re.I)

        for asset in static_dir.rglob("*"):
            if not asset.is_file():
                continue
            text = asset.read_text(encoding="utf-8").replace("http://www.w3.org/2000/svg", "")
            self.assertIsNone(remote_pat.search(text), f"Remote URL found in {asset}")
            if asset.suffix in (".html", ".svg"):
                self.assertIsNone(inline_handler_pat.search(text), f"Inline handler found in {asset}")
            if asset.suffix == ".html":
                self.assertIsNone(inline_script_pat.search(text), f"Inline script found in {asset}")


if __name__ == "__main__":
    unittest.main()
