"""What each class is *for*. A class is described by its purpose (category + a one-sentence summary built from its name, docstring, operations and module),
and that description - not the raw code - is what gets embedded, so a requirement ("customers can pay with a gift card") lands next to the classes that serve it
(`PaymentService`, `GiftCardRepository`) whatever the code looks like. The description is heuristic and free; an optional LLM pass can refine it (see `refine`)."""
from __future__ import annotations

import hashlib
import re
from typing import Callable, Literal

from pydantic import BaseModel, Field

from ..agent import prompts
from ..agent.llm import StructuredLLM

CATEGORIES: dict[str, str] = {
    "api": "API endpoint / controller",
    "service": "Business service",
    "data-access": "Data access (repository / store / index)",
    "model": "Domain model / entity",
    "dto": "Request / response schema (DTO)",
    "config": "Configuration",
    "ui-component": "UI component or page",
    "security": "Security / middleware",
    "integration": "Client / integration adapter",
    "util": "Utility / helper",
    "exception": "Error type",
    "type": "Type or interface definition",
    "test": "Test",
    "other": "Other",
}
Category = Literal["api", "service", "data-access", "model", "dto", "config", "ui-component", "security", "integration", "util", "exception", "type", "test", "other"]
MAX_SOURCE = 6000  # characters of a class inspected
MAX_METHODS = 10


class ClassPurpose(BaseModel):
    name: str
    path: str  # absolute path of the file
    line: int | None = None
    end_line: int | None = None
    lang: str = ""
    category: Category = "other"
    summary: str  # one sentence: what the class is for
    methods: list[str] = Field(default_factory=list)
    text: str  # what is embedded: the purpose description
    source_hash: str = ""  # of the class source: unchanged source keeps a refined summary across rescans
    refined: bool = False

    @property
    def purpose_hash(self) -> str:
        return hashlib.sha1(self.text.encode()).hexdigest()[:16]


def words(identifier: str) -> list[str]:
    """OrderService -> ['order', 'service']; create_order -> ['create', 'order']."""
    parts = re.sub(r"([a-z0-9])([A-Z])", r"\1 \2", re.sub(r"([A-Z]+)([A-Z][a-z])", r"\1 \2", identifier.replace("_", " "))).split()
    return [p.lower() for p in parts if p]


def humanize(identifier: str) -> str:
    return " ".join(words(identifier))


_SUFFIX_RULES: list[tuple[tuple[str, ...], str]] = [
    (("controller", "resource", "router", "endpoint", "endpoints", "handler", "api"), "api"),
    (("service", "manager", "usecase", "interactor", "facade", "orchestrator", "analyzer", "agent", "generator", "processor", "engine", "planner", "matcher"), "service"),
    (("repository", "dao", "store", "index", "cache", "storage"), "data-access"),
    (("entity", "model", "aggregate"), "model"),
    (("dto", "request", "response", "payload", "schema", "in", "out", "patch", "view", "event"), "dto"),
    (("config", "configuration", "settings", "properties", "options"), "config"),
    (("filter", "interceptor", "middleware", "guard", "authenticator", "permission", "policy"), "security"),
    (("client", "adapter", "connector", "provider", "gateway", "llm"), "integration"),
    (("util", "utils", "helper", "helpers", "builder", "factory", "formatter", "parser", "mapper", "converter", "validator", "scanner", "decoder", "encoder"), "util"),
    (("exception", "error"), "exception"),
]
_PATH_RULES: list[tuple[tuple[str, ...], str]] = [
    (("controllers", "routes", "routers", "endpoints", "api", "resources"), "api"),
    (("services", "usecases", "domain/services"), "service"),
    (("repositories", "repository", "dao", "stores", "persistence"), "data-access"),
    (("entities", "models", "domain"), "model"),
    (("dto", "dtos", "schemas", "requests", "responses"), "dto"),
    (("config", "configs", "configuration"), "config"),
    (("components", "pages", "views", "screens", "features", "ui"), "ui-component"),
    (("security", "auth", "middleware", "filters", "interceptors"), "security"),
    (("clients", "adapters", "integrations", "connectors"), "integration"),
    (("utils", "util", "helpers", "lib"), "util"),
]
_SOURCE_MARKERS: list[tuple[re.Pattern, str]] = [
    (re.compile(r"@(RestController|Controller|RequestMapping|GetMapping|PostMapping|Path)\b|APIRouter\(|@(app|router|bp)\.(get|post|put|delete|route)\b"), "api"),
    (re.compile(r"@Service\b|@Injectable\b"), "service"),
    (re.compile(r"@Repository\b|extends\s+(Jpa|Crud|Mongo)Repository|JpaRepository<"), "data-access"),
    (re.compile(r"@(Entity|Table|Document|MappedSuperclass)\b|declarative_base|db\.Model|models\.Model|\(Base\)"), "model"),
    (re.compile(r"@(Configuration|ConfigurationProperties|EnableAutoConfiguration)\b|BaseSettings"), "config"),
    (re.compile(r"\bextends\s+(React\.)?(Pure)?Component\b|React\.FC|return\s*\(\s*<"), "ui-component"),
    (re.compile(r"@(EnableWebSecurity|Component)\b.*(Filter|Interceptor)|OncePerRequestFilter|HandlerInterceptor"), "security"),
]
_JSX_LANGS = {"typescript", "tsx", "jsx", "javascript", "ts", "js"}
_NOT_METHODS = {"if", "for", "while", "switch", "catch", "return", "function", "constructor", "super", "else", "new", "throw", "await", "typeof"}
_PY_METHOD = re.compile(r"^\s+(?:async\s+)?def\s+([A-Za-z_]\w*)\s*\(", re.M)
_C_METHOD = re.compile(r"^\s*(?:(?:public|private|protected|static|final|abstract|async|override|synchronized|default)\s+)*(?:[\w<>\[\],.?]+\s+)?([A-Za-z_]\w*)\s*\([^;{)]*\)\s*(?:throws [\w, .]+)?\s*(?::\s*[\w<>\[\]| ,.?]+)?\s*\{", re.M)


def _rel(path: str, repo_path: str | None) -> str:
    if repo_path and path.startswith(repo_path.rstrip("/") + "/"):
        return path[len(repo_path.rstrip("/")) + 1:]
    return path


def methods_of(source: str, lang: str) -> list[str]:
    """Operation names of a class (dunder / private helpers last), at most MAX_METHODS."""
    found = _PY_METHOD.findall(source) if lang in ("python", "py") or source.lstrip().startswith(("class ", "@")) and "def " in source else [m for m in _C_METHOD.findall(source) if m not in _NOT_METHODS]
    seen: list[str] = []
    for m in found:
        if m not in seen and not (m.startswith("__") and m.endswith("__")):
            seen.append(m)
    public = [m for m in seen if not m.startswith("_")]
    return (public + [m for m in seen if m.startswith("_")])[:MAX_METHODS]


def first_sentence(doc: str, limit: int = 220) -> str:
    text = re.sub(r"\s+", " ", re.sub(r'^\s*("""|\'\'\'|/\*+|\*+|#+|//+)\s*|\s*("""|\'\'\'|\*+/)\s*$', "", (doc or "").strip())).strip()
    m = re.match(r"(.+?[.!?])(\s|$)", text)
    return (m.group(1) if m else text)[:limit].strip()


def classify(name: str, rel_path: str, source: str, lang: str, kind: str = "class") -> Category:
    low_path = "/" + rel_path.lower().replace("\\", "/")
    parts = low_path.split("/")
    fname = parts[-1]
    nwords = words(name)
    # tests first: they would otherwise look like the thing they test
    if any(p in ("tests", "test", "__tests__", "spec", "specs", "e2e") for p in parts[:-1]) or re.search(r"(^|[._-])(test|spec)s?[._]", fname) or fname.startswith("test_") \
            or (nwords and (nwords[0] in ("test", "fake", "mock", "stub", "dummy") or nwords[-1] in ("test", "tests", "spec", "fake", "mock", "stub"))):
        return "test"  # type: ignore[return-value]
    head = source[:MAX_SOURCE]
    for pat, cat in _SOURCE_MARKERS:
        if pat.search(head):
            return cat  # type: ignore[return-value]
    if re.match(r"\s*(export\s+)?(declare\s+)?(interface|type)\b", head):
        return "type"  # a TypeScript type, even inside a .tsx file
    last = nwords[-1] if nwords else ""
    for suffixes, cat in _SUFFIX_RULES:
        if last in suffixes and not (cat == "dto" and last in ("in", "out", "view", "event", "patch") and len(nwords) < 2):
            return cat  # type: ignore[return-value]
    if re.search(r"\(\s*(BaseModel|Camel|TypedDict|NamedTuple)\s*\)|@dataclass|@Data\b|@Value\b|record\s+\w+\(", head):
        return "dto" if any(p in ("schemas", "dto", "dtos") for p in parts) or fname in ("schemas.py", "types.ts") else "model"
    for dirs, cat in _PATH_RULES:
        if any(f"/{d}/" in low_path or low_path.endswith(f"/{d}.py") or low_path.endswith(f"/{d}.ts") for d in dirs):
            return cat  # type: ignore[return-value]
    if lang.lower() in _JSX_LANGS and (fname.endswith((".tsx", ".jsx")) or "return (" in head and "<" in head):
        return "ui-component"
    return "other"


def describe(unit: dict, repo_path: str | None = None) -> ClassPurpose:
    """The purpose description of one class unit {name, path, line, end_line, source, lang, doc} (as produced by the code graph)."""
    name, path, source, lang = unit["name"], unit["path"], (unit.get("source") or "")[:MAX_SOURCE], (unit.get("lang") or "")
    rel = _rel(path, repo_path)
    category = classify(name, rel, source, lang, unit.get("kind", "class"))
    methods = methods_of(source, lang)
    doc = first_sentence(unit.get("doc") or "") or first_sentence(re.sub(r"^[^\n]*\n", "", source, count=1).lstrip().split("\n\n")[0] if '"""' in source[:400] or "/**" in source[:400] else "")
    ops = ", ".join(humanize(m) for m in methods[:8])
    module = " ".join(w for w in words(re.sub(r"\.\w+$", "", rel).replace("/", " ")) if w not in ("src", "main", "app", "java", "index", "init"))[:120]
    summary = f"{CATEGORIES[category]} '{humanize(name)}'" + (f": {doc.rstrip('.')}" if doc else "") + (f". Operations: {ops}" if ops else "")
    text = f"{summary}. Module: {module}." if module else f"{summary}."
    return ClassPurpose(name=name, path=path, line=unit.get("line"), end_line=unit.get("end_line"), lang=lang, category=category, summary=summary[:400], methods=methods, text=text[:900],
                        source_hash=hashlib.sha1(source.encode()).hexdigest()[:16])


def describe_classes(units: list[dict], repo_path: str | None = None) -> list[ClassPurpose]:
    """Purposes of every class / interface unit (functions, endpoints and assets are not classes). Duplicates (same file and name) are described once."""
    seen: set[tuple[str, str]] = set()
    out: list[ClassPurpose] = []
    for u in units:
        if u.get("kind") != "class" or not u.get("name") or not u.get("path") or (u["path"], u["name"]) in seen:
            continue
        seen.add((u["path"], u["name"]))
        out.append(describe(u, repo_path))
    return out


def has_doc(p: ClassPurpose) -> bool:
    """True when the summary carries a docstring sentence (`Category 'name': sentence ...`) rather than only a name and operations."""
    return bool(re.search(r"'\s*:", p.summary))


# ---- optional LLM refinement (explicit, batched, capped: this is the only part that costs tokens) ---------------------------------------------
class RefinedPurpose(BaseModel):
    index: int
    summary: str = Field(description="One sentence (max 25 words): what this class is for, in business terms")
    category: Category


class RefinedPurposes(BaseModel):
    items: list[RefinedPurpose]


def refine(purposes: list[ClassPurpose], llm: StructuredLLM, *, batch: int = 20, limit: int = 120, log: Callable[[str], None] = lambda _: None,
           repo_path: str | None = None) -> list[ClassPurpose]:
    """Better summaries for the (at most `limit`) classes that have none from a docstring. One LLM call per `batch` classes; only names, paths, operations and
    the docstring are sent, never the source code."""
    todo = [p for p in purposes if not p.refined and not has_doc(p)][:limit]  # classes with a docstring sentence are already well described
    refined: list[ClassPurpose] = []
    for i in range(0, len(todo), batch):
        chunk = todo[i:i + batch]
        listing = "\n".join(f"{n}. {p.name} ({_rel(p.path, repo_path)}) [{p.category}] operations: {', '.join(p.methods[:8]) or '-'}" for n, p in enumerate(chunk))
        log(f"describing classes {i + 1}-{i + len(chunk)} of {len(todo)} with the LLM…")
        res = llm.generate(prompts.PURPOSE_SYSTEM, prompts.PURPOSE_USER.format(classes=listing), RefinedPurposes, "submit_purposes", "Submit the purpose of each class.")
        by_index = {r.index: r for r in res.items}
        for n, p in enumerate(chunk):
            r = by_index.get(n)
            if r is None or not r.summary.strip():
                continue
            module = p.text.rsplit("Module:", 1)[-1].strip(" .") if "Module:" in p.text else ""
            summary = f"{CATEGORIES[r.category]} '{humanize(p.name)}': {r.summary.strip().rstrip('.')}"
            refined.append(p.model_copy(update={"category": r.category, "summary": summary[:400], "refined": True,
                                                "text": (f"{summary}. Module: {module}." if module else f"{summary}.")[:900]}))
    return refined
