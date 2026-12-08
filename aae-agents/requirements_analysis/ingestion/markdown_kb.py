"""The knowledge base as one Markdown file (``ra_knowledge_base.md``): every chunk with its metadata in a ``<!-- chunk {json} -->`` marker.

It is the source of the knowledge base: edit it to change what the agent retrieves, then run `aae ingest --recreate`.
``load_markdown`` reads the chunks; ``export_markdown`` writes chunks back in the same format (lossless round trip)."""
from __future__ import annotations

import json
import re
from pathlib import Path

from .models import Chunk

FILE_NAME = "ra_knowledge_base.md"
_MARKER = re.compile(r"^<!-- (chunk|document) (\{.*\}) -->$")


class KnowledgeFileError(ValueError):
    pass


def load_markdown(path: Path) -> list[Chunk]:
    """Chunks of the knowledge-base Markdown file. The text of a chunk is everything after its heading and its italic metadata line,
    up to the next marker or the `---` that ends a document."""
    if not path.is_file():
        raise KnowledgeFileError(f"knowledge base file not found: {path}")
    chunks: list[Chunk] = []
    current: dict | None = None
    body: list[str] = []

    def close() -> None:
        if current is None:
            return
        lines = list(body)
        while lines and not lines[0].strip():
            lines.pop(0)
        if lines and lines[0].startswith("### "):  # the heading (section title)
            lines.pop(0)
            while lines and not lines[0].strip():
                lines.pop(0)
        if lines and lines[0].startswith("*") and lines[0].rstrip().endswith("*") and "|" in lines[0]:  # *pages … | technique … | …*
            lines.pop(0)
        text = "\n".join(lines).strip()
        try:
            chunks.append(Chunk.model_validate({**current, "text": text}))
        except Exception as e:
            raise KnowledgeFileError(f"invalid chunk {current.get('chunk_id')}: {e}") from e

    for line in path.read_text(encoding="utf-8").splitlines():
        m = _MARKER.match(line.strip())
        if m or line.strip() == "---":
            close()
            current, body = None, []
            if m and m.group(1) == "chunk":
                current = json.loads(m.group(2))
            continue
        if current is not None:
            body.append(line)
    close()
    if not chunks:
        raise KnowledgeFileError(f"no chunks found in {path}: the `<!-- chunk {{...}} -->` markers are missing")
    return chunks


def export_markdown(chunks: list[Chunk], path: Path) -> None:
    """Write the chunks as the knowledge-base Markdown file (grouped by source, in the given order)."""
    out = ["# Requirements-analysis knowledge base", "",
           "Business-analysis reference material used by the requirements-analysis agent. `aae ingest` loads this file into the Qdrant collection `ra_knowledge`.",
           "", "Do not edit the `<!-- chunk ... -->` / `<!-- document ... -->` marker lines: they carry the chunk ids and the retrieval metadata.", ""]
    source = None
    for c in chunks:
        if c.source != source:
            if source is not None:
                out += ["---", ""]
            source = c.source
            out += [f"<!-- document {json.dumps({'source': c.source})} -->", f"## {c.source}", ""]
        md = c.metadata
        marker = {"chunk_id": c.chunk_id, "source": c.source, "section_title": c.section_title, "metadata": md.model_dump(mode="json")}
        out += [f"<!-- chunk {json.dumps(marker, ensure_ascii=False)} -->", f"### {c.section_title}", "",
                f"*pages {md.page_range.removeprefix('pdf:')} | technique: {md.technique} | operations: {', '.join(md.operation)} | priority: {md.priority_for_agent}*", "",
                c.text, ""]
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(out), encoding="utf-8")
