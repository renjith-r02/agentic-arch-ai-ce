import json

import pytest
from mcp.client import Client


async def call(c, tool, **args):
    return await c.call_tool(tool, args)


def data(r):
    return r.structured_content.get("result", r.structured_content) if r.structured_content else json.loads(r.content[0].text)


async def test_tools_listed(mcp_server):
    async with Client(mcp_server) as c:
        names = {t.name for t in (await c.list_tools()).tools}
    assert names == {"list_projects", "create_project", "analyze_requirements", "get_analysis_job",
                     "list_prioritized_requirements", "get_requirement", "adjust_requirement_priority",
                     "export_backlog", "search_knowledge", "list_standards", "get_standard", "add_requirement", "list_repositories", "add_repository", "scan_repository", "query_code_graph", "generate_repository_markdown", "get_requirement_impact", "search_code", "analyze_requirement_changes", "get_requirement_change_plan", "save_architect_inputs", "get_project_architect_inputs", "analyze_ticket", "get_agent_requirements", "assign_requirement", "import_implemented_requirements", "get_test_cases", "design_test_cases", "run_test_cases", "get_requirement_work", "complete_requirement_tasks", "save_project_architect_inputs", "get_requirement_diagrams", "combine_requirement_diagrams", "get_project_architecture", "get_project_deletion_preview", "delete_project", "set_requirement_status", "create_standard", "import_standard_rules", "import_standard_rules_grouped", "delete_standard_rules", "get_requirement_context", "list_requirement_attachments", "get_attachment", "add_requirement_attachment", "find_related_code", "find_requirements_for_class", "get_traceability", "list_classes_by_purpose", "refine_class_purposes", "list_agents", "create_agent", "get_agent_work", "list_tickets", "get_ticket", "create_ticket", "update_ticket", "get_implementation_brief", "list_implementation_briefs", "get_portfolio_overview"}


async def test_analyze_review_adjust_export(mcp_server):
    async with Client(mcp_server) as c:
        assert {p["id"] for p in data(await call(c, "list_projects"))} >= {"stylesync"}
        r = data(await call(c, "analyze_requirements", project_id="stylesync", text="M1 Sign in\nM2 Pay", name="mcp"))
        assert r["status"] == "succeeded" and r["total"] == 2 and r["topRequirements"][0]["rank"] == 1
        lst = data(await call(c, "list_prioritized_requirements", project_id="stylesync", min_priority="High"))
        assert lst["returned"] >= 1 and all(x["priority"] == "High" for x in lst["requirements"])
        last = data(await call(c, "list_prioritized_requirements", project_id="stylesync"))["requirements"][-1]["id"]
        adj = data(await call(c, "adjust_requirement_priority", project_id="stylesync", requirement_id=last,
                              priority="High", rank=1, note="exec", by="claude"))
        assert adj["humanPriority"] == "High" and adj["overriddenByHuman"] and adj["rank"] == 1
        assert data(await call(c, "get_requirement", project_id="stylesync", requirement_id=last))["history"]
        md = await call(c, "export_backlog", project_id="stylesync", format="md")
        assert "| # | ID |" in md.content[0].text
        hits = data(await call(c, "search_knowledge", query="MoSCoW must have", operations=["prioritization"], limit=2))
        assert 0 < len(hits) <= 2


async def test_async_job_and_errors(mcp_server):
    async with Client(mcp_server) as c:
        j = data(await call(c, "analyze_requirements", project_id="stylesync", text="x", wait=False))
        assert j["status"] in ("queued", "running", "succeeded")
        assert data(await call(c, "get_analysis_job", job_id=j["jobId"]))["jobId"] == j["jobId"]
        bad = await c.call_tool("analyze_requirements", {"project_id": "ghost", "text": "x"})
        assert bad.is_error
        dup = await c.call_tool("create_project", {"name": "stylesync wardrobe"})
        assert dup.is_error


async def test_resources(mcp_server):
    async with Client(mcp_server) as c:
        res = await c.read_resource("aae://projects")
        assert "StyleSync" in res.contents[0].text


async def test_standards_tools(mcp_server):
    async with Client(mcp_server) as c:
        coding = data(await call(c, "list_standards", category="coding"))
        assert {s["techStack"] for s in coding} == {"Python", "Spring Boot", "Java", "Unix"}
        std = data(await call(c, "get_standard", standard_id="coding-spring-boot"))
        assert std["version"] == "1.0" and any("constructor injection" in r["title"] for r in std["rules"])
        assert (await c.call_tool("get_standard", {"standard_id": "ghost"})).is_error


async def test_add_requirement_and_external_ids(mcp_server):
    async with Client(mcp_server) as c:
        first = data(await call(c, "add_requirement", project_id="stylesync", title="Gift cards", external_id="JIRA-42"))
        assert first["status"] == "succeeded" and len(first["added"]) == 1
        assert {a["externalId"] for a in first["added"]} == {"JIRA-42"}
        assert all(a["id"].startswith("REQ-") for a in first["added"])
        second = data(await call(c, "add_requirement", project_id="stylesync", title="Wishlist"))
        assert second["total"] == 2 and len(second["added"]) == 1
        assert (await c.call_tool("add_requirement", {"project_id": "stylesync", "title": "x", "external_id": "jira-42"})).is_error
        got = data(await call(c, "get_requirement", project_id="stylesync", requirement_id="JIRA-42"))
        assert got["id"].startswith("REQ-") and got["externalId"] == "JIRA-42" and got["tasks"] and "subTasks" not in got
        adj = data(await call(c, "adjust_requirement_priority", project_id="stylesync", requirement_id="JIRA-42", priority="Low"))
        assert adj["humanPriority"] == "Low"


async def test_repository_tools(mcp_server, tmp_path):
    repo = tmp_path / "svc"
    repo.mkdir()
    (repo / "Dockerfile").write_text("FROM python:3.13\n")
    async with Client(mcp_server) as c:
        added = data(await call(c, "add_repository", project_id="stylesync", location=str(repo)))
        assert added["repository"]["stacks"] == ["docker"] and added["configFile"].endswith(".aae-repo.config")
        assert (repo / ".aae-repo.config").exists() and added["scanJob"] is None
        scanned = data(await call(c, "scan_repository", project_id="stylesync", repository_id=added["repository"]["id"]))
        assert scanned["status"] == "succeeded" and scanned["repository"]["status"] == "scanned" and scanned["repository"]["graphNodes"] == 2
        assert [r["name"] for r in data(await call(c, "list_repositories", project_id="stylesync"))] == ["svc"]
        assert data(await call(c, "query_code_graph", project_id="stylesync", cypher="MATCH (n) RETURN n.name"))["rows"] == [["x"]]
        assert (await c.call_tool("query_code_graph", {"project_id": "stylesync", "cypher": "MATCH (n) DETACH DELETE n"})).is_error
        assert (await c.call_tool("add_repository", {"project_id": "aae", "location": str(repo)})).is_error  # already bound


async def test_impact_tools(mcp_server, tmp_path):
    from test_impact import FakeGraph as ImpactGraph, repo as impact_repo, units

    from conftest import HashEmbedder
    from requirements_analysis.impact import ImpactAnalyzer
    from requirements_analysis.knowledge_store import make_client
    from requirements_analysis.repos.code_index import CodeIndex
    from aae_mcp import server

    svc = server.service()
    index = CodeIndex(make_client(":memory:"), HashEmbedder())
    root = tmp_path / "x"
    root.mkdir()
    r = impact_repo(root)
    r.project_id = "stylesync"
    svc.repos.store.add(r)
    index.index_repository(r, units(r.path))
    svc.code_index = index
    svc.impact = ImpactAnalyzer(index, lambda: ImpactGraph(), svc.repos.store)
    async with Client(mcp_server) as c:
        added = data(await call(c, "add_requirement", project_id="stylesync", title="Pay orders with gift cards", description="pay by card", external_id="JIRA-42"))
        assert added["impact"]["risk"] == "High" and added["impact"]["endpoints"] == ["POST /orders"]
        again = data(await call(c, "get_requirement_impact", project_id="stylesync", requirement_id="JIRA-42"))
        assert again["components"] and again["requirement_external_id"] == "JIRA-42"
        skipped = data(await call(c, "add_requirement", project_id="stylesync", title="Skip", external_id="S-1", analyze_impact=False))
        assert "impact" not in skipped
        ran = data(await call(c, "get_requirement_impact", project_id="stylesync", requirement_id="S-1"))
        assert ran["components"]
        hits = data(await call(c, "search_code", project_id="stylesync", query="charge the card", kinds=["function"], limit=2))
        assert hits and hits[0]["kind"] == "function" and "snippet" in hits[0]


async def test_analyze_requirement_changes_does_not_add_to_the_backlog(mcp_server):
    async with Client(mcp_server) as c:
        r = await c.call_tool("analyze_requirement_changes", {"project_id": "stylesync", "title": "Pay with gift cards", "description": "by card", "external_id": "G-1"})
        text = r.content[0].text
        assert text.startswith("# Change plan: Pay with gift cards (G-1)") and "## Required changes" in text and "app/orders.py:create_order" in text
        as_json = data(await call(c, "analyze_requirement_changes", project_id="stylesync", title="Pay with gift cards", format="json"))
        assert as_json["estimated_effort_tokens"] == 24000
        assert (await c.call_tool("list_prioritized_requirements", {"project_id": "stylesync"})).is_error  # still no backlog


async def test_saved_change_plan_for_a_backlog_requirement(mcp_server):
    async with Client(mcp_server) as c:
        await call(c, "add_requirement", project_id="stylesync", title="Pay for orders", external_id="M1", analyze_impact=False)
        md = (await c.call_tool("get_requirement_change_plan", {"project_id": "stylesync", "requirement_id": "M1"})).content[0].text
        assert md.startswith("# Change plan: Pay for orders (M1)")
        from aae_mcp import server

        assert server.service().get_plan("stylesync", "M1")["plan"]["title"] == "Pay for orders"  # saved
        again = data(await call(c, "get_requirement_change_plan", project_id="stylesync", requirement_id="M1", format="json"))
        assert again["external_id"] == "M1"
        assert (await c.call_tool("get_requirement_change_plan", {"project_id": "stylesync", "requirement_id": "ghost"})).is_error


async def test_architecture_diagrams_via_mcp(mcp_server):
    async with Client(mcp_server) as c:
        await call(c, "add_requirement", project_id="stylesync", title="Pay with gift cards", external_id="M1", analyze_impact=False)
        assert (await c.call_tool("get_requirement_diagrams", {"project_id": "stylesync", "requirement_id": "M1", "rerun": True})).is_error  # not analyzed yet
        await c.call_tool("get_requirement_change_plan", {"project_id": "stylesync", "requirement_id": "M1"})
        d = data(await call(c, "get_requirement_diagrams", project_id="stylesync", requirement_id="M1"))
        assert [x["title"] for x in d["items"]] == ["Component view", "Payment flow"] and d["stale"] is False
        saved = data(await call(c, "save_architect_inputs", project_id="stylesync", requirement_id="M1", decisions="Use Adyen", by="claude"))
        assert saved["decisions"] == "Use Adyen" and saved["revision"] == 1
        assert data(await call(c, "get_requirement_diagrams", project_id="stylesync", requirement_id="M1"))["stale"] is True
        assert data(await call(c, "get_requirement_diagrams", project_id="stylesync", requirement_id="M1", rerun=True))["stale"] is False


async def test_combined_architecture_via_mcp(mcp_server):
    async with Client(mcp_server) as c:
        assert (await c.call_tool("combine_requirement_diagrams", {"project_id": "stylesync"})).is_error  # nothing to combine yet
        await call(c, "add_requirement", project_id="stylesync", title="Pay with gift cards", external_id="M1", analyze_impact=False)
        await c.call_tool("get_requirement_change_plan", {"project_id": "stylesync", "requirement_id": "M1"})
        v = data(await call(c, "combine_requirement_diagrams", project_id="stylesync", name="Whole"))
        assert v["name"] == "Whole" and v["items"][0]["mermaid"].startswith("flowchart") and v["stale"] is False
        assert [x["name"] for x in data(await call(c, "get_project_architecture", project_id="stylesync"))] == ["Whole"]


async def test_implementation_brief_for_code_generation(mcp_server):
    async with Client(mcp_server) as c:
        await call(c, "add_requirement", project_id="stylesync", title="Pay with gift cards", external_id="M1", analyze_impact=False)
        assert (await c.call_tool("get_implementation_brief", {"project_id": "stylesync", "requirement_id": "M1"})).is_error  # not analyzed yet
        await call(c, "save_architect_inputs", project_id="stylesync", requirement_id="M1", decisions="Use Stripe", constraints="No direct DB access")
        await c.call_tool("get_requirement_change_plan", {"project_id": "stylesync", "requirement_id": "M1"})  # analysis saves the brief
        prompt = (await c.call_tool("get_implementation_brief", {"project_id": "stylesync", "requirement_id": "M1"})).content[0].text
        assert "You are a senior software engineer implementing ONE requirement" in prompt and "Use Stripe" in prompt and "```mermaid" in prompt and "OUT OF DATE" not in prompt
        md = (await c.call_tool("get_implementation_brief", {"project_id": "stylesync", "requirement_id": "M1", "format": "markdown"})).content[0].text
        assert "# Implementation brief: Pay with gift cards (M1)" in md and "You are a senior software engineer" not in md
        js = data(await call(c, "get_implementation_brief", project_id="stylesync", requirement_id="M1", format="json"))
        assert js["version"] == 1 and js["architect_inputs"]["decisions"] == "Use Stripe" and js["stale"] is False
        await call(c, "save_architect_inputs", project_id="stylesync", requirement_id="M1", decisions="Use Adyen")
        assert "OUT OF DATE" in (await c.call_tool("get_implementation_brief", {"project_id": "stylesync", "requirement_id": "M1"})).content[0].text
        refreshed = (await c.call_tool("get_implementation_brief", {"project_id": "stylesync", "requirement_id": "M1", "refresh": True})).content[0].text
        assert "brief v2" in refreshed and "Use Adyen" in refreshed and "OUT OF DATE" not in refreshed
        assert [b["version"] for b in data(await call(c, "list_implementation_briefs", project_id="stylesync"))] == [2]


async def test_portfolio_overview(mcp_server):
    async with Client(mcp_server) as c:
        o = data(await call(c, "get_portfolio_overview"))
        assert o["totals"]["projects"] == 2 and o["totals"]["standards"] == 7 and {p["project"]["id"] for p in o["projects"]} == {"aae", "stylesync"}


async def test_architect_stacks_flow_into_the_brief_via_mcp(mcp_server):
    async with Client(mcp_server) as c:
        await call(c, "add_requirement", project_id="stylesync", title="Pay with gift cards", external_id="M1", analyze_impact=False)
        saved = data(await call(c, "save_architect_inputs", project_id="stylesync", requirement_id="M1", decisions="Use Stripe", stacks=["Spring Boot"]))
        assert saved["stacks"] == ["Spring Boot"]
        await c.call_tool("get_requirement_change_plan", {"project_id": "stylesync", "requirement_id": "M1"})
        md = (await c.call_tool("get_implementation_brief", {"project_id": "stylesync", "requirement_id": "M1", "format": "markdown"})).content[0].text
        assert "Coding standard stacks (binding):** Spring Boot" in md and "(chosen by the architect)" in md


async def test_tickets_via_mcp(mcp_server):
    async with Client(mcp_server) as c:
        await call(c, "add_requirement", project_id="stylesync", title="Pay with gift cards", external_id="M1", analyze_impact=False)
        await c.call_tool("get_requirement_change_plan", {"project_id": "stylesync", "requirement_id": "M1"})  # the brief's tasks become tickets
        lst = data(await call(c, "list_tickets", project_id="stylesync"))
        tasks = data(await call(c, "list_tickets", project_id="stylesync", type="task"))
        assert tasks and all(t["reporter"] == "analysis" and t["parent_key"] is None for t in tasks) and {t["type"] for t in lst} == {"task"}
        acr = data(await call(c, "create_ticket", project_id="stylesync", type="architecture-change-request", title="Gift cards"))
        made = data(await call(c, "create_ticket", project_id="stylesync", type="bug", title="Gift card rounding", parent_key=acr["key"], priority="High"))
        for gone in ("requirement", "sub-task", "adr", "artifact-update"):
            assert (await c.call_tool("create_ticket", {"project_id": "stylesync", "type": gone, "title": "x"})).is_error
        moved = data(await call(c, "update_ticket", project_id="stylesync", key=acr["key"], status="in-progress", comment="on it", assignee="bob"))
        assert moved["status"] == "in-progress" and moved["assignee"] == "bob" and moved["comments"][0]["body"] == "on it" and moved["children"][0]["key"] == made["key"]
        assert (await c.call_tool("update_ticket", {"project_id": "stylesync", "key": acr["key"], "status": "done"})).is_error  # the bug is still open


async def test_agent_work_queue_via_mcp(mcp_server):
    async with Client(mcp_server) as c:
        assert "Code Generation Agent" in [a["name"] for a in data(await call(c, "list_agents"))]
        mine = data(await call(c, "create_ticket", project_id="stylesync", type="task", title="Implement endpoint", assignee="Code Generation Agent"))
        assert mine["assignee_type"] == "agent"
        data(await call(c, "create_ticket", project_id="stylesync", type="task", title="Human task", assignee="bob"))
        queue = data(await call(c, "get_agent_work", project_id="stylesync", agent="code-generation"))
        assert [t["key"] for t in queue] == [mine["key"]]
        done = data(await call(c, "update_ticket", project_id="stylesync", key=mine["key"], status="in-progress", comment="starting", by="Code Generation Agent"))
        assert done["status"] == "in-progress" and done["comments"][0]["author"] == "Code Generation Agent"
        data(await call(c, "update_ticket", project_id="stylesync", key=mine["key"], status="done", by="Code Generation Agent"))
        assert data(await call(c, "get_agent_work", project_id="stylesync", agent="Code Generation Agent")) == []
        assert len(data(await call(c, "get_agent_work", project_id="stylesync", agent="Code Generation Agent", include_done=True))) == 1
        assert (await c.call_tool("get_agent_work", {"project_id": "stylesync", "agent": "ghost"})).is_error


async def test_delete_project_via_mcp(mcp_server):
    async with Client(mcp_server) as c:
        await call(c, "add_requirement", project_id="stylesync", title="Pay", external_id="M1", analyze_impact=False)
        pre = data(await call(c, "get_project_deletion_preview", project_id="stylesync"))
        assert pre["counts"]["requirements"] == 1 and pre["project"]["name"] == "StyleSync Wardrobe"
        assert (await c.call_tool("delete_project", {"project_id": "stylesync", "confirm_name": "wrong"})).is_error
        assert "stylesync" in [p["id"] for p in data(await call(c, "list_projects"))]
        gone = data(await call(c, "delete_project", project_id="stylesync", confirm_name="StyleSync Wardrobe"))
        assert gone["deleted"]["id"] == "stylesync" and gone["removed"]["requirements"] == 1
        assert "stylesync" not in [p["id"] for p in data(await call(c, "list_projects"))]


async def test_class_purposes_and_requirement_matching_via_mcp(mcp_server, tmp_path):
    import subprocess

    d = tmp_path / "shop"
    d.mkdir()
    (d / "app.py").write_text("x = 1\n")
    subprocess.run(["git", "init", "-q", "-b", "main", str(d)], check=True)
    async with Client(mcp_server) as c:
        for ext, title in (("M1", "Create order"), ("M2", "Pay order"), ("M3", "Export report")):  # REQ-SW-01..03
            await call(c, "add_requirement", project_id="stylesync", title=title, external_id=ext, analyze_impact=False)
        added = data(await call(c, "add_repository", project_id="stylesync", location=str(d)))
        data(await call(c, "scan_repository", project_id="stylesync", repository_id=added["repository"]["id"]))  # waits; describes the classes by purpose
        classes = data(await call(c, "list_classes_by_purpose", project_id="stylesync"))
        assert {x["name"] for x in classes["classes"]} == {"PaymentService", "OrderService", "ReportExporter", "TestOrders"}
        related = data(await call(c, "find_related_code", project_id="stylesync", requirement_id="REQ-SW-02", limit=2))
        assert related["classes"][0]["name"] == "PaymentService" and related["requirement"]["title"] == "Pay order"
        back = data(await call(c, "find_requirements_for_class", project_id="stylesync", class_name="ReportExporter"))
        assert back["requirements"][0]["id"] == "REQ-SW-03"
        t = data(await call(c, "get_traceability", project_id="stylesync", min_relevance=3.0))
        assert t["summary"]["requirements"] == 3 and "coverage" in t["summary"]
        assert (await c.call_tool("find_related_code", {"project_id": "stylesync", "requirement_id": "ghost"})).is_error
        assert (await c.call_tool("find_requirements_for_class", {"project_id": "stylesync", "class_name": "Missing"})).is_error


def _png(w=40, h=30, color=(200, 30, 30)):
    import io

    from PIL import Image

    b = io.BytesIO()
    Image.new("RGB", (w, h), color).save(b, "PNG")
    return b.getvalue()


async def test_screenshots_and_full_context_for_a_coding_agent(mcp_server, tmp_path):
    import base64
    import io

    from PIL import Image

    async with Client(mcp_server) as c:
        await call(c, "add_requirement", project_id="stylesync", title="Pay with gift cards", external_id="M1", analyze_impact=False)
        await c.call_tool("get_requirement_change_plan", {"project_id": "stylesync", "requirement_id": "M1"})
        a = data(await call(c, "add_requirement_attachment", project_id="stylesync", requirement_id="M1", image_base64=base64.b64encode(_png(2400, 1200)).decode(), filename="flow.png", caption="the whole flow"))
        assert a["filename"] == "flow.png" and a["created"] is True and (a["width"], a["height"]) == (2400, 1200)
        shot = tmp_path / "pay.png"
        shot.write_bytes(_png(color=(1, 2, 3)))
        data(await call(c, "add_requirement_attachment", project_id="stylesync", requirement_id="REQ-SW-01", file_path=str(shot), caption="pay screen"))
        for bad in ({"image_base64": base64.b64encode(b"nope").decode()}, {"file_path": str(tmp_path / "missing.png")}, {}, {"image_base64": "AAAA", "file_path": str(shot)}):
            assert (await c.call_tool("add_requirement_attachment", {"project_id": "stylesync", "requirement_id": "M1", **bad})).is_error

        listed = data(await call(c, "list_requirement_attachments", project_id="stylesync", requirement_id="REQ-SW-01"))
        assert {(x["filename"], x["scope"]) for x in listed} == {("flow.png", "own"), ("pay.png", "own")} and "sha256" not in listed[0]  # same second: no fixed order

        r = await call(c, "get_requirement_context", project_id="stylesync", requirement_id="REQ-SW-01")
        kinds = [b.type for b in r.content]
        assert kinds == ["text", "image", "image"]  # the document, then the pictures
        text = r.content[0].text
        assert "# Context for REQ-SW-01" in text and "## Implementation brief" in text and "## Attached screenshots and images (2)" in text and "pay screen" in text and "the whole flow" in text
        assert "TSK-SW-" in text and "TC-SW-" in text and "## Tickets" in text
        sizes = [Image.open(io.BytesIO(base64.b64decode(b.data))).size for b in r.content[1:]]
        assert sorted(sizes) == [(40, 30), (1568, 784)] and all(b.mime_type == "image/png" for b in r.content[1:])  # the 2400 px screenshot is scaled for the agent; the stored original is untouched
        small = await call(c, "get_requirement_context", project_id="stylesync", requirement_id="REQ-SW-01", max_dimension=400, max_images=1)
        assert [b.type for b in small.content] == ["text", "image"] and "1 more image(s) are attached" in small.content[0].text
        assert [b.type for b in (await call(c, "get_requirement_context", project_id="stylesync", requirement_id="M1", include_images=False)).content] == ["text"]

        one = await call(c, "get_attachment", project_id="stylesync", attachment_id=next(x["id"] for x in listed if x["filename"] == "flow.png"), max_dimension=600)
        assert [b.type for b in one.content] == ["text", "image"] and "flow.png (2400x1200)" in one.content[0].text and "the whole flow" in one.content[0].text
        assert Image.open(io.BytesIO(base64.b64decode(one.content[1].data))).size == (600, 300)
        assert (await c.call_tool("get_attachment", {"project_id": "stylesync", "attachment_id": "nope"})).is_error
        assert (await c.call_tool("get_requirement_context", {"project_id": "stylesync", "requirement_id": "ghost"})).is_error
        # the brief now lists the pictures, and a coding agent that only reads the brief is told where to get them
        brief = (await c.call_tool("get_implementation_brief", {"project_id": "stylesync", "requirement_id": "M1", "format": "markdown", "refresh": True})).content[0].text
        assert "## 9. Attached screenshots and images" in brief and "get_requirement_context" in brief and "flow.png" in brief


async def test_requirement_status_via_mcp(mcp_server):
    async with Client(mcp_server) as c:
        await call(c, "add_requirement", project_id="stylesync", title="Pay with gift cards", external_id="M1", analyze_impact=False)
        rows = data(await call(c, "list_prioritized_requirements", project_id="stylesync"))["requirements"]
        assert {r["status"] for r in rows} == {"In Review"}
        one = data(await call(c, "set_requirement_status", project_id="stylesync", requirement_id="M1", status="Approved", note="ready", by="ann"))
        assert one["updated"] == [{"id": "REQ-SW-01", "externalId": "M1", "title": "Pay with gift cards", "status": "Approved"}] and one["requirement"]["status"] == "Approved"
        approved = data(await call(c, "list_prioritized_requirements", project_id="stylesync", status=["Approved"]))
        assert [r["id"] for r in approved["requirements"]] == ["REQ-SW-01"]
        detail = data(await call(c, "get_requirement", project_id="stylesync", requirement_id="REQ-SW-01"))
        assert detail["status"] == "Approved" and detail["statusHistory"][0]["by"] == "ann" and detail["statusHistory"][0]["note"] == "ready"
        assert data(await call(c, "set_requirement_status", project_id="stylesync", requirement_id="M1", status="Deferred"))["requirement"]["status"] == "Deferred"
        for gone in ("Done", "Draft", "Rejected"):
            assert (await c.call_tool("set_requirement_status", {"project_id": "stylesync", "requirement_id": "M1", "status": gone})).is_error
        assert (await c.call_tool("set_requirement_status", {"project_id": "stylesync", "requirement_id": "ghost", "status": "Approved"})).is_error


async def test_standards_rules_from_text_and_deletion_via_mcp(mcp_server):
    async with Client(mcp_server) as c:
        before = data(await call(c, "get_standard", standard_id="coding-python"))
        n = len(before["rules"])
        r = data(await call(c, "import_standard_rules", standard_id="coding-python", text="- [Recommended] Use type hints: annotate public functions\n- Never print secrets\n- Format and lint with ruff: dup"))
        assert r["added"] == 2 and r["skipped_duplicates"] == 1 and r["method"] == "parser" and [x["level"] for x in r["rules"]][:2] == ["Recommended", "Required"]
        assert len(data(await call(c, "get_standard", standard_id="coding-python"))["rules"]) == n  # get_standard shows only PUBLISHED rules: the import is a draft
        assert data(await call(c, "list_standards", category="coding"))[0]["hasDraft"] in (True, False)
        assert (await c.call_tool("import_standard_rules", {"standard_id": "coding-python", "text": "???"})).is_error
        assert (await c.call_tool("import_standard_rules", {"standard_id": "ghost", "text": "- Must do x"})).is_error
        assert (await c.call_tool("delete_standard_rules", {"standard_id": "coding-python"})).is_error  # neither ids nor delete_all
        assert (await c.call_tool("delete_standard_rules", {"standard_id": "coding-python", "rule_ids": ["a"], "delete_all": True})).is_error
        assert (await c.call_tool("delete_standard_rules", {"standard_id": "coding-python", "rule_ids": ["nope"]})).is_error
        gone = data(await call(c, "delete_standard_rules", standard_id="coding-python", delete_all=True))
        assert gone == {"removed": n + 2, "total": 0}
        assert len(data(await call(c, "get_standard", standard_id="coding-python"))["rules"]) == n  # published untouched


async def test_standards_can_be_set_per_technology_via_mcp(mcp_server):
    async with Client(mcp_server) as c:
        assert [(s["id"], s["techStack"]) for s in data(await call(c, "list_standards", category="security"))] == [("security", None)]
        made = data(await call(c, "create_standard", category="security", tech_stack="Python", by="ann"))
        assert made == {"id": "security-python", "category": "security", "techStack": "Python", "title": "Python Security Standards"}
        assert [(s["id"], s["techStack"]) for s in data(await call(c, "list_standards", category="security"))] == [("security", None), ("security-python", "Python")]
        assert data(await call(c, "import_standard_rules", standard_id="security-python", text="- Pin dependencies\n- Never print secrets"))["added"] == 2
        assert (await c.call_tool("create_standard", {"category": "security", "tech_stack": "python"})).is_error  # already there
        assert (await c.call_tool("create_standard", {"category": "coding"})).is_error  # a coding standard needs a technology


async def test_import_rules_grouped_by_category_via_mcp(mcp_server):
    async with Client(mcp_server) as c:
        r = data(await call(c, "import_standard_rules_grouped", text="- Encrypt traffic with TLS\n- Use type hints\n- Unit tests must cover new code", tech_stack="Python"))
        assert {g["category"]: g["standard_id"] for g in r["groups"]} == {"security": "security-python", "coding": "coding-python", "testing": "testing-python"}
        r = data(await call(c, "import_standard_rules_grouped", text="- Use type hints"))
        assert r["unplaced"] == ["Use type hints"] and r["groups"] == []


async def test_standards_tagged_on_tickets_via_mcp(mcp_server):
    async with Client(mcp_server) as c:
        made = data(await call(c, "create_ticket", project_id="stylesync", type="task", title="Add endpoint", standards=[{"id": "security", "version": "1.0"}]))
        assert made["standards"] == [{"id": "security", "version": "1.0"}]
        got = data(await call(c, "get_ticket", project_id="stylesync", key=made["key"]))
        assert got["standards"][0]["rules"] and got["standards"][0]["version"] == "1.0" and "Standards to follow" in got["standards_markdown"]
        upd = data(await call(c, "update_ticket", project_id="stylesync", key=made["key"], standards=[{"id": "coding-python"}]))
        assert [(s["id"], s["version"]) for s in upd["standards"]] == [("coding-python", "1.0")]
        assert (await c.call_tool("update_ticket", {"project_id": "stylesync", "key": made["key"], "standards": [{"id": "security", "version": "7"}]})).is_error
        assert data(await call(c, "update_ticket", project_id="stylesync", key=made["key"], standards=[]))["standards"] == []


async def test_update_ticket_sets_custom_tags(mcp_server):
    async with Client(mcp_server) as c:
        made = data(await call(c, "create_ticket", project_id="stylesync", type="task", title="Gift card screen", labels=["layer:ui"]))
        tagged = data(await call(c, "update_ticket", project_id="stylesync", key=made["key"], labels=["layer:ui", "sprint:24", "release:2026-12-15"]))
        assert tagged["labels"] == ["layer:ui", "sprint:24", "release:2026-12-15"]
        assert data(await call(c, "update_ticket", project_id="stylesync", key=made["key"], comment="no tag change"))["labels"] == tagged["labels"]
        assert data(await call(c, "update_ticket", project_id="stylesync", key=made["key"], labels=[]))["labels"] == []


async def test_architect_inputs_saved_once_for_the_project(mcp_server):
    async with Client(mcp_server) as c:
        assert data(await call(c, "get_project_architect_inputs", project_id="stylesync"))["revision"] == 0
        saved = data(await call(c, "save_project_architect_inputs", project_id="stylesync", decisions="Use Stripe", stacks=["Python"], by="claude"))
        assert saved["decisions"] == "Use Stripe" and saved["revision"] == 1 and saved["updated_by"] == "claude"
        assert data(await call(c, "get_project_architect_inputs", project_id="stylesync"))["stacks"] == ["Python"]
        data(await call(c, "add_requirement", project_id="stylesync", title="Gift cards", external_id="M1"))
        assert data(await call(c, "save_architect_inputs", project_id="stylesync", requirement_id="M1", decisions="", constraints="No DB access"))["decisions"] == ""
        assert (await c.call_tool("get_project_architect_inputs", {"project_id": "ghost"})).is_error


async def test_a_ticket_analysis_is_given_to_coding_agents(mcp_server):
    async with Client(mcp_server) as c:
        made = data(await call(c, "create_ticket", project_id="stylesync", type="task", title="Accept gift cards", description="Pay with a gift card", assignee="Code Generation Agent"))
        assert data(await call(c, "get_ticket", project_id="stylesync", key=made["key"]))["analysis"] == {}
        done = data(await call(c, "analyze_ticket", project_id="stylesync", key=made["key"]))
        assert done["key"] == made["key"] and done["analysis"]["markdown"].startswith("# Change plan: Accept gift cards") and done["analysis"]["plan"]["changes"]
        again = data(await call(c, "get_ticket", project_id="stylesync", key=made["key"]))  # what a coding agent reads
        assert again["analysis"]["markdown"] == done["analysis"]["markdown"]
        listed = next(t for t in data(await call(c, "list_tickets", project_id="stylesync")) if t["key"] == made["key"])
        assert listed["has_analysis"] is True and "analysis" not in listed
        work = data(await call(c, "get_agent_work", project_id="stylesync", agent="Code Generation Agent"))
        assert work[0]["has_analysis"] is True and "analysis" not in work[0]
        assert (await c.call_tool("analyze_ticket", {"project_id": "stylesync", "key": "TSK-SW-999"})).is_error


async def test_coding_agents_have_their_own_work_queue(mcp_server):
    async with Client(mcp_server) as c:
        assert {"Claude", "GitHub Copilot", "Antigravity"} <= {a["name"] for a in data(await call(c, "list_agents"))}
        mine = data(await call(c, "create_ticket", project_id="stylesync", type="bug", title="Fix rounding", assignee="Claude"))
        assert (mine["assignee"], mine["assignee_type"]) == ("Claude", "agent")
        for ref in ("claude", "Claude"):  # by id or by name
            queue = data(await call(c, "get_agent_work", project_id="stylesync", agent=ref))
            assert [t["key"] for t in queue] == [mine["key"]]
        assert data(await call(c, "get_agent_work", project_id="stylesync", agent="antigravity")) == []


async def test_an_agent_assigned_a_requirement_pulls_its_tasks_and_marks_them_done(mcp_server):
    async with Client(mcp_server) as c:
        data(await call(c, "add_requirement", project_id="stylesync", title="Gift cards", external_id="M1"))
        assert data(await call(c, "get_agent_requirements", project_id="stylesync", agent="Claude")) == []
        assigned = data(await call(c, "assign_requirement", project_id="stylesync", requirement_id="M1", assignee="Claude", assignee_type="agent"))
        assert (assigned["assignee"], assigned["assignee_type"]) == ("Claude", "agent")
        (mine,) = data(await call(c, "get_agent_requirements", project_id="stylesync", agent="claude"))
        assert mine["external_id"] == "M1" and mine["progress"]["done"] == 0

        queue = data(await call(c, "get_agent_work", project_id="stylesync", agent="Claude"))  # the unassigned tasks arrive with the requirement
        keys = [t["key"] for t in queue]
        assert keys and all(t["assigned_via"] == "requirement" for t in queue)
        work = data(await call(c, "get_requirement_work", project_id="stylesync", requirement_id="M1"))
        assert [t["key"] for t in work["tasks"]] == keys and work["test_cases"] and work["progress"]["all_done"] is False

        part = data(await call(c, "complete_requirement_tasks", project_id="stylesync", requirement_id="M1", keys=keys[:1], by="Claude", comment="tested"))
        assert part["completed"] == keys[:1] and part["requirement_ready"] is False
        assert [t["key"] for t in data(await call(c, "get_agent_work", project_id="stylesync", agent="Claude"))] == keys[1:]  # done tasks leave the queue
        rest = data(await call(c, "complete_requirement_tasks", project_id="stylesync", requirement_id="M1", keys=keys, by="Claude"))
        assert rest["requirement_ready"] is True and data(await call(c, "get_agent_work", project_id="stylesync", agent="Claude")) == []
        assert (await c.call_tool("complete_requirement_tasks", {"project_id": "stylesync", "requirement_id": "M1", "keys": ["TSK-SW-999"]})).is_error
        assert (await c.call_tool("assign_requirement", {"project_id": "stylesync", "requirement_id": "M1", "assignee": "Nobody", "assignee_type": "agent"})).is_error


async def test_test_cases_are_read_designed_and_not_run_unless_enabled(mcp_server):
    async with Client(mcp_server) as c:
        data(await call(c, "add_requirement", project_id="stylesync", title="Gift cards", external_id="M1"))
        saved = data(await call(c, "get_test_cases", project_id="stylesync", requirement_id="M1"))
        assert [t["path"] for t in saved["test_cases"]] == ["positive", "negative"] and saved["analysis"]["source"] == "llm"
        again = data(await call(c, "design_test_cases", project_id="stylesync", requirement_id="M1"))
        assert again["test_cases"] and {i["action"] for i in again["analysis"]["impacts"]} >= {"new"}
        assert (await c.call_tool("run_test_cases", {"project_id": "stylesync", "requirement_id": "M1"})).is_error


async def test_implemented_requirements_are_imported(mcp_server):
    async with Client(mcp_server) as c:
        out = data(await call(c, "import_implemented_requirements", project_id="stylesync", text="Sign in\nSign out", format="lines", by="Claude"))
        assert len(out["imported"]) == 2 and out["skipped"] == []
        listed = data(await call(c, "list_prioritized_requirements", project_id="stylesync"))
        assert {r["status"] for r in listed["requirements"]} == {"Implemented"}
        assert (await c.call_tool("import_implemented_requirements", {"project_id": "stylesync", "text": "{", "format": "json"})).is_error
