"""Running the automated tests behind the test cases.

A test belongs to a test case when its NAME carries the id: `def test_tc_aae_01_pays_the_order()` in pytest,
`it('TC-AAE-01 pays the order')` in Vitest. Only those tests are run, with the repository's own tools.

This executes the repository's code on this machine, so the service only calls it when
`RA_TEST_EXECUTION_ENABLED` is set. The tests get a minimal environment: never the platform's API keys or database URL.
"""

from __future__ import annotations

import logging
import os
import re
import signal
import subprocess
import tempfile
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Final
from xml.etree import ElementTree

from ..agent.models import CaseStatus, TestCaseResult
from ..config import settings
from ..repos.stacks import walk_files
from ..repos.store import Repository

logger = logging.getLogger(__name__)

Log = Callable[[str], None]

_PASSED_ENV: Final = ("PATH", "HOME", "LANG", "LC_ALL", "TMPDIR", "SYSTEMROOT")
_PYTEST_FILE: Final = re.compile(r"^(test_.*|.*_test)\.py$")
_VITEST_FILE: Final = re.compile(r"\.(test|spec)\.[cm]?[jt]sx?$")
_MAX_FILE_BYTES: Final = 1_000_000
_MAX_REPORT_BYTES: Final = 20_000_000
_MAX_MESSAGE: Final = 600
_SEVERITY: Final[tuple[CaseStatus, ...]] = ("not_implemented", "skipped", "passed", "failed", "error")
_REPORT_TAGS: Final[tuple[tuple[str, CaseStatus], ...]] = (
    ("skipped", "skipped"),
    ("failure", "failed"),
    ("error", "error"),
)


class ExecutionError(RuntimeError):
    """The test tool could not be run or left no usable report."""


@dataclass(frozen=True, slots=True)
class _Tool:
    """A test tool found in a repository."""

    name: str
    executable: Path
    files: list[Path]


def id_pattern(case_id: str) -> re.Pattern[str]:
    """Matches a test-case id however a test name spells it: TC-AAE-01, tc_aae_01, "TC AAE 01"; never TC-AAE-010."""
    parts = [re.escape(p) for p in re.split(r"[-_ ]+", case_id)]
    return re.compile(rf"(?<![a-z0-9]){'[-_ ]?'.join(parts)}(?![0-9])", re.IGNORECASE)


def parse_report(xml: str) -> list[tuple[str, CaseStatus, float, str]]:
    """(name, status, seconds, message) of every test in a JUnit XML report.

    Raises:
        ExecutionError: The report is not valid, or declares a DTD (test reports never do; entities are an attack).
    """
    if "<!DOCTYPE" in xml or "<!ENTITY" in xml:
        raise ExecutionError("the test report declares a DTD")
    try:
        root = ElementTree.fromstring(xml)
    except ElementTree.ParseError as exc:
        raise ExecutionError(f"the test report is not valid XML: {exc}") from exc
    tests: list[tuple[str, CaseStatus, float, str]] = []
    for node in root.iter("testcase"):
        status: CaseStatus = "passed"
        message = ""
        for tag, found in _REPORT_TAGS:
            child = node.find(tag)
            if child is not None:
                status = found
                message = (child.get("message") or child.text or "").strip()[:_MAX_MESSAGE]
        name = f"{node.get('classname', '')} {node.get('name', '')}".strip()
        tests.append((name, status, _seconds(node.get("time")), message))
    return tests


def _seconds(value: str | None) -> float:
    try:
        return float(value or 0)
    except ValueError:
        return 0.0


def _environment() -> dict[str, str]:
    return {k: os.environ[k] for k in _PASSED_ENV if k in os.environ} | {"CI": "1", "NO_COLOR": "1"}


def _files_naming(root: Path, wanted: Sequence[re.Pattern[str]], file_name: re.Pattern[str]) -> list[Path]:
    """The test files under `root` that mention one of the ids."""
    found: list[Path] = []
    for path in walk_files(root):
        if not file_name.search(path.name) or path.is_symlink():
            continue
        try:
            if path.stat().st_size > _MAX_FILE_BYTES:
                continue
            text = path.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            logger.info("unreadable test file skipped: %s", path)
            continue
        if any(p.search(text) for p in wanted):
            found.append(path)
    return sorted(found)


class TestExecutor:
    """Runs the tests that carry test-case ids, repository by repository."""

    __test__ = False  # not a pytest class

    def __init__(self, timeout_seconds: int | None = None) -> None:
        self._timeout_seconds = timeout_seconds or settings.test_timeout_seconds

    def run(self, repos: Sequence[Repository], case_ids: Sequence[str], log: Log) -> dict[str, TestCaseResult]:
        """Run the tests of the cases and return a result for every id.

        A case with several tests gets the worst of their results; a tool that fails makes the cases its files name an error.
        """
        results = {i: TestCaseResult(status="not_implemented", message="No test carries this id.") for i in case_ids}
        patterns = {i: id_pattern(i) for i in case_ids}
        for repo in repos:
            for tool in self._tools(Path(repo.path), list(patterns.values())):
                log(f"{repo.name}: running {tool.name} on {len(tool.files)} file(s)")
                try:
                    tests = self._run_tool(Path(repo.path), tool, case_ids)
                except ExecutionError as exc:
                    log(f"{repo.name}: {tool.name} failed: {exc}")
                    self._mark_error(results, patterns, tool, str(exc))
                    continue
                for case_id, pattern in patterns.items():
                    for name, status, seconds, message in tests:
                        if pattern.search(name):
                            results[case_id] = _worst(results[case_id], name, status, seconds, message)
            self._note_missing_tools(repo, list(patterns.values()), log)
        return results

    @staticmethod
    def _tools(root: Path, wanted: Sequence[re.Pattern[str]]) -> list[_Tool]:
        """The test tools installed in the repository that have files to run."""
        tools = (
            ("pytest", root / ".venv" / "bin" / "python", _PYTEST_FILE),
            ("vitest", root / "node_modules" / ".bin" / "vitest", _VITEST_FILE),
        )
        found = [
            _Tool(name, executable, _files_naming(root, wanted, files))
            for name, executable, files in tools
            if executable.exists()
        ]
        return [t for t in found if t.files]

    @staticmethod
    def _note_missing_tools(repo: Repository, wanted: Sequence[re.Pattern[str]], log: Log) -> None:
        root = Path(repo.path)
        if not (root / ".venv" / "bin" / "python").exists() and _files_naming(root, wanted, _PYTEST_FILE):
            log(f"{repo.name}: Python tests carry the ids but there is no .venv to run them with")
        if not (root / "node_modules" / ".bin" / "vitest").exists() and _files_naming(root, wanted, _VITEST_FILE):
            log(f"{repo.name}: JavaScript tests carry the ids but Vitest is not installed")

    @staticmethod
    def _mark_error(
        results: dict[str, TestCaseResult], patterns: dict[str, re.Pattern[str]], tool: _Tool, message: str
    ) -> None:
        text = "\n".join(f.read_text(encoding="utf-8", errors="ignore") for f in tool.files)
        for case_id, pattern in patterns.items():
            if pattern.search(text):
                results[case_id] = _worst(results[case_id], tool.name, "error", 0.0, message)

    def _run_tool(self, root: Path, tool: _Tool, case_ids: Sequence[str]) -> list[tuple[str, CaseStatus, float, str]]:
        with tempfile.TemporaryDirectory(prefix="aae-tests-") as folder:
            report = Path(folder) / "report.xml"
            exit_code, output = self._execute(_command(tool, case_ids, report), root)
            if not report.exists():
                raise ExecutionError(f"exit code {exit_code}, no report. {output[-_MAX_MESSAGE:]}")
            if report.stat().st_size > _MAX_REPORT_BYTES:
                raise ExecutionError("the test report is too large")
            tests = parse_report(report.read_text(encoding="utf-8", errors="replace"))
        if tool.name == "pytest" and exit_code not in (0, 1, 5):  # 1 = tests failed, 5 = nothing selected
            raise ExecutionError(f"pytest stopped with exit code {exit_code}. {output[-_MAX_MESSAGE:]}")
        return tests

    def _execute(self, command: list[str], cwd: Path) -> tuple[int, str]:
        """Run a command in its own process group, so a timeout also ends what it started."""
        try:
            process = subprocess.Popen(
                command,
                cwd=cwd,
                env=_environment(),
                stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                errors="replace",
                start_new_session=True,
            )
        except OSError as exc:
            raise ExecutionError(f"cannot start {command[0]}: {exc}") from exc
        try:
            output, _ = process.communicate(timeout=self._timeout_seconds)
        except subprocess.TimeoutExpired as exc:
            os.killpg(process.pid, signal.SIGKILL)
            process.communicate()
            raise ExecutionError(f"stopped after {self._timeout_seconds} seconds") from exc
        return process.returncode, output


def _command(tool: _Tool, case_ids: Sequence[str], report: Path) -> list[str]:
    files = [str(f) for f in tool.files]
    if tool.name == "pytest":
        names = " or ".join(re.sub(r"[^a-z0-9]+", "_", i.lower()) for i in case_ids)
        return [str(tool.executable), "-m", "pytest", *files, "-k", names, "-q", f"--junitxml={report}"]
    names = "|".join("[-_ ]".join(re.escape(p) for p in i.split("-")) + "(?![0-9])" for i in case_ids)
    return [str(tool.executable), "run", *files, "-t", names, "--reporter=junit", f"--outputFile={report}"]


def _worst(current: TestCaseResult, name: str, status: CaseStatus, seconds: float, message: str) -> TestCaseResult:
    """Add one test to the result of its case."""
    worse = _SEVERITY.index(status) > _SEVERITY.index(current.status)
    return TestCaseResult(
        status=status if worse else current.status,
        tests=[*current.tests, name],
        duration_seconds=round(current.duration_seconds + seconds, 3),
        message=message if worse else current.message,
    )
