import io

import pytest
from PIL import Image

from requirements_analysis.attachments import AttachmentError, AttachmentNotFound, AttachmentStore, MAX_BYTES, MAX_PER_REQUIREMENT, TooLarge, clean_filename, for_agent, inspect_image
from requirements_analysis.service import NotFound


def img(w=40, h=30, color=(200, 30, 30), fmt="PNG"):
    b = io.BytesIO()
    Image.new("RGB", (w, h), color).save(b, fmt)
    return b.getvalue()


def test_only_real_images_are_accepted():
    for fmt, ctype in (("PNG", "image/png"), ("JPEG", "image/jpeg"), ("GIF", "image/gif"), ("WEBP", "image/webp")):
        assert inspect_image(img(fmt=fmt))[0] == ctype
    for bad in (b"", b"%PDF-1.4 hi", b"<svg xmlns='http://www.w3.org/2000/svg'><script>alert(1)</script></svg>", b"\x89PNG\r\n\x1a\nnot really", b"GIF89a"):
        with pytest.raises(AttachmentError):
            inspect_image(bad)
    with pytest.raises(TooLarge):
        inspect_image(b"x" * (MAX_BYTES + 1))
    bmp = io.BytesIO()
    Image.new("RGB", (4, 4)).save(bmp, "BMP")
    with pytest.raises(AttachmentError, match="only PNG, JPEG, GIF and WebP"):
        inspect_image(bmp.getvalue())
    assert clean_filename("../../My Screen Shot (1).PNG", "png") == "My Screen Shot (1).png" and clean_filename("", "jpg") == "image.jpg" and clean_filename("a/b\\c<script>.jpeg", "jpg") == "c_script_.jpg"


def test_store_validates_dedupes_limits_and_deletes():
    st = AttachmentStore(":memory:")
    a, created = st.add("p", "REQ-1", "login.png", img(), "  login page ", "ann")
    assert created and (a.content_type, a.width, a.height, a.size, a.caption, a.created_by) == ("image/png", 40, 30, len(img()), "login page", "ann") and len(a.sha256) == 64
    again, created2 = st.add("p", "REQ-1", "same.png", img())
    assert not created2 and again.id == a.id and st.count("p") == 1  # the same picture twice is stored once
    assert st.add("p", "REQ-2", "same.png", img())[1]  # but another requirement may have it
    assert st.read("p", a.id)[1] == img() and [x.id for x in st.list("p", ["REQ-1"])] == [a.id] and st.list("p", []) == [] and len(st.list("p")) == 2
    assert st.set_caption("p", a.id, "x" * 900).caption == "x" * 500
    with pytest.raises(AttachmentNotFound):
        st.get("other-project", a.id)  # never across projects
    for n in range(MAX_PER_REQUIREMENT - 1):
        st.add("p", "REQ-3", f"{n}.png", img(color=(n, n, n)))
    st.add("p", "REQ-3", "last.png", img(color=(250, 250, 250)))
    with pytest.raises(AttachmentError, match="at most"):
        st.add("p", "REQ-3", "too-many.png", img(color=(1, 2, 3)))
    st.delete("p", a.id)
    with pytest.raises(AttachmentNotFound):
        st.delete("p", a.id)
    assert st.delete_project("p") == MAX_PER_REQUIREMENT + 1 and st.count("p") == 0


def test_agent_copies_are_scaled_down_only_when_needed():
    big = img(3000, 2000)
    small_bytes, ctype = for_agent(big, "image/png", 1568)
    assert ctype == "image/png" and Image.open(io.BytesIO(small_bytes)).size == (1568, 1045) and len(small_bytes) < len(big)
    assert for_agent(img(), "image/png")[0] == img()  # already small: untouched
    jpg, ct = for_agent(img(2400, 1200, fmt="JPEG"), "image/jpeg", 800)
    assert ct == "image/jpeg" and Image.open(io.BytesIO(jpg)).size == (800, 400)
    assert for_agent(img(2000, 2000, fmt="GIF"), "image/gif", 500)[1] == "image/png"  # a big still GIF becomes a smaller PNG


@pytest.fixture
def analysed(svc):
    svc.wait(svc.add_requirement("stylesync", title="Pay with gift cards", description="Customers can pay with a gift card", external_id="M1", analyze_impact=False).id, 30)
    svc.wait(svc.start_requirement_plan("stylesync", "M1").id, 60)
    return svc


def test_images_belong_to_their_requirement_only(analysed):
    svc = analysed
    svc.wait(svc.add_requirement("stylesync", title="Pay order", description="pay", external_id="M2", analyze_impact=False).id, 30)
    parent, _ = svc.add_attachment("stylesync", "M1", "overview.png", img(color=(1, 1, 1)), "the whole flow", "ann")
    mine, _ = svc.add_attachment("stylesync", "REQ-SW-02", "pay.png", img(color=(2, 2, 2)), "pay screen")
    other, _ = svc.add_attachment("stylesync", "m2", "create.png", img(color=(3, 3, 3)))  # external id
    assert parent.requirement_id == "REQ-SW-01" and mine.requirement_id == "REQ-SW-02" and other.requirement_id == "REQ-SW-02"

    own = svc.list_attachments("stylesync", "REQ-SW-02")
    assert {(a["filename"], a["scope"]) for a in own} == {("pay.png", "own"), ("create.png", "own")}  # no parent / child images any more
    req_view = svc.list_attachments("stylesync", "M1")
    assert [(a["filename"], a["scope"]) for a in req_view] == [("overview.png", "own")] and "data" not in req_view[0]
    assert {a["requirement_title"] for a in own} == {"Pay order"}
    with pytest.raises(NotFound):
        svc.add_attachment("stylesync", "ghost", "x.png", img())
    with pytest.raises(AttachmentError):
        svc.add_attachment("stylesync", "M1", "x.png", b"not an image")

    a, data, ctype = svc.attachment_content("stylesync", parent.id)
    assert ctype == "image/png" and data == img(color=(1, 1, 1))
    svc.add_attachment("stylesync", "M1", "huge.png", img(2000, 1000, color=(9, 9, 9)))
    huge = next(x for x in svc.list_attachments("stylesync", "M1") if x["filename"] == "huge.png")
    assert Image.open(io.BytesIO(svc.attachment_content("stylesync", huge["id"], 320)[1])).size == (320, 160)  # thumbnail
    assert svc.set_attachment_caption("stylesync", mine.id, "payment screen").caption == "payment screen"
    svc.delete_attachment("stylesync", other.id)
    assert "create.png" not in [x["filename"] for x in svc.list_attachments("stylesync", "M2")]


def test_the_brief_lists_the_images_and_goes_out_of_date_when_they_change(analysed):
    svc = analysed
    rec, status = svc.get_brief("stylesync", "M1")
    assert not status["stale"] and "attachments" not in rec.content and "Attached screenshots" not in rec.markdown  # no images: the brief is unchanged
    svc.add_attachment("stylesync", "M1", "pay.png", img(), "pay screen")
    _, status = svc.get_brief("stylesync", "M1")
    assert status["stale"] and any("attached images" in r for r in status["reasons"])
    new, created = svc.build_brief("stylesync", "M1")
    assert created and new.version == 2 and not svc.get_brief("stylesync", "M1")[1]["stale"]
    assert new.content["attachments"][0]["filename"] == "pay.png" and "## 9. Attached screenshots and images" in new.markdown and "pay screen" in new.markdown
    assert "get_requirement_context" in new.markdown
    assert svc.build_brief("stylesync", "M1")[1] is False  # nothing changed: no new version
    svc.set_attachment_caption("stylesync", svc.list_attachments("stylesync", "M1")[0]["id"], "new caption")
    assert svc.get_brief("stylesync", "M1")[1]["stale"]  # a caption is part of the specification


def test_requirement_context_is_everything_a_coding_agent_needs(analysed):
    svc = analysed
    svc.save_architect_inputs("stylesync", "M1", decisions="Use Stripe", stacks=["Spring Boot"])
    svc.build_brief("stylesync", "M1")  # the brief now carries the architect inputs
    svc.add_attachment("stylesync", "M1", "overview.png", img(color=(1, 1, 1)), "the whole flow")
    svc.add_attachment("stylesync", "M1", "pay.png", img(color=(2, 2, 2)), "pay screen")
    ctx = svc.requirement_context("stylesync", "REQ-SW-01")
    md = ctx["markdown"]
    assert ctx["requirement"] == {"id": "REQ-SW-01", "external_id": "M1", "title": "Pay with gift cards", "kind": "requirement", "status": "In Review"}
    assert "**Status: In Review**" in md and md.startswith("# Context for REQ-SW-01 (M1): Pay with gift cards")
    assert "## The requirement to implement" in md and "The system shall pay with gift cards." in md and "**Tasks**" in md and "TSK-SW-" in md and "Sub-requirement" not in md
    assert "## Implementation brief (v2)" in md and "Use Stripe" in md and "## 2. Architect inputs" in md and "# Implementation brief:" not in md.replace("## Implementation brief (v2)", "")  # the brief: architect inputs, plan, standards ...
    assert "## Tickets" in md and "TSK-SW-" in md
    assert "## Attached screenshots and images (2)" in md and "pay.png" in md and "pay screen" in md and "overview.png" in md
    assert "They follow this text" in md and [a["scope"] for a in ctx["attachments"]] == ["own", "own"] and ctx["brief"]["stale"] is True  # the brief predates the images
    assert svc.requirement_context("stylesync", "M1")["requirement"]["id"] == "REQ-SW-01"

    svc.wait(svc.add_requirement("stylesync", title="New idea", description="not analysed", external_id="M9", analyze_impact=False).id, 30)
    pending = svc.requirement_context("stylesync", "M9")
    assert pending["brief"] is None and "Not available: the requirement has not been analysed" in pending["markdown"]


def test_deleting_a_project_removes_its_images(analysed):
    class Graph:
        def drop_project(self, project_id):
            pass

    svc = analysed
    svc.repos._graph = Graph()
    svc.add_attachment("stylesync", "M1", "a.png", img())
    assert svc.project_footprint("stylesync")["counts"]["images"] == 1
    svc.delete_project("stylesync", "stylesync")
    assert svc.attachments.count("stylesync") == 0
