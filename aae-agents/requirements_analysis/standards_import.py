"""Turn pasted text into standard rules.

`parse_rules` is deterministic and free: it understands the shapes standards are usually written in (bullet and numbered lists, Markdown headings, ``[Required]`` tags,
``Title: description`` lines, RFC 2119 wording such as must / should / may) and falls back to one rule per modal sentence for plain prose. `extract_rules_with_llm` is the
optional, token-costing alternative for prose the parser cannot structure. Neither saves anything: the caller previews the rules and puts them in the draft."""
from __future__ import annotations

import re
from typing import Callable, Literal

from pydantic import BaseModel, Field

from .agent import prompts
from .agent.llm import StructuredLLM
from .standards import Level, Rule

MAX_CHARS = 100_000
MAX_RULES = 200
TITLE_MAX = 100

_REQUIRED = re.compile(r"\b(must|shall|required|mandatory|always|never|prohibited|forbidden|not allowed|is not permitted)\b", re.I)
_RECOMMENDED = re.compile(r"\b(should|recommended|ought to|prefer|preferably|advised)\b", re.I)
_OPTIONAL = re.compile(r"\b(may|optional|optionally|can|could|consider|might)\b", re.I)
_TAG = re.compile(r"[\[(]\s*(required|recommended|optional|must|should|may|mandatory)\s*[\])]|^\s*(required|recommended|optional)\s*[:\-–—]\s*", re.I)
_TAG_LEVEL: dict[str, Level] = {"required": "Required", "must": "Required", "mandatory": "Required", "recommended": "Recommended", "should": "Recommended", "optional": "Optional", "may": "Optional"}
_MARKER = re.compile(r"^\s*(?:[-*•▪◦–]|\d{1,3}[.)]|\(?[a-zA-Z][.)]|rule\s*\d+\s*[:.\-)]|#\d+[:.]?)\s+", re.I)
_HEADING = re.compile(r"^\s{0,3}#{1,6}\s+(.+?)\s*#*\s*$")
_SPLIT = re.compile(r"^(?P<title>[^:–—]{3,%d}?)\s*(?::\s+|\s[-–—]\s+)(?P<desc>\S.*)$" % TITLE_MAX)
_SENTENCE = re.compile(r"(?<=[.!?])\s+(?=[A-Z\"'(])")


_CATEGORY_WORDS: dict[str, re.Pattern[str]] = {
    "security": re.compile(r"\b(secur\w*|encrypt\w*|decrypt\w*|tls|ssl|https|password\w*|secret\w*|credential\w*|token\w*|auth\w*|oauth|jwt|mfa|2fa|vulnerab\w*|cve|injection|xss|csrf|"
                           r"sanitiz\w*|sanitis\w*|pii|gdpr|hipaa|pci|privacy|firewall|malware|audit log\w*|rbac|least privilege|certificate\w*|hash\w*|salt\w*|threat\w*|pentest\w*|api keys?)\b", re.I),
    "testing": re.compile(r"\b(test\w*|unit tests?|integration tests?|e2e|end-to-end|coverage|mock\w*|stub\w*|fixture\w*|tdd|bdd|assert\w*|regression|qa|acceptance criteria|flaky|smoke tests?|"
                          r"load tests?|performance tests?|pytest|junit|jest|vitest|cypress|playwright)\b", re.I),
    "architecture": re.compile(r"\b(architect\w*|microservices?|monolith\w*|layer\w*|modules?|boundar\w*|coupling|cohesion|event[- ]driven|message queue\w*|broker|api gateway|service mesh|"
                               r"domain[- ]driven|ddd|bounded context|scalab\w*|availability|resilien\w*|circuit breaker|idempoten\w*|adr|deployment|infrastructure|database per service|"
                               r"dependency direction|dependenc(?:y|ies)|rest api|versioning|observability|caching strateg\w*|high availability|failover|contract\w*)\b", re.I),
    "coding": re.compile(r"\b(naming|names?|format\w*|lint\w*|indent\w*|comment\w*|docstring\w*|function\w*|methods?|class(?:es)?|variables?|constants?|type hints?|typing|imports?|"
                         r"pep ?8|code style|refactor\w*|duplicat\w*|readab\w*|exceptions?|error handling|logging|magic numbers?|camelcase|snake_case|pascalcase|null|async|"
                         r"loops?|lines? (?:long|length)|code review\w*|dead code|todo)\b", re.I),
}
# Ties go to the more specific category: a rule about "testing authentication" is a test rule.
_CATEGORY_PRIORITY = ("testing", "security", "architecture", "coding")


def classify_category(title: str, description: str = "", hint: str = "") -> str:
    """The standard category a rule belongs to: security, testing, architecture or coding. Keyword scoring (free); the title counts double, a section `hint`
    that names a category wins when the rule itself is not clear. Anything unclear is a coding rule (the most common kind)."""
    scores = {c: 2 * len(rx.findall(title)) + len(rx.findall(description)) for c, rx in _CATEGORY_WORDS.items()}
    best = max(scores.values())
    if hint:
        hinted = next((c for c, rx in _CATEGORY_WORDS.items() if rx.search(hint)), None)
        if hinted and (best == 0 or scores[hinted] >= best):
            return hinted
    if best == 0:
        return "coding"
    return next(c for c in _CATEGORY_PRIORITY if scores[c] == best)


class ImportedRule(BaseModel):
    title: str
    description: str = ""
    level: Level = "Required"
    category: str = "coding"  # security | coding | architecture | testing


class ParseResult(BaseModel):
    rules: list[ImportedRule]
    warnings: list[str] = Field(default_factory=list)
    method: str = "parser"  # parser | llm


def detect_level(text: str) -> Level:
    """The level a statement carries: an explicit tag ([Required], "Recommended:") first, then must/shall, should, may; unmarked means Required."""
    m = _TAG.search(text)
    if m:
        return _TAG_LEVEL[(m.group(1) or m.group(2)).lower()]
    if _REQUIRED.search(text):
        return "Required"
    if _RECOMMENDED.search(text):
        return "Recommended"
    if _OPTIONAL.search(text):
        return "Optional"
    return "Required"


def _clean(text: str) -> str:
    text = _TAG.sub(" ", text)
    text = re.sub(r"\*\*|__|`{1}", "", text)  # bold / code markers
    return re.sub(r"\s+", " ", text).strip(" \t-–—:;")


def _shorten(text: str, limit: int = TITLE_MAX) -> str:
    if len(text) <= limit:
        return text
    cut = text[:limit].rsplit(" ", 1)[0].rstrip(",;:- ")
    return cut + "…"


def _to_rule(block: str, heading: str | None = None) -> ImportedRule | None:
    level = detect_level(block if heading is None else f"{heading} {block}")
    first_line, _, rest = block.partition("\n")
    body = _clean(block)
    if heading is None and rest.strip() and len(_clean(first_line)) <= TITLE_MAX and not first_line.rstrip().endswith((".", "!", "?")):
        title, desc = _clean(first_line), _clean(rest)  # a short first line followed by detail lines: title and description
    elif heading is not None:
        title = _clean(heading)
        desc = body
    else:
        m = _SPLIT.match(body)
        if m and len(m.group("title").split()) <= 14:
            title, desc = m.group("title").strip(), m.group("desc").strip()
        else:
            first = _SENTENCE.split(body, maxsplit=1)[0]
            title, desc = first.rstrip("."), body if body != first.rstrip(".") else ""
    full = title.strip(" .:")
    title = _shorten(full)
    if title != full and not desc:
        desc = body  # the title was cut: keep the whole statement as the description
    if len(title) < 3:
        return None
    desc = "" if desc == title else desc
    return ImportedRule(title=title, description=desc, level=level, category=classify_category(title, desc))


def _items(lines: list[str]) -> tuple[list[str], list[str]]:
    """Blocks that start with a list marker (continuation lines join the previous item); also returns the lines before the first marker."""
    blocks: list[list[str]] = []
    pre: list[str] = []
    for line in lines:
        if not line.strip():
            if blocks:
                blocks[-1].append("")  # a blank line ends the item's continuation unless an indented line follows
            continue
        if _MARKER.match(line):
            blocks.append([_MARKER.sub("", line, count=1)])
        elif blocks and (line.startswith((" ", "\t")) or blocks[-1][-1] != ""):
            blocks[-1].append(line.strip())
        elif blocks:
            blocks.append([line.strip()])  # a new unmarked line after a blank one starts its own item
        else:
            pre.append(line.strip())
    return ["\n".join(x for x in b if x) for b in blocks], pre


def _heading_lines(lines: list[str]) -> list[int]:
    """Indexes of the Markdown headings; a `# comment` inside a fenced code block is not one."""
    found: list[int] = []
    fence = ""
    for i, line in enumerate(lines):
        mark = re.match(r"\s{0,3}(`{3,}|~{3,})(.*)$", line)
        if mark and not fence:
            fence = mark.group(1)
        elif mark and mark.group(1).startswith(fence) and not mark.group(2).strip():
            fence = ""
        elif not fence and _HEADING.match(line):
            found.append(i)
    return found


def parse_rules(text: str) -> ParseResult:
    """Rules found in `text` (see the module docstring). Duplicated titles are kept once; at most MAX_RULES are returned."""
    warnings: list[str] = []
    text = (text or "").replace("\r\n", "\n").replace("\r", "\n").strip()
    if len(text) > MAX_CHARS:
        text, _ = text[:MAX_CHARS], warnings.append(f"The text was cut at {MAX_CHARS:,} characters.")
    if not text:
        return ParseResult(rules=[], warnings=["There is no text to read."])
    lines = text.split("\n")
    out: list[ImportedRule] = []

    headings = _heading_lines(lines)
    if len(headings) >= 2:  # one rule per heading, the text under it is the description
        if headings[0] > 0 and "".join(lines[:headings[0]]).strip():
            warnings.append("Text before the first heading was ignored.")
        section = ""  # the last heading that only groups the ones below it ("## Security"): a hint for their category
        for n, i in enumerate(headings):
            end = headings[n + 1] if n + 1 < len(headings) else len(lines)
            body = " ".join(l.strip() for l in lines[i + 1:end] if l.strip())
            if not body and n + 1 < len(headings):
                section = _clean(_HEADING.match(lines[i]).group(1))  # type: ignore[union-attr]
                continue  # a section title with no text of its own (it only groups the headings below it)
            r = _to_rule(body or _HEADING.match(lines[i]).group(1), heading=_HEADING.match(lines[i]).group(1))  # type: ignore[union-attr]
            if r:
                r.category = classify_category(r.title, r.description, section)
                out.append(r)
    else:
        items, pre = _items(lines)
        if len(items) >= 2 or (items and not pre):
            if pre:
                warnings.append(f"{len(pre)} introduction line(s) before the first list item were ignored.")
            out = [r for r in (_to_rule(b) for b in items) if r]
        else:  # plain prose: a rule per sentence that states an obligation, other sentences extend the previous rule
            sentences = [s.strip() for para in re.split(r"\n\s*\n", text) for s in _SENTENCE.split(" ".join(para.split()))]
            current: list[str] = []
            for s in sentences:
                modal = _REQUIRED.search(s) or _RECOMMENDED.search(s) or _OPTIONAL.search(s) or _TAG.search(s)
                if modal or not current:
                    if current:
                        r = _to_rule(" ".join(current))
                        out += [r] if r else []
                    current = [s]
                else:
                    current.append(s)
            if current:
                r = _to_rule(" ".join(current))
                out += [r] if r else []
            if len(out) > 1 or (out and detect_level(text) != "Required"):
                warnings.append("The text is free-form: each sentence that states an obligation became a rule. Check the result, or use AI to structure it.")
    seen: set[str] = set()
    unique = []
    for r in out:
        key = re.sub(r"[^a-z0-9]+", " ", r.title.lower()).strip()
        if key and key not in seen:
            seen.add(key)
            unique.append(r)
    if len(unique) > MAX_RULES:
        warnings.append(f"Only the first {MAX_RULES} of {len(unique)} rules are kept.")
        unique = unique[:MAX_RULES]
    if not unique:
        warnings.append("No rules could be read from the text.")
    return ParseResult(rules=unique, warnings=warnings)


# ---- optional AI extraction (costs tokens; explicit) ------------------------------------------------------------------------------
class ExtractedRule(BaseModel):
    title: str = Field(description="Short imperative title, at most 80 characters")
    description: str = Field(default="", description="One or two sentences with the detail of the rule, in the author's words")
    level: Level = Field(description="Required for must / shall, Recommended for should, Optional for may")
    category: Literal["security", "coding", "architecture", "testing"] = Field(default="coding", description="Which kind of standard the rule belongs to")


class ExtractedRules(BaseModel):
    rules: list[ExtractedRule] = Field(default_factory=list)


def extract_rules_with_llm(text: str, llm: StructuredLLM, log: Callable[[str], None] = lambda _: None) -> ParseResult:
    """Ask the model to turn prose into rules. One call; the text is cut at 30,000 characters to keep the cost bounded."""
    text = (text or "").strip()[:30_000]
    if not text:
        return ParseResult(rules=[], warnings=["There is no text to read."], method="llm")
    log("asking the model to structure the text into rules…")
    res = llm.generate(prompts.STANDARDS_SYSTEM, prompts.STANDARDS_USER.format(text=text), ExtractedRules, "submit_rules", "Submit the rules found in the text.")
    rules = [ImportedRule(title=_shorten(r.title.strip()), description=r.description.strip(), level=r.level, category=r.category) for r in res.rules if len(r.title.strip()) >= 3][:MAX_RULES]
    return ParseResult(rules=rules, method="llm", warnings=[] if rules else ["The model found no rules in the text."])


def to_rule(r: ImportedRule) -> Rule:
    return Rule(title=r.title, description=r.description, level=r.level)
