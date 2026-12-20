import re

from requirements_analysis.config import settings
from requirements_analysis.ingestion.models import OPERATIONS, Chunk
from requirements_analysis.test_analysis.knowledge import load_reference

MAX_TOK = 900  # chunk size target the knowledge base was built with


def by_source(chunks, source):
    return [c for c in chunks if c.source == source]


def test_all_sources_present(chunks):
    assert {c.source for c in chunks} == {"impact_effort_matrix", "babok_v2", "ibm_get_it_right",
                                          "iiba_core_standard", "moscow", "wiegers_prioritization"}


def test_schema_and_unique_ids(chunks):
    assert len({c.chunk_id for c in chunks}) == len(chunks)
    for c in chunks:
        Chunk.model_validate(c.model_dump())
        assert c.metadata.operation and set(c.metadata.operation) <= set(OPERATIONS)
        assert c.text.strip() and "�" not in c.text
        assert not re.search(r"Licensed to|Order ID:|@fattocs", c.text)  # licensee info must not leak


def test_non_intact_chunks_within_size_target(chunks):
    for c in chunks:
        m = c.metadata
        if m.intact or m.is_parent:
            continue
        assert m.token_count <= MAX_TOK * 1.15, (c.chunk_id, m.token_count)


def test_critical_content_stays_intact(chunks):
    def one(substr):
        hits = [c for c in chunks if substr in c.chunk_id and not c.metadata.is_parent]
        assert len(hits) == 1, (substr, [c.chunk_id for c in hits])
        return hits[0]

    moscow = one("moscow::the-moscow-rules").text
    for w in ("Must Have", "Should Have", "Could Have", "Won’t Have this time", "Minimum Usable Subse"):
        assert w in moscow
    wieg = one("prioritization-based-on-value-cost-and-risk").text
    for w in ("Step 1.", "Step 8.", "priority = value %", "Table 2."):
        assert w in wieg
    fd = one("functional-decomposition-technique").text
    assert "Work Breakdown Structure" in fd and "Advantages" in fd and "Disadvantages" in fd
    ibm_c = one("ibm_get_it_right::c-breaking-down-requirements").text
    assert "Set the main goal" in ibm_c and "Define any relationships" in ibm_c and "An example" in ibm_c
    crit = one("ibm_get_it_right::4-criteria").text
    assert "Is it verifiable?" in crit and "Check the requirements as a set" in crit
    ei = [c for c in chunks if c.source == "impact_effort_matrix"]
    assert len(ei) <= 2
    assert "Quick wins" in ei[1].text and "Hard slogs" in ei[1].text
    cls = one("iiba_core_standard::1-5").text
    assert all(w in cls for w in ("Business requirements", "Stakeholder requirements", "Solution requirements",
                                  "Transition requirements"))


def test_babok_limited_to_chapter_6_and_functional_decomposition(chunks):
    pages = set()
    for c in by_source(chunks, "babok_v2"):
        a = int(re.findall(r"\d+", c.metadata.page_range)[0])
        pages.add(a)
        assert 105 <= a <= 126 or 180 <= a <= 182
    assert any(p >= 180 for p in pages)


def test_ibm_decoded_and_selective(chunks):
    text = " ".join(c.text for c in by_source(chunks, "ibm_get_it_right"))
    assert "Is it correct?" in text and "The goal" in text
    titles = " ".join(c.section_title for c in by_source(chunks, "ibm_get_it_right"))
    assert "Notices" not in titles and "About this Manual" not in titles


def test_parent_child_links(chunks):
    ids = {c.chunk_id for c in chunks}
    parents = [c for c in chunks if c.metadata.is_parent]
    assert parents
    for c in chunks:
        if c.metadata.parent_id:
            assert c.metadata.parent_id in ids


def test_decomposition_and_effort_tags(chunks):
    assert any(c.metadata.supports_token_effort and "effort_estimation" in c.metadata.operation for c in chunks)
    for op in OPERATIONS:  # the testing operations come with the reference of the test analysis agent
        assert any(op in c.metadata.operation for c in [*chunks, *load_reference()]), op
    assert {c.metadata.decomposition_level for c in chunks} >= {"high_level", "module", "sub_module"}


def test_ingest_adds_the_testing_reference_to_the_bundled_knowledge_only(chunks, embedder):
    from requirements_analysis.ingestion.load import ingest_knowledge
    from requirements_analysis.knowledge_store import KnowledgeStore, make_client

    bundled = ingest_knowledge(KnowledgeStore(make_client(":memory:"), embedder))
    assert bundled["total"] == len(chunks) + len(load_reference())
    own = ingest_knowledge(KnowledgeStore(make_client(":memory:"), embedder), file=settings.knowledge_file)
    assert own["total"] == len(chunks)
