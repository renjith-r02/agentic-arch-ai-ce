"""Technology-stack detection. Detection is cheap (marker files); scanning is done by CodeGraphContext
(parsers: Python, JS/TS, Java, Kotlin, Go, ...) plus AAE's own scanners for Docker, Unix shell and Spring Boot assets."""
from __future__ import annotations

import os
import re
from dataclasses import dataclass, field
from pathlib import Path

IGNORED_DIRS = {".git", "node_modules", ".venv", "venv", "env", "__pycache__", "dist", "build", "target", "out", ".idea",
                ".gradle", ".mvn", ".expo", ".next", ".tox", ".pytest_cache", ".mypy_cache", "Pods", "vendor", "obj"}
MAX_FILES = 20000


@dataclass(frozen=True)
class Stack:
    id: str
    label: str
    description: str
    cgc_parsed: bool  # code is parsed into functions/classes by CodeGraphContext
    extra_scanner: str  # what AAE's own scanner adds ('' = none)


STACKS: dict[str, Stack] = {s.id: s for s in [
    Stack("spring-boot", "Spring Boot", "Java/Kotlin Spring Boot services (Maven/Gradle)", True,
          "Maven/Gradle dependencies, application.yml/properties, Spring components and REST endpoints"),
    Stack("java", "Java", "Plain Java / Kotlin projects", True, "Maven/Gradle dependencies"),
    Stack("python", "Python", "Python packages and services", True, "pyproject/requirements dependencies, FastAPI/Flask endpoints"),
    Stack("node", "Node / TypeScript / React", "JavaScript & TypeScript, React, React Native/Expo", True, "package.json dependencies and scripts"),
    Stack("go", "Go", "Go modules", True, ""),
    Stack("docker", "Docker", "Dockerfiles and Compose files", False, "Dockerfiles (base images, ports, user), Compose services"),
    Stack("unix", "Unix / Shell", "Shell scripts and Makefiles", False, "Scripts (shebang, strict mode, sudo, curl|sh), Make targets"),
]}


@dataclass
class Detected:
    id: str
    label: str
    evidence: list[str] = field(default_factory=list)


def walk_files(root: Path, limit: int = MAX_FILES):
    """Yield files under root, skipping vendored/build directories."""
    n = 0
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in IGNORED_DIRS and not d.endswith(".egg-info")]
        for f in filenames:
            yield Path(dirpath) / f
            n += 1
            if n >= limit:
                return


def is_dockerfile(name: str) -> bool:
    n = name.lower()
    return n == "dockerfile" or n.startswith("dockerfile.") or n.endswith(".dockerfile")


def is_compose(name: str) -> bool:
    return bool(re.fullmatch(r"(docker-)?compose(\.[\w-]+)?\.ya?ml", name.lower()))


def _read(p: Path, limit: int = 200_000) -> str:
    try:
        return p.read_text(encoding="utf-8", errors="ignore")[:limit]
    except OSError:
        return ""


def detect_stacks(root: Path) -> list[Detected]:
    root = Path(root)
    ev: dict[str, list[str]] = {k: [] for k in STACKS}
    suffix_counts: dict[str, int] = {}
    for f in walk_files(root):
        rel, name = str(f.relative_to(root)), f.name
        suffix_counts[f.suffix.lower()] = suffix_counts.get(f.suffix.lower(), 0) + 1
        if name in ("pom.xml",) and "spring-boot" in _read(f):
            ev["spring-boot"].append(rel)
        elif name in ("build.gradle", "build.gradle.kts") and "org.springframework.boot" in _read(f):
            ev["spring-boot"].append(rel)
        elif name in ("pom.xml", "build.gradle", "build.gradle.kts"):
            ev["java"].append(rel)
        elif name in ("pyproject.toml", "setup.py", "setup.cfg", "Pipfile") or re.fullmatch(r"requirements[\w.-]*\.txt", name):
            ev["python"].append(rel)
        elif name == "package.json":
            ev["node"].append(rel)
        elif name == "go.mod":
            ev["go"].append(rel)
        elif is_dockerfile(name) or is_compose(name):
            ev["docker"].append(rel)
        elif f.suffix.lower() in (".sh", ".bash", ".zsh") or name == "Makefile":
            ev["unix"].append(rel)
    # source files without a manifest still count
    for stack, exts in (("python", (".py",)), ("node", (".js", ".jsx", ".ts", ".tsx")), ("java", (".java", ".kt")), ("go", (".go",))):
        if not ev[stack] and any(suffix_counts.get(e) for e in exts):
            ev[stack].append("source files: " + ", ".join(f"{suffix_counts[e]}×{e}" for e in exts if suffix_counts.get(e)))
    if ev["spring-boot"]:  # Spring Boot implies Java; avoid listing both for the same build file
        ev["java"] = [e for e in ev["java"] if e not in ev["spring-boot"]]
    return [Detected(k, STACKS[k].label, v[:8]) for k, v in ev.items() if v]
