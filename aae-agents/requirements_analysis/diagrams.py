"""Architecture diagrams (Mermaid) of a requirement: generated from its saved change plan and the architect's inputs."""
from __future__ import annotations

import re
import uuid
from typing import Callable, Literal

from pydantic import BaseModel, Field

from .agent import prompts
from .architect_inputs import architect_text
from .agent.llm import StructuredLLM
from .agent.models import now

HEADERS = ("flowchart", "graph", "sequenceDiagram", "erDiagram", "classDiagram", "stateDiagram", "stateDiagram-v2")
MAX_LINES = 90


class DiagramLLM(BaseModel):
    title: str
    kind: Literal["component", "sequence", "data", "deployment", "flow"] = "component"
    description: str = ""
    mermaid: str


class DiagramSetLLM(BaseModel):
    diagrams: list[DiagramLLM] = Field(min_length=1, max_length=4)


def sanitize_mermaid(text: str) -> str | None:
    """Plain Mermaid source, or None when it clearly is not a diagram (so the caller can fall back)."""
    t = (text or "").strip()
    t = re.sub(r"^```[a-zA-Z]*\s*\n?", "", t)
    t = re.sub(r"\n?```\s*$", "", t).strip()
    t = t.replace("“", '"').replace("”", '"').replace("‘", "'").replace("’", "'")
    lines = [l.rstrip() for l in t.splitlines()]
    first = next((l.strip() for l in lines if l.strip() and not l.strip().startswith("%%")), "")
    if not first.split(" ")[0].rstrip(";") in HEADERS or len(lines) > MAX_LINES:
        return None
    return "\n".join(lines)


def _label(text: str, limit: int = 60) -> str:
    """Safe text for a quoted Mermaid label."""
    t = re.sub(r"[\"'`<>\[\]{}()|#;&\\]", " ", str(text))
    t = re.sub(r"\s+", " ", t).strip()
    return (t[: limit - 1] + "…") if len(t) > limit else t


def heuristic_diagrams(title: str, external_id: str | None, plan: dict, inputs: dict) -> list[dict]:
    """Deterministic component diagram from the change plan (used when the LLM is unavailable or returns invalid Mermaid)."""
    lines = ["flowchart LR", '  req["' + _label(f"{external_id + ': ' if external_id else ''}{title}") + '"]',
             "  classDef new fill:#e6f5ea,stroke:#2fa84f;", "  classDef mod fill:#eaf1ff,stroke:#1463ff;", "  classDef existing fill:#f3f4f6,stroke:#8792a3;"]
    new, mod, existing, n = [], [], [], 0
    for c in plan.get("changes", [])[:14]:
        n += 1
        nid = f"c{n}"
        lines.append(f'  {nid}["{_label(c["component"])}"]')
        lines.append(f"  req --> {nid}")
        (new if c.get("kind") == "create" else existing if c.get("kind") == "verify" else mod).append(nid)
        for ev in c.get("evidence", [])[:1]:
            m = re.match(r"Called by (.+)", ev)
            if m:
                for caller in [x.split(" (")[0] for x in m.group(1).split(", ")][:3]:
                    n += 1
                    lines += [f'  k{n}["{_label(caller)}"]', f"  k{n} --> {nid}"]
                    existing.append(f"k{n}")
    for cls, ids in (("new", new), ("mod", mod), ("existing", existing)):
        if ids:
            lines.append(f"  class {','.join(ids)} {cls};")
    for key, label in (("decisions", "Decision"), ("constraints", "Constraint")):
        if (inputs.get(key) or "").strip():
            lines += [f'  arch_{key}["{label}: {_label(inputs[key], 70)}"]', f"  arch_{key} -.-> req"]
    return [{"title": "Change overview", "kind": "component", "description": "Components touched by the requirement (generated from the change plan).", "mermaid": "\n".join(lines)}]


def plan_digest(plan: dict) -> str:
    out = [f"Overview: {plan.get('overview', '')}"]
    for i, c in enumerate(plan.get("changes", []), 1):
        out.append(f"{i}. {c.get('kind', '').upper()} {c.get('component')} [{c.get('layer')}]: {c.get('description')}" + "".join(f"\n   - {d}" for d in c.get("details", [])[:5])
                   + "".join(f"\n   evidence: {e}" for e in c.get("evidence", [])[:3]))
    for key, title in (("data_model_changes", "Data model"), ("api_changes", "API"), ("config_changes", "Config"), ("test_changes", "Tests")):
        if plan.get(key):
            out.append(f"{title} changes: " + "; ".join(plan[key]))
    if plan.get("steps"):
        out.append("Steps: " + " -> ".join(s["title"] for s in plan["steps"]))
    return "\n".join(out)


class DiagramGenerator:
    def generate(self, title: str, external_id: str | None, description: str, plan: dict, inputs: dict, llm: StructuredLLM | None = None,
                 log: Callable[[str], None] = lambda _: None) -> tuple[list[dict], str, list[str]]:
        """-> (diagrams, source, warnings). Each diagram: {id, title, kind, description, mermaid}."""
        warnings: list[str] = []
        items: list[dict] = []
        source = "heuristic"
        if llm is not None:
            log("generating architecture diagrams (Mermaid) with the LLM…")
            try:
                comps = "\n".join(f"- {c.get('repository', '')}:{c.get('path')}:{c.get('symbol')} ({c.get('relation')})" for c in plan.get("impacted", [])[:20]) or "(none)"
                arch = architect_text(inputs) or "(the architect has not provided inputs)"
                user = prompts.DIAGRAM_USER.format(ext=f" {external_id}" if external_id else "", title=title, description=description or title, architect=arch,
                                                   plan=plan_digest(plan), components=comps)
                res = llm.generate(prompts.DIAGRAM_SYSTEM, user, DiagramSetLLM, "submit_diagrams", "Submit the Mermaid diagrams for the requirement.")
                for d in res.diagrams:
                    src = sanitize_mermaid(d.mermaid)
                    if src is None:
                        warnings.append(f"Dropped diagram '{d.title}': the model did not return valid Mermaid source.")
                        continue
                    items.append({"title": d.title, "kind": d.kind, "description": d.description, "mermaid": src})
                if items:
                    source = "llm"
            except Exception as e:
                warnings.append(f"LLM diagram generation failed: {e}")
        if not items:
            items = heuristic_diagrams(title, external_id, plan, inputs)
            warnings.append("Showing a diagram generated from the change plan only.")
        stamp = now()
        for d in items:
            d["id"] = uuid.uuid4().hex[:8]
            d["generated_at"] = stamp
        return items, source, warnings
