"""AAE's own scanners: they add what CodeGraphContext does not parse (Docker, Unix shell, build manifests, Spring
configuration and REST endpoints) as `Aae*` nodes in the same graph. Secrets are never stored: only key names."""
from __future__ import annotations

import json
import re
import tomllib
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

import yaml

from .stacks import is_compose, is_dockerfile, walk_files

MAX_FILE_BYTES = 400_000


@dataclass
class Node:
    label: str  # Aae...
    key: str  # unique within the repository
    props: dict = field(default_factory=dict)


@dataclass
class Edge:
    src: tuple[str, str]  # (label, key)
    rel: str
    dst: tuple[str, str]
    props: dict = field(default_factory=dict)


@dataclass
class Facts:
    nodes: list[Node] = field(default_factory=list)
    edges: list[Edge] = field(default_factory=list)

    def add(self, label: str, key: str, **props) -> Node:
        n = Node(label, key, props)
        self.nodes.append(n)
        return n

    def link(self, a: Node, rel: str, b: Node, **props) -> None:
        self.edges.append(Edge((a.label, a.key), rel, (b.label, b.key), props))

    def extend(self, other: "Facts") -> None:
        self.nodes += other.nodes
        self.edges += other.edges


def _read(p: Path) -> str:
    try:
        if p.stat().st_size > MAX_FILE_BYTES:
            return ""
        return p.read_text(encoding="utf-8", errors="ignore")
    except OSError:
        return ""


def _rel(root: Path, p: Path) -> str:
    return str(p.relative_to(root))


# ------------------------------------------------------------------------------ Docker
def split_image(ref: str) -> tuple[str, str]:
    """'registry:5000/app:1.2@sha256:..' -> ('registry:5000/app', '1.2'); no tag -> ''."""
    base = ref.partition("@")[0]
    last = base.rsplit("/", 1)[-1]
    if ":" in last:
        name, _, tag = base.rpartition(":")
        return name, tag
    return base, ""


def _floating(ref: str) -> bool:
    """True when the image is not pinned: no tag (implicitly latest) or :latest, and no digest."""
    if "@sha256:" in ref:
        return False
    return split_image(ref)[1] in ("", "latest")


_FROM = re.compile(r"^FROM\s+(?:--platform=\S+\s+)?(\S+)(?:\s+AS\s+(\S+))?", re.I)


def scan_docker(root: Path) -> Facts:
    facts = Facts()
    dockerfiles: dict[str, Node] = {}
    images: dict[str, Node] = {}

    def image(ref: str) -> Node:
        if ref not in images:
            name, tag = split_image(ref)
            images[ref] = facts.add("AaeImage", ref, ref=ref, name=name, tag=tag, pinned_digest="@sha256:" in ref)
        return images[ref]

    for f in walk_files(root):
        if is_dockerfile(f.name):
            text = _read(f)
            if not text:
                continue
            lines = [l.strip() for l in re.sub(r"\\\n", " ", text).splitlines() if l.strip() and not l.strip().startswith("#")]
            stages, bases, ports, user, health, entry, cmd, envs = [], [], [], None, False, None, None, []
            for l in lines:
                m = _FROM.match(l)
                if m:
                    stages.append(m.group(2) or str(len(stages)))
                    if m.group(1) not in stages[:-1]:  # a stage reference, not an external image
                        bases.append(m.group(1))
                elif l.upper().startswith("EXPOSE"):
                    ports += re.findall(r"\d+(?:/\w+)?", l)
                elif l.upper().startswith("USER"):
                    user = l.split(None, 1)[1].strip() if len(l.split(None, 1)) > 1 else None
                elif l.upper().startswith("HEALTHCHECK") and "NONE" not in l.upper():
                    health = True
                elif l.upper().startswith("ENTRYPOINT"):
                    entry = l.split(None, 1)[1][:200]
                elif l.upper().startswith("CMD"):
                    cmd = l.split(None, 1)[1][:200]
                elif l.upper().startswith(("ENV", "ARG")):
                    envs += [k for k in re.findall(r"([A-Za-z_][A-Za-z0-9_]*)=", l)] or l.split()[1:2]
            ext_bases = [b for b in bases if b.lower() != "scratch"]
            rel = _rel(root, f)
            n = facts.add("AaeDockerfile", rel, path=str(f), name=f.name, stages=len(stages), base_images=ext_bases,
                          exposed_ports=ports, user=user or "", runs_as_root=(user is None or user.split(":")[0] in ("root", "0")),
                          has_healthcheck=health, uses_latest_tag=any(_floating(b) for b in ext_bases),
                          entrypoint=entry or "", cmd=cmd or "", env_keys=sorted(set(envs))[:40])
            dockerfiles[rel] = n
            for b in ext_bases:
                facts.link(n, "BASED_ON", image(b))
    for f in walk_files(root):
        if is_compose(f.name):
            try:
                doc = yaml.safe_load(_read(f)) or {}
            except yaml.YAMLError:
                continue
            services = doc.get("services") if isinstance(doc, dict) else None
            if not isinstance(services, dict):
                continue
            rel = _rel(root, f)
            nodes: dict[str, Node] = {}
            for name, svc in services.items():
                svc = svc if isinstance(svc, dict) else {}
                env = svc.get("environment") or []
                env_keys = sorted(env.keys() if isinstance(env, dict) else [str(e).split("=")[0] for e in env])
                build = svc.get("build")
                nodes[name] = facts.add("AaeComposeService", f"{rel}::{name}", path=str(f), name=name, file=rel,
                                        image=svc.get("image") or "", ports=[str(p) for p in svc.get("ports", [])],
                                        env_keys=env_keys[:40], volumes=len(svc.get("volumes", [])),
                                        restart=str(svc.get("restart") or ""), has_healthcheck="healthcheck" in svc,
                                        privileged=bool(svc.get("privileged")), build=bool(build))
                if svc.get("image"):
                    facts.link(nodes[name], "USES_IMAGE", image(str(svc["image"])))
                if build:
                    ctx = build if isinstance(build, str) else build.get("context", ".")
                    df = "Dockerfile" if isinstance(build, str) else build.get("dockerfile", "Dockerfile")
                    target = (f.parent / ctx / df).resolve()
                    try:
                        key = _rel(root, target)
                    except ValueError:
                        key = ""
                    if key in dockerfiles:
                        facts.link(nodes[name], "BUILDS", dockerfiles[key])
            for name, svc in services.items():
                deps = (svc or {}).get("depends_on") or []
                for d in (deps.keys() if isinstance(deps, dict) else deps):
                    if d in nodes and name in nodes:
                        facts.link(nodes[name], "DEPENDS_ON", nodes[d])
    return facts


# ------------------------------------------------------------------------------ Unix / shell
_FUNC = re.compile(r"^\s*(?:function\s+)?([A-Za-z_][\w-]*)\s*\(\)\s*\{?", re.M)
_SOURCE = re.compile(r"^\s*(?:source|\.)\s+[\"']?([^\s\"';]+)", re.M)
_TARGET = re.compile(r"^([A-Za-z0-9_][A-Za-z0-9_./-]*)\s*:(?!=)", re.M)


def scan_unix(root: Path) -> Facts:
    facts = Facts()
    scripts: dict[str, Node] = {}
    sourced: list[tuple[Node, str, Path]] = []
    for f in walk_files(root):
        if f.suffix.lower() in (".sh", ".bash", ".zsh"):
            text = _read(f)
            first = text.splitlines()[0] if text else ""
            code = "\n".join(l for l in text.splitlines() if not l.strip().startswith("#"))
            strict = bool(re.search(r"^\s*set\s+-[a-zA-Z]*e[a-zA-Z]*(\s|$)", code, re.M)) or "set -euo pipefail" in code
            rel = _rel(root, f)
            n = facts.add("AaeScript", rel, path=str(f), name=f.name, shebang=first if first.startswith("#!") else "",
                          strict_mode=strict, uses_sudo=bool(re.search(r"\bsudo\b", code)),
                          curl_pipe_shell=bool(re.search(r"(curl|wget)[^\n|]*\|\s*(sudo\s+)?(ba|z)?sh\b", code)),
                          rm_rf=bool(re.search(r"\brm\s+-[a-zA-Z]*r[a-zA-Z]*f|\brm\s+-[a-zA-Z]*f[a-zA-Z]*r", code)),
                          executable=bool(f.stat().st_mode & 0o111), lines=len(text.splitlines()),
                          functions=sorted(set(m.group(1) for m in _FUNC.finditer(code)))[:60])
            scripts[rel] = n
            for m in _SOURCE.finditer(code):
                sourced.append((n, m.group(1), f.parent))
        elif f.name == "Makefile":
            text = _read(f)
            rel = _rel(root, f)
            mk = facts.add("AaeMakefile", rel, path=str(f), name="Makefile",
                           targets=sorted({m.group(1) for m in _TARGET.finditer(text) if not m.group(1).startswith(".")})[:80])
            for t in mk.props["targets"]:
                facts.add("AaeMakeTarget", f"{rel}::{t}", path=str(f), name=t)
                facts.link(mk, "DEFINES", Node("AaeMakeTarget", f"{rel}::{t}"))
    for src, ref, base in sourced:
        try:
            key = _rel(root, (base / ref).resolve())
        except ValueError:
            continue
        if key in scripts:
            facts.link(src, "SOURCES", scripts[key])
    return facts


# ------------------------------------------------------------------------------ dependencies
def _dep(facts: Facts, seen: dict, eco: str, name: str, version: str, scope: str, source: str) -> None:
    key = f"{eco}:{name}"
    if key in seen:
        return
    seen[key] = facts.add("AaeDependency", key, ecosystem=eco, name=name, version=version or "", scope=scope, declared_in=source)


_MAVEN_DEP = re.compile(r"[\"']([\w.-]+):([\w.-]+)(?::([\w.\-${}]+))?[\"']")
_GRADLE_LINE = re.compile(r"^\s*(implementation|api|compileOnly|runtimeOnly|testImplementation|annotationProcessor|developmentOnly|kapt)\b\s*\(?(.*)$", re.M)


def _strip_ns(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def scan_java_build(root: Path) -> Facts:
    """Maven/Gradle coordinates (Spring Boot and plain Java)."""
    facts, seen = Facts(), {}
    for f in walk_files(root):
        rel = _rel(root, f)
        if f.name == "pom.xml":
            try:
                tree = ET.fromstring(_read(f))
            except ET.ParseError:
                continue
            kids = {_strip_ns(c.tag): (c.text or "").strip() for c in tree if len(c) == 0}
            parent = next((c for c in tree if _strip_ns(c.tag) == "parent"), None)
            parent_art = next((((x.text or "").strip()) for x in parent if _strip_ns(x.tag) == "artifactId"), "") if parent is not None else ""
            parent_ver = next((((x.text or "").strip()) for x in parent if _strip_ns(x.tag) == "version"), "") if parent is not None else ""
            facts.add("AaeBuildFile", rel, path=str(f), name="pom.xml", tool="maven", artifact=kids.get("artifactId", ""),
                      group=kids.get("groupId", ""), version=kids.get("version", ""), parent=parent_art, parent_version=parent_ver,
                      spring_boot=parent_art == "spring-boot-starter-parent" or "spring-boot" in _read(f))
            for dep in tree.iter():
                if _strip_ns(dep.tag) == "dependency":
                    d = {_strip_ns(c.tag): (c.text or "").strip() for c in dep}
                    if d.get("artifactId"):
                        _dep(facts, seen, "maven", f"{d.get('groupId', '')}:{d['artifactId']}", d.get("version", ""), d.get("scope", "compile"), rel)
        elif f.name in ("build.gradle", "build.gradle.kts"):
            text = _read(f)
            facts.add("AaeBuildFile", rel, path=str(f), name=f.name, tool="gradle", spring_boot="org.springframework.boot" in text)
            for m in _GRADLE_LINE.finditer(text):
                for g in _MAVEN_DEP.finditer(m.group(2)):
                    _dep(facts, seen, "maven", f"{g.group(1)}:{g.group(2)}", g.group(3) or "", m.group(1), rel)
    return facts


_SECRET_KEY = re.compile(r"(password|passwd|secret|token|api[-_.]?key|private[-_.]?key|credentials?)", re.I)


def _flatten(d, prefix="") -> dict:
    out = {}
    if isinstance(d, dict):
        for k, v in d.items():
            out.update(_flatten(v, f"{prefix}{k}."))
    elif isinstance(d, list):
        for i, v in enumerate(d):
            out.update(_flatten(v, f"{prefix}{i}."))
    else:
        out[prefix.rstrip(".")] = d
    return out


def _parse_properties(text: str) -> dict:
    out = {}
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith(("#", "!")) or "=" not in line:
            continue
        k, _, v = line.partition("=")
        out[k.strip()] = v.strip()
    return out


_PLACEHOLDER = re.compile(r"^\$\{.*\}$|^$|^(changeme|<.*>|\*+)$", re.I)
_MAPPING = re.compile(r"@(Get|Post|Put|Delete|Patch|Request)Mapping\s*(?:\(([^)]*)\))?")
_PATH_ARG = re.compile(r"(?:value\s*=\s*|path\s*=\s*)?\{?\s*\"([^\"]*)\"")
_CLASS_ANN = {"RestController": "controller", "Controller": "controller", "Service": "service", "Repository": "repository",
              "Component": "component", "Configuration": "configuration", "SpringBootApplication": "application", "Entity": "entity",
              "ControllerAdvice": "advice", "RestControllerAdvice": "advice", "FeignClient": "client"}


def scan_spring(root: Path) -> Facts:
    facts = Facts()
    # configuration files
    for f in walk_files(root):
        m = re.fullmatch(r"application(?:-([\w.-]+))?\.(ya?ml|properties)", f.name)
        if not m:
            continue
        text = _read(f)
        try:
            flat = _flatten(yaml.safe_load(text) or {}) if m.group(2) != "properties" else _parse_properties(text)
        except yaml.YAMLError:
            flat = {}
        rel = _rel(root, f)
        secrets = sorted(k for k, v in flat.items() if _SECRET_KEY.search(k) and not _PLACEHOLDER.match(str(v if v is not None else "")))
        facts.add("AaeSpringConfig", rel, path=str(f), name=f.name, profile=m.group(1) or "default", keys=sorted(flat)[:120],
                  server_port=str(flat.get("server.port", "")), app_name=str(flat.get("spring.application.name", "")),
                  datasource_driver=str(flat.get("spring.datasource.driver-class-name", "")), hardcoded_secret_keys=secrets)
    # components and endpoints
    for f in walk_files(root):
        if f.suffix not in (".java", ".kt"):
            continue
        text = _read(f)
        if "@" not in text:
            continue
        rel = _rel(root, f)
        for cm in re.finditer(r"((?:@[\w.]+(?:\([^)]*\))?\s*)+)(?:public\s+|open\s+|abstract\s+|final\s+|data\s+)*(?:class|interface|object)\s+(\w+)", text):
            anns = re.findall(r"@(\w+)", cm.group(1))
            kinds = [_CLASS_ANN[a] for a in anns if a in _CLASS_ANN]
            if not kinds:
                continue
            cls, kind = cm.group(2), kinds[0]
            comp = facts.add("AaeSpringComponent", f"{rel}::{cls}", path=str(f), name=cls, kind=kind, annotations=anns, symbol=cls)
            if kind != "controller":
                continue
            base = ""
            bm = re.search(r"@RequestMapping\s*\(([^)]*)\)", cm.group(1))
            if bm and (pm := _PATH_ARG.search(bm.group(1))):
                base = pm.group(1)
            body = text[cm.end():]
            for em in _MAPPING.finditer(body):
                verb = em.group(1).upper() if em.group(1) != "Request" else "ANY"
                pm = _PATH_ARG.search(em.group(2) or "")
                path = "/" + "/".join(x.strip("/") for x in (base, pm.group(1) if pm else "") if x.strip("/"))
                fm = re.search(r"(?:public\s+|private\s+|protected\s+)?(?:[\w<>?,\[\]\s]+?)\s+(\w+)\s*\(", body[em.end():em.end() + 400])
                handler = fm.group(1) if fm else ""
                ep = facts.add("AaeEndpoint", f"{verb} {path} @ {rel}::{cls}.{handler}", path=str(f), method=verb, route=path,
                               handler=handler, symbol=handler, framework="spring", controller=cls)
                facts.link(comp, "EXPOSES", ep)
    return facts


# ------------------------------------------------------------------------------ Python / Node
_REQ_LINE = re.compile(r"^\s*([A-Za-z0-9_.\-]+)\s*(?:\[[^\]]*\])?\s*((?:[<>=!~]=?|===)\s*[^\s;#,]+)?")
_PY_ROUTE = re.compile(r"^\s*@(\w+)\.(get|post|put|delete|patch|options|head|route)\(\s*[\"']([^\"']*)[\"'](?:[^)]*methods\s*=\s*\[([^\]]*)\])?[^)]*\)\s*\n(?:\s*@[^\n]*\n)*\s*(?:async\s+)?def\s+(\w+)", re.M)


def scan_python(root: Path) -> Facts:
    facts, seen = Facts(), {}
    for f in walk_files(root):
        rel = _rel(root, f)
        if f.name == "pyproject.toml":
            try:
                doc = tomllib.loads(_read(f))
            except tomllib.TOMLDecodeError:
                continue
            proj = doc.get("project", {})
            facts.add("AaeBuildFile", rel, path=str(f), name="pyproject.toml", tool="python", artifact=proj.get("name", ""),
                      version=str(proj.get("version", "")), requires_python=str(proj.get("requires-python", "")))
            groups = {"main": proj.get("dependencies", [])}
            for k, v in (proj.get("optional-dependencies") or {}).items():
                groups[f"optional:{k}"] = v
            for k, v in (doc.get("dependency-groups") or {}).items():
                groups[f"group:{k}"] = [x for x in v if isinstance(x, str)]
            for scope, reqs in groups.items():
                for r in reqs:
                    m = _REQ_LINE.match(r)
                    if m:
                        _dep(facts, seen, "pypi", m.group(1).lower(), (m.group(2) or "").replace(" ", ""), scope, rel)
        elif re.fullmatch(r"requirements[\w.-]*\.txt", f.name):
            for line in _read(f).splitlines():
                if line.strip() and not line.strip().startswith(("#", "-")):
                    m = _REQ_LINE.match(line)
                    if m:
                        _dep(facts, seen, "pypi", m.group(1).lower(), (m.group(2) or "").replace(" ", ""), "main", rel)
        elif f.suffix == ".py":
            text = _read(f)
            if "@" not in text:
                continue
            for m in _PY_ROUTE.finditer(text):
                verb = m.group(2).upper() if m.group(2) != "route" else (re.sub(r"[\s\"']", "", (m.group(4) or "GET")).replace(",", "|").upper() or "GET")
                route = m.group(3)
                facts.add("AaeEndpoint", f"{verb} {route} @ {rel}::{m.group(5)}", path=str(f), method=verb, route=route,
                          handler=m.group(5), symbol=m.group(5), framework="python-web")
    return facts


def scan_node(root: Path) -> Facts:
    facts, seen = Facts(), {}
    for f in walk_files(root):
        if f.name != "package.json":
            continue
        try:
            doc = json.loads(_read(f))
        except ValueError:
            continue
        rel = _rel(root, f)
        deps = doc.get("dependencies", {})
        frameworks = [k for k in ("react", "react-native", "expo", "next", "vue", "express", "@angular/core") if k in {**deps, **doc.get("devDependencies", {})}]
        facts.add("AaeBuildFile", rel, path=str(f), name="package.json", tool="npm", artifact=str(doc.get("name", "")),
                  version=str(doc.get("version", "")), frameworks=frameworks)
        for scope in ("dependencies", "devDependencies", "peerDependencies"):
            for name, ver in (doc.get(scope) or {}).items():
                _dep(facts, seen, "npm", name, str(ver), scope, rel)
        for name, cmd in (doc.get("scripts") or {}).items():
            facts.add("AaeNpmScript", f"{rel}::{name}", path=str(f), name=name, command=str(cmd)[:300])
    return facts


SCANNERS: dict[str, list[Callable[[Path], Facts]]] = {
    "docker": [scan_docker],
    "unix": [scan_unix],
    "spring-boot": [scan_java_build, scan_spring],
    "java": [scan_java_build],
    "python": [scan_python],
    "node": [scan_node],
}


def scan_stacks(root: Path, stacks: list[str]) -> Facts:
    """Run the AAE scanner(s) for the selected stacks (each scanner once)."""
    facts, ran = Facts(), set()
    for s in stacks:
        for fn in SCANNERS.get(s, []):
            if fn not in ran:
                ran.add(fn)
                facts.extend(fn(Path(root)))
    # a node/edge may be produced twice (e.g. build files for spring-boot + java): keep the first
    seen, nodes = set(), []
    for n in facts.nodes:
        if (n.label, n.key) not in seen:
            seen.add((n.label, n.key))
            nodes.append(n)
    facts.nodes = nodes
    return facts
