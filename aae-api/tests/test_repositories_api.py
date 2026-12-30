from requirements_analysis.config import local_user
import json
import subprocess
import time
from pathlib import Path

import pytest


def wait_job(client, job_id, timeout=30):
    end = time.time() + timeout
    while time.time() < end:
        j = client.get(f"/api/jobs/{job_id}").json()
        if j["status"] in ("succeeded", "failed"):
            return j
        time.sleep(0.05)
    raise AssertionError("job timed out")


@pytest.fixture
def repo(tmp_path):
    d = tmp_path / "shop"
    (d / "scripts").mkdir(parents=True)
    (d / "Dockerfile").write_text("FROM python:3.13\nEXPOSE 8000\n")
    (d / "scripts" / "run.sh").write_text("#!/bin/bash\nset -e\n")
    (d / "app.py").write_text("x = 1\n")
    subprocess.run(["git", "init", "-q", "-b", "main", str(d)], check=True)
    return d


def test_stacks_catalogue(client):
    stacks = {s["id"]: s for s in client.get("/api/stacks").json()}
    assert {"spring-boot", "python", "docker", "unix", "node", "java", "go"} <= set(stacks)
    assert stacks["docker"]["cgcParsed"] is False and "Dockerfiles" in stacks["docker"]["extraScanner"]


def test_inspect(client, repo):
    i = client.post("/api/repositories/inspect", json={"location": str(repo)}).json()
    assert i["ok"] and i["name"] == "shop" and i["branch"] == "main" and {s["id"] for s in i["stacks"]} == {"docker", "python", "unix"}
    assert client.post("/api/repositories/inspect", json={"location": "/no/such/dir"}).json()["ok"] is False
    assert client.post("/api/repositories/inspect", json={"location": "https://github.com/a/b.git"}).json()["kind"] == "remote"


def test_add_repository_writes_project_config_and_scans(client, repo, service):
    r = client.post("/api/projects/stylesync/repositories", json={"location": str(repo), "scan": True})
    assert r.status_code == 201
    body = r.json()
    rep = body["repository"]
    assert rep["id"] == "stylesync-shop" and rep["projectId"] == "stylesync" and rep["graph"] == "aae_stylesync" and rep["branch"] == "main"
    assert {s["id"] for s in rep["stacks"]} == {"docker", "python", "unix"}
    cfg = json.loads((repo / ".aae-repo.config").read_text())
    assert cfg["projectId"] == "stylesync" and cfg["repositoryId"] == "stylesync-shop" and cfg["graph"] == "aae_stylesync"

    job = wait_job(client, body["job"]["id"])
    assert job["status"] == "succeeded" and job["kind"] == "scan" and job["repositoryId"] == "stylesync-shop"
    assert any("stacks:" in l for l in job["progress"]) and any("done:" in l for l in job["progress"])
    got = client.get("/api/projects/stylesync/repositories/stylesync-shop").json()
    assert got["status"] == "scanned" and got["summary"]["totalNodes"] == 8 and got["summary"]["assets"]["AaeDockerfile"] == 1
    assert got["lastScanAt"] and got["lastScanError"] is None
    assert service.repos.graph.facts[0][0] == "stylesync"
    assert [x["id"] for x in client.get("/api/projects/stylesync/repositories").json()] == ["stylesync-shop"]
    assert client.get("/api/projects/aae/repositories").json() == []  # per-project

    g = client.get("/api/projects/stylesync/graph").json()
    assert g["graph"] == "aae_stylesync" and g["totalNodes"] == 8 and g["nodes"]["Function"] == 5
    q = client.post("/api/projects/stylesync/graph/query", json={"cypher": "MATCH (n) RETURN n.name LIMIT 1"})
    assert q.json() == {"rows": [["main", "python"]], "count": 1}
    assert client.post("/api/projects/stylesync/graph/query", json={"cypher": "MATCH (n) DETACH DELETE n"}).status_code == 400


def test_conflicts_and_validation(client, repo, tmp_path):
    assert client.post("/api/projects/stylesync/repositories", json={"location": str(repo)}).status_code == 201
    assert client.post("/api/projects/aae/repositories", json={"location": str(repo)}).status_code == 409  # bound to stylesync
    assert client.post("/api/projects/stylesync/repositories", json={"location": str(tmp_path / "nope")}).status_code == 400
    assert client.post("/api/projects/ghost/repositories", json={"location": str(repo)}).status_code == 404
    assert client.post("/api/projects/stylesync/repositories", json={"location": ""}).status_code == 422
    other = tmp_path / "o"
    other.mkdir()
    assert client.post("/api/projects/aae/repositories", json={"location": str(other), "stacks": ["cobol"]}).status_code == 400
    assert not (other / ".aae-repo.config").exists()
    assert client.get("/api/projects/stylesync/repositories/ghost").status_code == 404
    assert client.post("/api/projects/stylesync/repositories/ghost/scan").status_code == 404


def test_set_stacks_rescan_and_remove(client, repo, service):
    client.post("/api/projects/stylesync/repositories", json={"location": str(repo)})
    p = client.patch("/api/projects/stylesync/repositories/stylesync-shop", json={"stacks": ["docker"]})
    assert [s["id"] for s in p.json()["stacks"]] == ["docker"]
    assert client.patch("/api/projects/stylesync/repositories/stylesync-shop", json={"stacks": ["x"]}).status_code == 400
    j = client.post("/api/projects/stylesync/repositories/stylesync-shop/scan")
    assert j.status_code == 202 and wait_job(client, j.json()["id"])["status"] == "succeeded"
    assert service.repos.graph.facts[-1][2] == ["docker"]  # only the selected stack was scanned
    assert client.delete("/api/projects/stylesync/repositories/stylesync-shop").status_code == 204
    assert service.repos.graph.deleted == [("stylesync", str(repo.resolve()))] and not (repo / ".aae-repo.config").exists()
    assert client.get("/api/projects/stylesync/repositories").json() == []


def test_scan_failure_is_reported(client, repo, monkeypatch):
    from requirements_analysis.repos import service as mod

    client.post("/api/projects/stylesync/repositories", json={"location": str(repo)})
    monkeypatch.setattr(mod, "index_repository", lambda *a, **k: (_ for _ in ()).throw(mod.CgcError("cgc exited with code 2")))
    job = wait_job(client, client.post("/api/projects/stylesync/repositories/stylesync-shop/scan").json()["id"])
    assert job["status"] == "failed" and "code 2" in job["error"]
    assert client.get("/api/projects/stylesync/repositories/stylesync-shop").json()["status"] == "failed"


def test_scan_unavailable_returns_503(client, repo, service):
    client.post("/api/projects/stylesync/repositories", json={"location": str(repo)})
    from requirements_analysis.repos.service import RepoUnavailable

    def down():
        raise RepoUnavailable("FalkorDB is not reachable at localhost:6379")

    service.repos.check_ready = down
    r = client.post("/api/projects/stylesync/repositories/stylesync-shop/scan")
    assert r.status_code == 503 and "FalkorDB" in r.json()["detail"]


def test_create_project_with_repositories(client, repo, tmp_path):
    second = tmp_path / "web"
    second.mkdir()
    (second / "package.json").write_text('{"name":"web","dependencies":{"react":"19"}}')
    r = client.post("/api/projects", json={"name": "Shop Platform", "scanMode": "now",
                                           "repositories": [{"location": str(repo)}, {"location": str(second), "name": "storefront"}]})
    assert r.status_code == 201, r.text
    p = r.json()
    assert p["id"] == "shop-platform" and [x["name"] for x in p["repositories"]] == ["shop", "storefront"] and len(p["scanJobs"]) == 2
    for path in (repo, second):
        assert json.loads((path / ".aae-repo.config").read_text())["projectId"] == "shop-platform"
    assert all(wait_job(client, j["id"])["status"] == "succeeded" for j in p["scanJobs"])

    later = client.post("/api/projects", json={"name": "Later", "scanMode": "later", "repositories": [{"location": str(tmp_path)}]}).json()
    assert later["scanJobs"] == [] and later["repositories"][0]["status"] == "registered"


def test_create_project_is_all_or_nothing(client, repo, tmp_path):
    r = client.post("/api/projects", json={"name": "Broken", "repositories": [{"location": str(repo)}, {"location": str(tmp_path / "missing")}]})
    assert r.status_code == 400 and "missing" in r.json()["detail"]
    assert client.get("/api/projects/broken").status_code == 404 and not (repo / ".aae-repo.config").exists()
    client.post("/api/projects/stylesync/repositories", json={"location": str(repo)})
    r = client.post("/api/projects", json={"name": "Thief", "repositories": [{"location": str(repo)}]})
    assert r.status_code == 409 and client.get("/api/projects/thief").status_code == 404
    assert client.post("/api/projects", json={"name": "StyleSync Wardrobe"}).status_code == 409


def test_onboard_with_description_visibility_and_ingestion_settings(client, repo):
    r = client.post("/api/projects/stylesync/repositories", json={
        "location": str(repo), "name": "Customer Playbook", "description": "Internal repo for playbooks", "visibility": "private",
        "indexMarkdown": False, "includeSubdirectories": False, "autoSync": True})
    assert r.status_code == 201
    rep = r.json()["repository"]
    assert rep["name"] == "Customer Playbook" and rep["description"].startswith("Internal") and rep["visibility"] == "private"
    assert (rep["indexMarkdown"], rep["includeSubdirectories"], rep["autoSync"]) == (False, False, True)
    assert rep["readiness"]["scanned"] is False and rep["readiness"]["score"] == 40  # stacks detected, not scanned yet
    assert client.post("/api/projects/aae/repositories", json={"location": str(repo), "visibility": "secret"}).status_code == 422


def test_update_repository_settings_and_readiness_after_scan(client, repo):
    rid = client.post("/api/projects/stylesync/repositories", json={"location": str(repo)}).json()["repository"]["id"]
    p = client.patch(f"/api/projects/stylesync/repositories/{rid}", json={"visibility": "public", "autoSync": True, "description": "D", "indexMarkdown": False})
    assert p.status_code == 200 and (p.json()["visibility"], p.json()["autoSync"], p.json()["indexMarkdown"]) == ("public", True, False)
    assert client.patch(f"/api/projects/stylesync/repositories/{rid}", json={"visibility": "nope"}).status_code == 422
    assert client.patch(f"/api/projects/stylesync/repositories/{rid}", json={"stacks": ["cobol"]}).status_code == 400
    wait_job(client, client.post(f"/api/projects/stylesync/repositories/{rid}/scan").json()["id"])
    got = client.get(f"/api/projects/stylesync/repositories/{rid}").json()
    assert got["readiness"]["scanned"] is True and 0 < got["readiness"]["score"] <= 100 and got["readiness"]["notes"]


def test_generate_markdown_output(client, repo, monkeypatch):
    from requirements_analysis.repos import service as mod

    rid = client.post("/api/projects/stylesync/repositories", json={"location": str(repo), "name": "shop"}).json()["repository"]["id"]
    monkeypatch.setattr(mod, "generate_markdown", lambda g, r: f"# {r.name}\n\ngenerated\n")
    monkeypatch.setattr(mod, "save_markdown", lambda r, t: repo.parent / f"{r.name}.md")
    out = client.post(f"/api/projects/stylesync/repositories/{rid}/outputs/markdown")
    assert out.status_code == 200 and out.json()["markdown"].startswith("# shop") and out.json()["filename"] == "shop.md"
    assert client.post("/api/projects/stylesync/repositories/ghost/outputs/markdown").status_code == 404


def test_impact_endpoints_and_code_search(client, service, tmp_path):
    from conftest import HashEmbedder  # noqa: PLC0415
    from test_impact import FakeGraph, repo as impact_repo, units  # noqa: PLC0415

    from requirements_analysis.impact import ImpactAnalyzer
    from requirements_analysis.knowledge_store import make_client
    from requirements_analysis.repos.code_index import CodeIndex

    index = CodeIndex(make_client(":memory:"), HashEmbedder())
    root = tmp_path / "x"
    root.mkdir()
    r = impact_repo(root)
    r.project_id = "stylesync"
    service.repos.store.add(r)
    index.index_repository(r, units(r.path))
    service.code_index = index
    service.impact = ImpactAnalyzer(index, lambda: FakeGraph(), service.repos.store)

    assert client.get("/api/projects/stylesync/requirements/ghost/impact").status_code == 404  # no backlog yet
    j = client.post("/api/projects/stylesync/requirements", json={"externalId": "JIRA-42", "title": "Pay orders with gift cards", "description": "pay by card"})
    assert j.status_code == 202
    done = wait_job(client, j.json()["id"])
    assert done["status"] == "succeeded" and done["requirementRef"].startswith("REQ-")
    imp = client.get(f"/api/projects/stylesync/requirements/{done['requirementRef']}/impact").json()
    assert imp["risk"] == "High" and imp["requirementExternalId"] == "JIRA-42" and imp["components"] and imp["components"][0]["changeNeeded"] is not None
    assert imp["endpoints"] == ["POST /orders"] and imp["context"]["qdrant_hits"] > 0 and imp["newComponents"] == ["GiftCardService"]
    sub = client.get("/api/projects/stylesync/requirements").json()[0]["id"]
    assert client.get(f"/api/projects/stylesync/requirements/{sub}/impact").json()["requirementExternalId"] == "JIRA-42"

    j2 = client.post("/api/projects/stylesync/requirements", json={"externalId": "X-2", "title": "Skip impact", "analyzeImpact": False})
    wait_job(client, j2.json()["id"])
    assert client.get("/api/projects/stylesync/requirements/X-2/impact").json() is None
    rerun = wait_job(client, client.post("/api/projects/stylesync/requirements/X-2/impact").json()["id"])
    assert rerun["status"] == "succeeded" and rerun["kind"] == "impact"
    assert client.get("/api/projects/stylesync/requirements/X-2/impact").json()["components"]

    hits = client.get("/api/projects/stylesync/code/search", params={"q": "charge the card", "limit": 3, "kind": "function"}).json()
    assert hits and all(h["kind"] == "function" for h in hits) and {"score", "repository", "path", "text"} <= set(hits[0])


def test_analyze_only_returns_a_change_plan_and_adds_nothing(client):
    r = client.post("/api/projects/stylesync/requirements/analyze", json={"title": "Pay orders with gift cards", "description": "pay by card or gift card", "externalId": "JIRA-42"})
    assert r.status_code == 202 and r.json()["kind"] == "change-plan"
    job = wait_job(client, r.json()["id"])
    assert job["status"] == "succeeded", job
    plan, md = job["result"]["plan"], job["result"]["markdown"]
    assert plan["title"] == "Pay orders with gift cards" and plan["externalId"] == "JIRA-42" and plan["source"] == "llm"
    assert plan["changes"][0]["component"] == "app/orders.py:create_order" and plan["estimatedEffortTokens"] == 24000 and plan["steps"][0]["title"] == "Create the model"
    assert any("No scanned repository" in w for w in plan["warnings"])
    assert md.startswith("# Change plan: Pay orders with gift cards (JIRA-42)") and "## Required changes" in md
    assert client.get("/api/projects/stylesync/requirements").json() == []  # nothing was added
    assert client.get("/api/projects/stylesync/analyses").json() == []
    assert client.post("/api/projects/stylesync/requirements/analyze", json={"title": ""}).status_code == 422
    assert client.post("/api/projects/ghost/requirements/analyze", json={"title": "x"}).status_code == 404


def test_requirement_plan_is_saved_and_can_be_rerun_and_deleted(client):
    job = wait_job(client, client.post("/api/projects/stylesync/requirements", json={"externalId": "M1", "title": "Pay for orders", "analyzeImpact": False}).json()["id"])
    ref = job["requirementRef"]
    assert client.get(f"/api/projects/stylesync/requirements/{ref}/plan").json() is None
    r = client.post(f"/api/projects/stylesync/requirements/{ref}/plan")
    assert r.status_code == 202 and r.json()["kind"] == "change-plan" and r.json()["requirementRef"] == ref
    done = wait_job(client, r.json()["id"])
    assert done["status"] == "succeeded" and "saved against the project" in done["progress"]
    saved = client.get("/api/projects/stylesync/requirements/M1/plan").json()  # by external id
    assert saved["plan"]["title"] == "Pay for orders" and saved["plan"]["externalId"] == "M1" and saved["plan"]["estimatedEffortTokens"] == 24000
    assert saved["plan"]["changes"][0]["component"] == "app/orders.py:create_order" and saved["markdown"].startswith("# Change plan: Pay for orders (M1)")
    first = client.get("/api/projects/stylesync/requirements").json()[0]["id"]
    assert client.get(f"/api/projects/stylesync/requirements/{first}/plan").json()["plan"]["title"] == "Pay for orders"  # by internal id
    assert len(client.get("/api/projects/stylesync/requirements").json()) == 1  # backlog untouched
    assert client.delete(f"/api/projects/stylesync/requirements/{ref}/plan").status_code == 204
    assert client.get(f"/api/projects/stylesync/requirements/{ref}/plan").json() is None
    assert client.post("/api/projects/stylesync/requirements/ghost/plan").status_code == 404


def test_architecture_diagrams_and_architect_inputs(client):
    ref = wait_job(client, client.post("/api/projects/stylesync/requirements", json={"externalId": "M1", "title": "Pay with gift cards", "analyzeImpact": False}).json()["id"])["requirementRef"]
    base = f"/api/projects/stylesync/requirements/{ref}"
    empty = client.get(f"{base}/diagrams").json()
    assert empty["items"] == [] and empty["planAvailable"] is False and empty["stale"] is False
    assert client.post(f"{base}/diagrams").status_code == 400  # analyze first
    assert client.get(f"{base}/architect-inputs").json()["decisions"] == ""

    saved = client.put(f"{base}/architect-inputs", json={"decisions": "Use Stripe", "constraints": "No direct DB access", "rationale": "Reuse", "by": "ann"})
    assert saved.status_code == 200 and saved.json()["decisions"] == "Use Stripe" and saved.json()["updatedBy"] == "ann" and saved.json()["revision"] == 1
    assert saved.json()["stacks"] == []
    kept = client.put(f"{base}/architect-inputs", json={"decisions": "Use Stripe", "stacks": ["Spring Boot", "React Native"]}).json()
    assert kept["stacks"] == ["Spring Boot", "React Native"]
    assert client.put(f"{base}/architect-inputs", json={"decisions": "Use Stripe"}).json()["stacks"] == ["Spring Boot", "React Native"]  # omitted = kept
    assert client.put(f"{base}/architect-inputs", json={"decisions": "Use Stripe", "stacks": []}).json()["stacks"] == []
    wait_job(client, client.post(f"{base}/plan").json()["id"])  # the analysis also generates the diagrams
    d = client.get(f"/api/projects/stylesync/requirements/M1/diagrams").json()
    assert d["planAvailable"] and d["source"] == "llm" and [x["title"] for x in d["items"]] == ["Component view", "Payment flow"] and d["items"][0]["generatedAt"]
    assert d["items"][1]["mermaid"].startswith("sequenceDiagram") and d["stale"] is False

    client.put(f"{base}/architect-inputs", json={"decisions": "Use Adyen"})
    assert client.get(f"{base}/diagrams").json()["stale"] is True
    j = client.post(f"{base}/diagrams")
    assert j.status_code == 202 and j.json()["kind"] == "diagram"
    assert wait_job(client, j.json()["id"])["status"] == "succeeded"
    assert client.get(f"{base}/diagrams").json()["stale"] is False

    project = client.get("/api/projects/stylesync/diagrams").json()
    assert len(project) == 1 and project[0]["requirement"]["externalId"] == "M1" and len(project[0]["items"]) == 2
    assert client.get("/api/projects/aae/diagrams").json() == [] and client.get("/api/projects/stylesync/requirements/ghost/diagrams").status_code == 404


def test_combined_architecture_views(client):
    base = "/api/projects/stylesync"
    assert client.post(f"{base}/architecture/combine", json={}).status_code == 400  # no diagrams yet
    wait_job(client, client.post(f"{base}/requirements", json={"externalId": "M1", "title": "Pay with gift cards", "analyzeImpact": False}).json()["id"])
    wait_job(client, client.post(f"{base}/requirements/M1/plan").json()["id"])
    j = client.post(f"{base}/architecture/combine", json={"requirementIds": ["M1"], "name": "Payments"})
    assert j.status_code == 202 and j.json()["kind"] == "architecture"
    done = wait_job(client, j.json()["id"])
    view = done["result"]
    assert done["status"] == "succeeded" and view["name"] == "Payments" and view["items"][0]["mermaid"].startswith("flowchart") and view["stale"] is False and view["basedOn"]
    assert [v["id"] for v in client.get(f"{base}/architecture/views").json()] == [view["id"]]
    assert client.get(f"{base}/architecture/views/{view['id']}").json()["scope"] == {"all": False}
    assert client.delete(f"{base}/architecture/views/{view['id']}").status_code == 204 and client.get(f"{base}/architecture/views/{view['id']}").status_code == 404


def test_implementation_brief_is_saved_automatically_and_versioned(client):
    ref = wait_job(client, client.post("/api/projects/stylesync/requirements", json={"externalId": "M1", "title": "Pay with gift cards", "analyzeImpact": False}).json()["id"])["requirementRef"]
    base = f"/api/projects/stylesync/requirements/{ref}"
    assert client.get(f"{base}/brief").json() is None
    assert client.post(f"{base}/brief").status_code == 400  # analyze first
    client.put(f"{base}/architect-inputs", json={"decisions": "Use Stripe", "constraints": "No direct DB access"})
    job = wait_job(client, client.post(f"{base}/plan").json()["id"])
    assert any("implementation brief v1 saved" in l for l in job["progress"])

    b = client.get("/api/projects/stylesync/requirements/M1/brief").json()  # by external id
    assert b["version"] == 1 and b["projectId"] == "stylesync" and b["externalId"] == "M1" and b["createdBy"] == "analysis" and b["stale"] is False
    assert b["markdown"].startswith("# Implementation brief: Pay with gift cards (M1)") and "Use Stripe" in b["markdown"] and "```mermaid" in b["markdown"]
    assert b["prompt"].startswith("You are a senior software engineer") and b["prompt"].endswith(b["markdown"])
    assert b["content"]["architectInputs"]["decisions"] == "Use Stripe" and b["content"]["changePlan"]["changes"][0]["component"] == "app/orders.py:create_order"
    assert [d["title"] for d in b["content"]["diagrams"]] == ["Component view", "Payment flow"] and b["content"]["requirement"]["tasks"] and "subRequirements" not in b["content"]

    again = client.post(f"{base}/brief", params={"by": "ann"}).json()
    assert again["created"] is False and again["version"] == 1  # nothing changed
    client.put(f"{base}/architect-inputs", json={"decisions": "Use Adyen"})
    stale = client.get(f"{base}/brief").json()
    assert stale["stale"] is True and "architect inputs changed" in stale["staleReasons"][0]
    v2 = client.post(f"{base}/brief", params={"by": "ann"}).json()
    assert v2["created"] is True and v2["version"] == 2 and v2["createdBy"] == "ann" and "Use Adyen" in v2["markdown"] and v2["stale"] is False
    assert client.get(f"{base}/brief", params={"version": 1}).json()["markdown"].count("Use Stripe") >= 1
    assert [v["version"] for v in client.get(f"{base}/brief/versions").json()] == [2, 1]
    assert [b["externalId"] for b in client.get("/api/projects/stylesync/briefs").json()] == ["M1"] and client.get("/api/projects/aae/briefs").json() == []
    assert client.get(f"{base}/brief", params={"version": 9}).status_code == 404


def test_overview_aggregates_projects_repositories_requirements_and_standards(client, repo):
    client.post("/api/projects/stylesync/repositories", json={"location": str(repo), "scan": True})
    wait_job(client, client.get("/api/projects/stylesync/repositories").json() and client.post("/api/projects/stylesync/repositories/stylesync-shop/scan").json()["id"])
    wait_job(client, client.post("/api/projects/stylesync/requirements", json={"externalId": "M1", "title": "Pay", "analyzeImpact": False}).json()["id"])
    o = client.get("/api/overview").json()
    t = o["totals"]
    assert t["projects"] == 2 and t["repositories"] == 1 and t["repositoriesScanned"] == 1 and t["requirements"] == 1 and t["standards"] == 7 and set(t["byMoscow"]) == {"Must", "Should", "Could", "Won't"}
    sync = next(p for p in o["projects"] if p["project"]["id"] == "stylesync")
    assert sync["project"]["name"] == "StyleSync Wardrobe" and sync["requirements"]["total"] == 1 and sync["requirements"]["analyzed"] == 0
    r = sync["repositories"][0]
    assert r["name"] == "shop" and r["status"] == "scanned" and r["graphNodes"] == 8 and {"readiness", "lastScanAt", "codeIndexPoints", "stacks"} <= set(r)
    assert [s["id"] for s in sync["standards"]][:1] == ["coding-python"] and any(s["id"] == "security" for s in sync["standards"])
    assert next(s for s in o["standards"] if s["id"] == "coding-python")["appliesTo"] == ["stylesync"]


def test_tickets_api(client):
    base = "/api/projects/stylesync"
    meta = client.get(f"{base}/tickets/meta").json()
    assert [t["id"] for t in meta["types"]]== ["architecture-change-request", "impact-analysis-task", "governance-review", "task", "bug"] and meta["statuses"][0] == {"id": "incoming", "label": "Incoming", "transitions": ["triaged", "in-progress", "done"]}
    acr = client.post(f"{base}/tickets", json={"type": "architecture-change-request", "title": "Gift cards", "description": "pay", "priority": "High", "by": "ann"})
    assert acr.status_code == 201 and acr.json()["key"].startswith("SW-") and acr.json()["reporter"] == "ann" and acr.json()["parentKey"] is None
    acr_key = acr.json()["key"]
    for gone in ("requirement", "sub-task", "adr", "artifact-update"):
        assert client.post(f"{base}/tickets", json={"type": gone, "title": "x"}).status_code == 400
    assert client.post(f"{base}/tickets", json={"type": "task", "title": ""}).status_code == 422
    task = client.post(f"{base}/tickets", json={"type": "task", "title": "Endpoint", "parentKey": acr_key, "labels": ["M1"]}).json()
    assert task["key"] == "TSK-SW-01"  # Task TSK-<acronym>-01, others <acronym>-n
    assert client.patch(f"{base}/tickets/{task['key']}", json={"assignee": "bob", "priority": "Low", "by": "ann"}).json()["assignee"] == "bob"
    t = client.post(f"{base}/tickets/{task['key']}/transition", json={"status": "in-progress"}).json()
    assert t["status"] == "in-progress" and t["transitions"] == ["triaged", "awaiting-input", "done"] and t["activity"][0]["action"] == "transitioned"
    assert client.post(f"{base}/tickets/{acr_key}/transition", json={"status": "awaiting-input"}).status_code == 400
    assert client.post(f"{base}/tickets/{acr_key}/transition", json={"status": "done"}).status_code == 400  # open child
    assert client.post(f"{base}/tickets/{task['key']}/comments", json={"body": "hello", "by": "ann"}).status_code == 201
    other = client.post(f"{base}/tickets", json={"type": "bug", "title": "Bug"}).json()
    linked = client.post(f"{base}/tickets/{task['key']}/links", json={"key": other["key"], "type": "blocks"}).json()
    assert linked["links"][0]["type"] == "blocks" and linked["comments"][0]["body"] == "hello" and linked["parent"]["key"] == acr_key
    assert client.delete(f"{base}/tickets/{task['key']}/links/{other['key']}").status_code == 204
    assert [x["key"] for x in client.get(f"{base}/tickets", params={"status": "in-progress"}).json()] == [task["key"]]
    assert {x["key"] for x in client.get(f"{base}/tickets", params={"parentKey": acr_key}).json()} >= {task["key"]}
    assert [x["key"] for x in client.get(f"{base}/tickets", params={"q": "endpoint"}).json()] == [task["key"]]
    s = client.post(f"{base}/tickets/suggest", json={"type": "task", "description": "Add an endpoint. More."}).json()
    assert s["title"] == "Add an endpoint" and "impactedSystems" in s and "totalArtifacts" in s
    assert client.get(f"{base}/tickets/NOPE-1").status_code == 404 and client.get("/api/projects/ghost/tickets").status_code == 404
    assert client.delete(f"{base}/tickets/{acr_key}").status_code == 400  # has children
    assert client.delete(f"{base}/tickets/{other['key']}").status_code == 204


def test_agents_are_assignable_to_tickets(client):
    base = "/api/projects/stylesync"
    agents = client.get("/api/agents").json()
    assert "Impact Analysis Agent" in [a["name"] for a in agents] and agents[0]["ticketTypes"] is not None
    t = client.post(f"{base}/tickets", json={"type": "task", "title": "Implement", "assignee": "bob"}).json()
    assert t["assigneeType"] == "user"
    p = client.patch(f"{base}/tickets/{t['key']}", json={"assignee": "Code Generation Agent"}).json()
    assert p["assignee"] == "Code Generation Agent" and p["assigneeType"] == "agent"
    assert [x["key"] for x in client.get(f"{base}/tickets", params={"assigneeType": "agent"}).json()] == [t["key"]]
    assert client.patch(f"{base}/tickets/{t['key']}", json={"assignee": None}).json()["assignee"] is None  # null unassigns
    assert client.patch(f"{base}/tickets/{t['key']}", json={"assignee": "Nobody", "assigneeType": "agent"}).status_code == 404
    new = client.post("/api/agents", json={"name": "Docs Agent", "ticketTypes": ["architecture-change-request"]})
    assert new.status_code == 201 and new.json()["id"] == "docs-agent" and client.post("/api/agents", json={"name": "docs agent"}).status_code == 400
    off = client.patch("/api/agents/docs-agent", json={"enabled": False}).json()
    assert off["enabled"] is False
    assert client.post(f"{base}/tickets", json={"type": "task", "title": "x", "assignee": "Docs Agent"}).status_code == 400


def test_model_settings_need_no_sign_in_and_never_return_keys(client, monkeypatch):
    for k in ("ANTHROPIC_API_KEY", "GEMINI_API_KEY", "GOOGLE_API_KEY", "OPENAI_API_KEY"):
        monkeypatch.delenv(k, raising=False)
    admin = {}  # one local user, no sign-in

    v = client.get("/api/settings/models", headers=admin).json()
    assert [p["id"] for p in v["providers"]] == ["anthropic", "gemini", "openai"] and v["assignments"][0]["role"] == "requirements-analyst"
    assert v["embedding"]["provider"] == "local" and v["embedding"]["restartRequired"] is False and v["default"] == {"provider": None, "model": None}

    saved = client.put("/api/settings/providers/gemini", headers=admin, json={"apiKey": "g-secret-key-123456", "inferenceModel": "gemini-2.5-flash"}).json()
    g = next(p for p in saved["providers"] if p["id"] == "gemini")
    assert g["configured"] and g["source"] == "database" and g["keyHint"] == "…3456" and g["inferenceModel"] == "gemini-2.5-flash" and g["updatedBy"] == local_user()["name"]
    assert "g-secret-key" not in client.get("/api/settings/models", headers=admin).text

    assert client.put("/api/settings/agents/requirements-analyst", headers=admin, json={"provider": "openai"}).status_code == 400  # no key yet
    m = client.put("/api/settings/agents/requirements-analyst", headers=admin, json={"provider": "gemini", "model": "gemini-2.5-pro"}).json()
    assert m["assignments"][0]["provider"] == "gemini" and m["assignments"][0]["model"] == "gemini-2.5-pro"
    assert client.put("/api/settings/agents/ghost", headers=admin, json={"provider": "gemini"}).status_code == 400
    assert client.put("/api/settings/agents/requirements-analyst", headers=admin, json={"provider": None}).json()["assignments"][0]["provider"] is None
    assert client.put("/api/settings/default", headers=admin, json={"provider": "gemini"}).json()["default"]["provider"] == "gemini"

    e = client.put("/api/settings/embedding", headers=admin, json={"provider": "local", "model": "BAAI/bge-small-en-v1.5"}).json()["embedding"]
    assert e["dim"] == 384 and e["restartRequired"] is True  # the running API still uses the previous model
    assert client.put("/api/settings/embedding", headers=admin, json={"provider": "openai", "model": "text-embedding-3-small"}).status_code == 400

    t = client.post("/api/settings/providers/openai/test", headers=admin).json()
    assert t["ok"] is False and "No API key" in t["message"]
    assert client.post("/api/settings/providers/mistral/test", headers=admin).status_code == 404
    client.put("/api/settings/providers/gemini", headers=admin, json={"clearKey": True})
    assert next(p for p in client.get("/api/settings/models", headers=admin).json()["providers"] if p["id"] == "gemini")["configured"] is False


def test_project_acronym_and_id_convention(client):
    assert {p["id"]: p["acronym"] for p in client.get("/api/projects").json()} == {"aae": "AAE", "stylesync": "SW"}
    made = client.post("/api/projects", json={"name": "Mobile Banking App", "acronym": "mba"})
    assert made.status_code == 201 and made.json()["acronym"] == "MBA"
    assert client.post("/api/projects", json={"name": "Other Thing", "acronym": "1"}).status_code in (400, 422)
    assert client.put("/api/projects/mobile-banking-app/acronym", json={"acronym": "mb"}).json()["acronym"] == "MB"
    assert client.put("/api/projects/mobile-banking-app/acronym", json={"acronym": "AAE"}).status_code == 400  # taken
    assert client.put("/api/projects/ghost/acronym", json={"acronym": "GH"}).status_code == 404
    job = wait_job(client, client.post("/api/projects/mobile-banking-app/requirements", json={"externalId": "M1", "title": "Pay", "analyzeImpact": False}).json()["id"])
    assert job["status"] == "succeeded"
    r = client.get("/api/projects/mobile-banking-app/requirements").json()
    assert [x["id"] for x in r] == ["REQ-MB-01"] and "parentRequirementId" not in r[0]
    assert client.put("/api/projects/mobile-banking-app/acronym", json={"acronym": "MBX"}).status_code == 409  # ids were issued


def test_delete_project_needs_confirmation_and_removes_everything(client, tmp_path):
    base = "/api/projects/stylesync"
    wait_job(client, client.post(f"{base}/requirements", json={"externalId": "M1", "title": "Pay", "analyzeImpact": False}).json()["id"])
    client.post(f"{base}/tickets", json={"type": "bug", "title": "A bug"})
    pre = client.get(f"{base}/deletion-preview").json()
    assert pre["project"]["name"] == "StyleSync Wardrobe" and pre["counts"]["requirements"] == 1 and pre["counts"]["tickets"] == len(client.get(f"{base}/tickets").json()) > 1 and pre["runningJobs"] == []  # the bug plus the analysis' task tickets
    assert client.get("/api/projects/ghost/deletion-preview").status_code == 404

    assert client.delete(base).status_code == 400  # no confirmation
    wrong = client.delete(base, params={"confirm": "nope"})
    assert wrong.status_code == 400 and "confirmation does not match" in wrong.json()["detail"]
    assert client.get(base).status_code == 200 and client.get(f"{base}/tickets").json()  # nothing was deleted

    gone = client.delete(base, params={"confirm": "StyleSync Wardrobe"})
    assert gone.status_code == 200 and gone.json()["deleted"] == {"id": "stylesync", "name": "StyleSync Wardrobe"} and gone.json()["removed"]["requirements"] == 1
    assert client.get(base).status_code == 404 and client.get(f"{base}/tickets").status_code == 404
    assert [p["id"] for p in client.get("/api/projects").json()] == ["aae"]
    assert client.delete(base, params={"confirm": "stylesync"}).status_code == 404


def test_classes_are_described_by_purpose_and_matched_with_requirements(client, repo):
    base = "/api/projects/stylesync"
    for ext, title in (("M1", "Create order"), ("M2", "Pay order"), ("M3", "Export report")):  # REQ-SW-01..03
        wait_job(client, client.post(f"{base}/requirements", json={"externalId": ext, "title": title, "analyzeImpact": False}).json()["id"])
    assert client.get(f"{base}/code/classes").json()["classes"] == []  # nothing scanned yet
    rid = client.post(f"{base}/repositories", json={"location": str(repo)}).json()["repository"]["id"]
    assert client.post(f"{base}/repositories/{rid}/purposes/describe").status_code == 400  # scan first
    job = wait_job(client, client.post(f"{base}/repositories/{rid}/scan").json()["id"])
    assert job["status"] == "succeeded" and any("describing classes by purpose" in l for l in job["progress"])
    assert [r for r in client.get(f"{base}/repositories").json() if r["id"] == rid][0]["summary"]["classPurposes"]["classes"] == 4

    classes = client.get(f"{base}/code/classes").json()
    assert classes["categories"] == {"service": 2, "other": 1, "test": 1} and {c["name"] for c in classes["classes"]} == {"PaymentService", "OrderService", "ReportExporter", "TestOrders"}
    assert classes["categoryLabels"]["service"] == "Business service" and classes["classes"][0]["repositoryId"] == rid
    assert [c["name"] for c in client.get(f"{base}/code/classes", params={"category": "service", "q": "payments"}).json()["classes"]] == ["PaymentService"]
    again = client.post(f"{base}/repositories/{rid}/purposes/describe").json()
    assert again["embedded"] == 0 and again["unchanged"] == 4  # nothing changed, nothing re-embedded

    rel = client.get(f"{base}/requirements/REQ-SW-02/related-code", params={"limit": 2}).json()  # "Pay order"
    assert rel["requirement"]["title"] == "Pay order" and rel["classes"][0]["name"] == "PaymentService" and "relevance" in rel["classes"][0] and len(rel["classes"]) == 2
    assert "TestOrders" not in [c["name"] for c in client.get(f"{base}/requirements/REQ-SW-02/related-code", params={"limit": 10}).json()["classes"]]
    assert "TestOrders" in [c["name"] for c in client.get(f"{base}/requirements/REQ-SW-02/related-code", params={"limit": 10, "includeTests": True}).json()["classes"]]
    assert client.get(f"{base}/requirements/ghost/related-code").status_code == 404

    back = client.get(f"{base}/code/classes/requirements", params={"name": "ReportExporter"}).json()
    assert back["requirements"][0]["id"] == "REQ-SW-03" and back["class"]["category"] == "other"
    assert client.get(f"{base}/code/classes/requirements", params={"name": "Nope"}).status_code == 404

    t = client.get(f"{base}/traceability", params={"minScore": 0.3}).json()
    assert t["summary"]["requirements"] == 3 and t["summary"]["classes"] == 3 and {r["id"] for r in t["requirements"]} == {"REQ-SW-01", "REQ-SW-02", "REQ-SW-03"}
    assert t["requirements"][0]["classes"][0]["match"] in (True, False) and "uncovered" in t["summary"]
    assert client.get(f"{base}/traceability", params={"minScore": 0.999}).json()["summary"]["covered"] == 0

    # the optional, token-costing LLM refinement is a job
    refine = client.post(f"{base}/repositories/{rid}/purposes/refine", params={"limit": 5})
    assert refine.status_code == 202 and refine.json()["kind"] == "purposes"
    assert wait_job(client, refine.json()["id"])["status"] in ("succeeded", "failed")
    assert client.get("/api/projects/aae/code/classes").json()["classes"] == []  # purposes are per project


def _png(w=40, h=30, color=(200, 30, 30)):
    import io

    from PIL import Image

    b = io.BytesIO()
    Image.new("RGB", (w, h), color).save(b, "PNG")
    return b.getvalue()


def test_screenshots_are_attached_to_requirements_and_served_safely(client):
    import io

    from PIL import Image

    base = "/api/projects/stylesync"
    wait_job(client, client.post(f"{base}/requirements", json={"externalId": "M1", "title": "Pay with gift cards", "analyzeImpact": False}).json()["id"])
    up = client.post(f"{base}/requirements/M1/attachments", data={"caption": "pay screen", "by": "ann"},
                     files=[("files", ("../shot one.png", _png(), "image/png")), ("files", ("notes.pdf", b"%PDF-1.4 hello", "application/pdf")), ("files", ("fake.png", b"not a png", "image/png"))])
    assert up.status_code == 201
    body = up.json()
    assert len(body["uploaded"]) == 1 and body["uploaded"][0]["filename"] == "shot one.png" and body["uploaded"][0]["caption"] == "pay screen" and body["uploaded"][0]["createdBy"] == "ann"
    assert body["uploaded"][0]["url"].endswith(f"/attachments/{body['uploaded'][0]['id']}/content") and {r["filename"] for r in body["rejected"]} == {"notes.pdf", "fake.png"}
    only_bad = client.post(f"{base}/requirements/M1/attachments", files=[("files", ("x.svg", b"<svg onload='alert(1)'/>", "image/svg+xml"))])
    assert only_bad.status_code == 400 and "x.svg" in only_bad.json()["detail"]
    assert client.post(f"{base}/requirements/ghost/attachments", files=[("files", ("a.png", _png(), "image/png"))]).status_code == 404
    assert client.post(f"{base}/requirements/M1/attachments", files=[("files", ("a.png", b"\0" * (10 * 1024 * 1024 + 5), "image/png"))]).status_code == 413

    aid = body["uploaded"][0]["id"]
    sub = client.post(f"{base}/requirements/REQ-SW-01/attachments", files=[("files", ("sub.png", _png(color=(1, 2, 3)), "image/png"))]).json()["uploaded"][0]
    lst = client.get(f"{base}/requirements/REQ-SW-01/attachments").json()
    assert {(a["filename"], a["scope"]) for a in lst} == {("shot one.png", "own"), ("sub.png", "own")} and "data" not in lst[0]  # same second: no fixed order
    assert {a["scope"] for a in client.get(f"{base}/requirements/M1/attachments").json()} == {"own"}

    img = client.get(f"{base}/attachments/{aid}/content")
    assert img.status_code == 200 and img.headers["content-type"] == "image/png" and img.headers["x-content-type-options"] == "nosniff" and img.content == _png()
    assert 'inline; filename="shot one.png"' in img.headers["content-disposition"]
    big = client.post(f"{base}/requirements/M1/attachments", files=[("files", ("big.png", _png(2000, 1000, (5, 5, 5)), "image/png"))]).json()["uploaded"][0]
    thumb = client.get(f"{base}/attachments/{big['id']}/content", params={"maxDimension": 320})
    assert Image.open(io.BytesIO(thumb.content)).size == (320, 160)
    assert client.get(f"/api/projects/aae/attachments/{aid}/content").status_code == 404  # never across projects

    assert client.patch(f"{base}/attachments/{aid}", json={"caption": "new"}).json()["caption"] == "new"
    ctx = client.get(f"{base}/requirements/REQ-SW-01/context").json()
    assert ctx["requirement"]["kind"] == "requirement" and "## Attached screenshots and images (3)" in ctx["markdown"] and "new" in ctx["markdown"]
    assert len(ctx["attachments"]) == 3 and ctx["attachments"][0]["url"].startswith(f"{base}/attachments/")
    assert client.delete(f"{base}/attachments/{sub['id']}").status_code == 204 and client.delete(f"{base}/attachments/{sub['id']}").status_code == 404
    assert client.get(f"{base}/attachments/{sub['id']}/content").status_code == 404


def test_requirement_status_lifecycle_progress_and_summary(client):
    base = "/api/projects/stylesync"
    wait_job(client, client.post(f"{base}/requirements", json={"externalId": "M1", "title": "Pay with gift cards", "analyzeImpact": False}).json()["id"])
    wait_job(client, client.post(f"{base}/requirements/M1/plan").json()["id"])
    rows = client.get(f"{base}/requirements").json()
    assert {r["status"] for r in rows} == {"In Review"} and all(r["statusHistory"] == [] and r["suggestedStatus"] is None for r in rows)
    assert client.get(f"{base}/requirements/summary").json()["byStatus"] == {"In Review": 1, "Approved": 0, "In Progress": 0, "Implemented": 0, "Deferred": 0}
    assert sum(r["tasksTotal"] for r in rows) > 0 and all(r["tasksDone"] == 0 for r in rows)  # the brief's tasks are tickets

    r = client.patch(f"{base}/requirements/M1/status", json={"status": "Approved", "note": "agreed", "by": "ann"})
    assert r.status_code == 200 and r.json()["id"] == "REQ-SW-01" and r.json()["status"] == "Approved" and r.json()["statusUpdatedBy"] == "ann"
    assert [(h["previous"], h["status"], h["note"]) for h in r.json()["statusHistory"]] == [("In Review", "Approved", "agreed")]
    assert client.get(f"{base}/requirements/REQ-SW-01").json()["status"] == "Approved"
    assert client.get(f"{base}/requirements/summary").json()["byStatus"]["Approved"] == 1
    assert client.patch(f"{base}/requirements/REQ-SW-01/status", json={"status": "Rejected"}).status_code == 422  # removed status
    assert client.patch(f"{base}/requirements/ghost/status", json={"status": "Approved"}).status_code == 404

    # the progress of its Task tickets suggests the next status; it is never applied automatically
    task = next(t for t in client.get(f"{base}/tickets", params={"type": "task"}).json() if t["source"].get("requirementId") == "REQ-SW-01")
    client.post(f"{base}/tickets/{task['key']}/transition", json={"status": "in-progress"})
    now = client.get(f"{base}/requirements/REQ-SW-01").json()
    assert now["suggestedStatus"] == "In Progress" and now["status"] == "Approved" and now["tasksTotal"] >= 1

    # exports carry the status
    assert "Approved" in client.get(f"{base}/analyses/latest/export", params={"format": "csv"}).text



def test_requirements_list_has_one_row_per_requirement_and_no_sub_requirements(client):
    base = "/api/projects/stylesync"
    wait_job(client, client.post(f"{base}/requirements", json={"externalId": "M1", "title": "Pay with gift cards", "analyzeImpact": False}).json()["id"])
    wait_job(client, client.post(f"{base}/requirements", json={"externalId": "JIRA-7", "title": "Export reports", "analyzeImpact": False}).json()["id"])
    rows = client.get(f"{base}/requirements").json()
    assert len(rows) == 2
    for r in rows:  # the contract the listing page relies on: every row is a requirement with its own tasks
        assert not ({"parentRequirementId", "parentExternalId", "dependencies", "subtasks"} & set(r)) and r["tasks"] and r["taskDetails"] and "-SUB-" not in r["id"]
    assert {(r["id"], r["externalId"]) for r in rows} == {("REQ-SW-01", "M1"), ("REQ-SW-02", "JIRA-7")}
    assert client.get(f"{base}/requirements/REQ-SW-02").json()["externalId"] == "JIRA-7"


def test_ticket_standards_are_tagged_validated_and_returned_with_their_rules(client):
    base = "/api/projects/stylesync"
    t = client.post(f"{base}/tickets", json={"type": "task", "title": "Add endpoint", "standards": [{"id": "security", "version": "1.0"}, {"id": "coding-python"}]})
    assert t.status_code == 201 and t.json()["standards"] == [{"id": "security", "version": "1.0"}, {"id": "coding-python", "version": "1.0"}]
    key = t.json()["key"]
    d = client.get(f"{base}/tickets/{key}").json()
    sec = next(s for s in d["standards"] if s["id"] == "security")
    assert sec["rules"] and sec["available"] is True and sec["outdated"] is False and sec["techStack"] is None and "## Standards to follow" in d["standardsMarkdown"]
    p = client.patch(f"{base}/tickets/{key}", json={"standards": [{"id": "security"}]})
    assert p.status_code == 200 and [(s["id"], s["version"]) for s in p.json()["standards"]] == [("security", "1.0")]
    assert client.patch(f"{base}/tickets/{key}", json={"standards": []}).json()["standards"] == []
    assert client.patch(f"{base}/tickets/{key}", json={"title": "Renamed"}).json()["standards"] == []  # untouched when omitted
    assert client.patch(f"{base}/tickets/{key}", json={"standards": [{"id": "ghost"}]}).status_code == 404 or client.patch(f"{base}/tickets/{key}", json={"standards": [{"id": "ghost"}]}).status_code == 400
    assert client.post(f"{base}/tickets", json={"type": "task", "title": "x", "standards": [{"id": "security", "version": "9.9"}]}).status_code == 400


def test_custom_tags_on_tickets_and_auto_tags_on_tasks(client):
    base = "/api/projects/stylesync"
    wait_job(client, client.post(f"{base}/requirements", json={"externalId": "M1", "title": "Pay", "analyzeImpact": False}).json()["id"])
    tasks = [t for t in client.get(f"{base}/tickets").json() if t["type"] == "task"]
    assert tasks and all(t["labels"][0] == "M1" for t in tasks)  # created by the analysis
    key = tasks[0]["key"]
    patched = client.patch(f"{base}/tickets/{key}", json={"labels": [*tasks[0]["labels"], "sprint:24", "release:2026-12-15", "Sprint:24"], "by": "ann"}).json()
    assert patched["labels"][-2:] == ["sprint:24", "release:2026-12-15"] and patched["labels"].count("sprint:24") == 1  # duplicates collapse
    assert [t["key"] for t in client.get(f"{base}/tickets", params={"q": "release:2026-12-15"}).json()] == [key]
    assert client.patch(f"{base}/tickets/{key}", json={"labels": [f"t{n}" for n in range(31)]}).status_code == 422
    listed = client.get(f"{base}/requirements").json()
    assert listed and all(isinstance(t["tags"], list) for r in listed for t in r["taskDetails"])  # layer tags of every task


def test_tasks_are_written_from_the_architecture_and_quality_tasks_listed(client):
    base = "/api/projects/stylesync/requirements"
    wait_job(client, client.post(base, json={"externalId": "M1", "title": "Pay for orders", "analyzeImpact": False}).json()["id"])
    assert client.post(f"{base}/M1/tasks/generate").status_code == 400  # no change plan yet
    assert client.post(f"{base}/ghost/tasks/generate").status_code == 404
    assert wait_job(client, client.post(f"{base}/M1/plan").json()["id"])["status"] == "succeeded"

    made = client.post(f"{base}/M1/tasks/generate")
    assert made.status_code == 202 and made.json()["kind"] == "tasks" and made.json()["requirementRef"]
    assert wait_job(client, made.json()["id"])["status"] == "succeeded"
    tasks = [t for t in client.get("/api/projects/stylesync/tickets").json() if t["type"] == "task"]
    assert {t["title"] for t in tasks} == {"Add gift card model", "Gift card checkout screen"}

    assert client.get(f"{base}/M1/quality-tasks").json() == []
    assert client.post(f"{base}/M1/quality-tasks").status_code == 405  # they are created with the test cases
    qe = client.post(f"{base}/M1/test-cases/design")
    assert wait_job(client, qe.json()["id"])["status"] == "succeeded"
    listed = client.get(f"{base}/M1/quality-tasks").json()
    assert [t["title"] for t in listed] == ["Test: integration tests of Pay for orders"] and listed[0]["labels"][0] == "qe"
    assert client.get(f"{base}/ghost/quality-tasks").status_code == 404


def test_project_architect_inputs_are_saved_once_and_reused_by_requirements(client):
    base = "/api/projects/stylesync"
    empty = client.get(f"{base}/architect-inputs").json()
    assert empty["revision"] == 0 and empty["decisions"] == "" and empty["stacks"] == []
    saved = client.put(f"{base}/architect-inputs", json={"decisions": "Use Stripe", "constraints": "PCI DSS", "stacks": ["Python"], "by": "amit"})
    assert saved.status_code == 200 and saved.json()["revision"] == 1 and saved.json()["updatedBy"] == "amit"
    assert client.get(f"{base}/architect-inputs").json()["decisions"] == "Use Stripe"
    wait_job(client, client.post(f"{base}/requirements", json={"externalId": "M1", "title": "Pay", "analyzeImpact": False}).json()["id"])
    own = client.get(f"{base}/requirements/M1/architect-inputs").json()
    assert own["decisions"] == "" and own["project"]["decisions"] == "Use Stripe" and own["project"]["stacks"] == ["Python"]  # inherited, not copied
    assert client.put(f"{base}/architect-inputs", json={"decisions": "x" * 8001}).status_code == 422
    assert client.put(f"{base}/architect-inputs", json={"decisions": "d", "stacks": [f"s{n}" for n in range(21)]}).status_code == 422
    assert client.get("/api/projects/ghost/architect-inputs").status_code == 404


def test_a_ticket_analysis_is_saved_on_the_ticket_and_survives_a_refresh(client):
    base = "/api/projects/stylesync/tickets"
    key = client.post(base, json={"type": "task", "title": "Accept gift cards", "description": "Pay with a gift card"}).json()["key"]
    assert client.get(f"{base}/{key}").json()["analysis"] == {}
    started = client.post(f"{base}/{key}/analysis")
    assert started.status_code == 202 and started.json()["kind"] == "ticket-analysis"
    assert wait_job(client, started.json()["id"])["status"] == "succeeded"

    again = client.get(f"{base}/{key}").json()  # what the page reads after a refresh
    assert again["analysis"]["plan"]["title"] == "Accept gift cards" and again["analysis"]["markdown"].startswith("# Change plan: Accept gift cards")
    assert again["analysis"]["generatedAt"] and again["analysis"]["model"] == "fake"
    assert [a["action"] for a in again["activity"]][0] == "analyzed"

    listed = next(t for t in client.get(base).json() if t["key"] == key)
    assert listed["hasAnalysis"] is True and "analysis" not in listed  # lists stay small

    assert client.post(f"{base}/TSK-SW-999/analysis").status_code == 404
    review = client.post(base, json={"type": "governance-review", "title": "Review"}).json()["key"]
    assert client.post(f"{base}/{review}/analysis").status_code == 400


def test_the_assignee_list_offers_the_coding_agents(client):
    names = [a["name"] for a in client.get("/api/agents").json()]
    assert {"Code Generation Agent", "Claude", "GitHub Copilot", "Antigravity"} <= set(names)
    base = "/api/projects/stylesync/tickets"
    for agent in ("Claude", "GitHub Copilot", "Antigravity"):
        key = client.post(base, json={"type": "task", "title": f"For {agent}"}).json()["key"]
        patched = client.patch(f"{base}/{key}", json={"assignee": agent}).json()
        assert patched["assignee"] == agent and patched["assigneeType"] == "agent"
    assert [t["title"] for t in client.get(base, params={"assignee": "Claude", "assigneeType": "agent"}).json()] == ["For Claude"]


def test_admins_add_and_change_coding_agents_in_settings(client):
    alex = {}
    listed = client.get("/api/settings/coding-agents", headers=alex).json()
    assert {a["id"] for a in listed["agents"]} == {"claude", "github-copilot", "antigravity"} and listed["clients"] == ["claude", "copilot", "antigravity", "other"]
    added = client.post("/api/settings/coding-agents", headers=alex, json={"name": "Cursor", "client": "other", "description": "Cursor agent"})
    assert added.status_code == 201 and added.json()["client"] == "other" and added.json()["ticketTypes"] == ["task", "bug"]
    assert client.post("/api/settings/coding-agents", headers=alex, json={"name": "Cursor", "client": "other"}).status_code == 400  # duplicate name
    assert client.post("/api/settings/coding-agents", headers=alex, json={"name": "Vim", "client": "vim"}).status_code == 400  # unknown tool
    assert client.post("/api/settings/coding-agents", headers=alex, json={"name": "No tool"}).status_code == 422
    patched = client.patch("/api/settings/coding-agents/cursor", headers=alex, json={"enabled": False, "client": "copilot"}).json()
    assert patched["enabled"] is False and patched["client"] == "copilot"
    assert client.patch("/api/settings/coding-agents/impact-analyst", headers=alex, json={"enabled": False}).status_code == 404  # not a coding agent
    assert client.patch("/api/settings/coding-agents/ghost", headers=alex, json={"enabled": False}).status_code == 404


def test_a_project_chooses_its_coding_agents(client):
    base = "/api/projects/stylesync/coding-agents"
    first = client.get(base).json()
    assert first["configured"] is False and all(a["supported"] for a in first["agents"])
    chosen = client.put(base, json={"agentIds": ["claude"], "by": "ann"}).json()
    assert chosen["configured"] is True and [a["id"] for a in chosen["agents"] if a["supported"]] == ["claude"]
    assert client.put(base, json={"agentIds": ["code-generation"]}).status_code == 400  # not a coding agent
    assert client.put(base, json={}).status_code == 422  # the field is required (null resets)
    assert client.put(base, json={"agentIds": None}).json()["configured"] is False
    assert client.get("/api/projects/ghost/coding-agents").status_code == 404



def test_the_setup_files_come_from_the_api_for_a_project_and_a_repository(client, repo):
    base = "/api/projects/stylesync"
    plain = client.get(f"{base}/agent-setup", params={"client": "claude", "transport": "stdio", "mcpDir": "/opt/aae/aae-mcp"}).json()
    assert plain["client"] == "claude" and plain["agent"] == "Claude" and [f["path"] for f in plain["files"]] == ["CLAUDE.md", ".mcp.json"]
    assert 'project_id="stylesync"' in plain["files"][0]["content"] and "/opt/aae/aae-mcp" in plain["files"][1]["content"]
    assert "## This repository" not in plain["files"][0]["content"]
    over_http = client.get(f"{base}/agent-setup", params={"client": "copilot", "transport": "http", "mcpUrl": "https://aae.example.com/mcp"}).json()
    assert [f["path"] for f in over_http["files"]] == [".github/copilot-instructions.md", ".vscode/mcp.json"] and "https://aae.example.com/mcp" in over_http["files"][1]["content"]
    registered = client.post(f"{base}/repositories", json={"location": str(repo)})
    assert registered.status_code == 201
    repo_id, repo_name = registered.json()["repository"]["id"], registered.json()["repository"]["name"]
    specific = client.get(f"{base}/agent-setup", params={"client": "claude", "repositoryId": repo_id}).json()
    assert "## This repository" in specific["files"][0]["content"] and repo_name in specific["files"][0]["content"]

    assert client.get(f"{base}/agent-setup", params={"client": "vim"}).status_code == 400
    assert client.get(f"{base}/agent-setup", params={"client": "claude", "transport": "http", "mcpUrl": "javascript:alert(1)"}).status_code == 400
    assert client.get(f"{base}/agent-setup", params={"client": "claude", "repositoryId": "nope"}).status_code == 404
    assert client.get(f"{base}/agent-setup").status_code == 422  # the tool is required
    assert client.get("/api/projects/ghost/agent-setup", params={"client": "claude"}).status_code == 404


def test_a_requirement_is_assigned_and_its_work_package_and_completion_come_from_the_api(client):
    base = "/api/projects/stylesync/requirements"
    wait_job(client, client.post(base, json={"externalId": "M1", "title": "Pay", "analyzeImpact": False}).json()["id"])
    assert client.get(base).json()[0]["assignee"] is None

    assigned = client.put(f"{base}/M1/assignee", json={"assignee": "Claude", "assigneeType": "agent", "by": "ann"})
    assert assigned.status_code == 200 and assigned.json()["assignee"] == "Claude" and assigned.json()["assigneeType"] == "agent"
    listed = client.get(base).json()[0]
    assert listed["assignee"] == "Claude" and listed["assigneeType"] == "agent"
    assert client.put(f"{base}/M1/assignee", json={"assignee": "Nobody", "assigneeType": "agent"}).status_code == 400
    assert client.put(f"{base}/M1/assignee", json={"assignee": "Claude", "assigneeType": "robot"}).status_code == 422
    assert client.put(f"{base}/ghost/assignee", json={"assignee": "Claude", "assigneeType": "agent"}).status_code == 404

    work = client.get(f"{base}/M1/work").json()
    keys = [t["key"] for t in work["tasks"]]
    assert keys and work["requirement"]["assignee"] == "Claude" and work["progress"]["total"] == len(keys) and work["testCases"]
    first = client.post(f"{base}/M1/work/complete", json={"keys": keys[:1], "by": "Claude", "comment": "done and tested"}).json()
    assert first["completed"] == keys[:1] and first["requirementReady"] is False
    done = client.post(f"{base}/M1/work/complete", json={"keys": keys, "by": "Claude"}).json()
    assert done["alreadyDone"] == keys[:1] and done["requirementReady"] is True and done["progress"]["allDone"] is True
    assert client.post(f"{base}/M1/work/complete", json={"keys": []}).status_code == 422
    assert client.post(f"{base}/M1/work/complete", json={"keys": ["TSK-SW-999"]}).status_code == 400
    assert client.put(f"{base}/M1/assignee", json={"assignee": None}).json()["assignee"] is None



def test_one_local_user_and_no_access_management(client):
    me = client.get("/api/me").json()
    assert me["user"]["id"] == "u-local" and me["user"]["name"] == local_user()["name"] and me["platformAdmin"] is True and me["enforce"] is False
    assert [u["id"] for u in client.get("/api/onboarding/options").json()["users"]] == ["u-local"]  # nobody else to assign or pick
    assert client.get("/api/settings/access").status_code == 404 and client.post("/api/settings/access/users", json={"name": "x", "email": "x@y.z"}).status_code == 404
    assert client.get("/api/settings/models").status_code == 200 and client.get("/api/projects/aae/deletion-preview").status_code == 200  # no header needed


def test_test_cases_are_designed_listed_exported_and_not_run_unless_enabled(client):
    base = "/api/projects/stylesync/requirements"
    wait_job(client, client.post(base, json={"externalId": "M1", "title": "Pay for orders", "analyzeImpact": False}).json()["id"])
    view = client.get(f"{base}/M1/test-cases").json()
    assert [c["path"] for c in view["testCases"]] == ["positive", "negative"] and view["testCases"][0]["expectedResults"] == ["accepted"]
    assert view["analysis"]["standards"] == ["testing v1.0"] and view["stale"] is False and view["executionEnabled"] is False
    assert [c["path"] for c in client.get(base).json()[0]["testCases"]] == ["positive", "negative"]  # the requirement list names them too

    made = client.post(f"{base}/M1/test-cases/design")
    assert made.status_code == 202 and made.json()["kind"] == "test-cases"
    assert wait_job(client, made.json()["id"])["status"] == "succeeded"
    data = client.get(f"{base}/M1/test-cases/data.csv")
    assert data.headers["content-type"].startswith("text/csv") and data.text.startswith("data_set_id,coverage_item,technique,valid_invalid,input_code")
    refused = client.post(f"{base}/M1/test-cases/run", json={"caseIds": []})
    assert refused.status_code == 400 and "RA_TEST_EXECUTION_ENABLED" in refused.json()["detail"]
    assert client.post(f"{base}/M1/test-cases/run").status_code == 400  # the body is optional
    assert client.get(f"{base}/ghost/test-cases").status_code == 404


def test_implemented_requirements_are_imported_and_survive_a_new_analysis(client):
    base = "/api/projects/stylesync/requirements"
    made = client.post(f"{base}/import", json={"format": "json", "text": '[{"id": "OLD-1", "title": "Sign in", "acceptanceCriteria": ["Works"]}, "Sign out"]'})
    assert made.status_code == 202 and made.json()["kind"] == "import"
    done = wait_job(client, made.json()["id"])
    assert done["status"] == "succeeded" and len(done["result"]["imported"]) == 2
    listed = client.get(base).json()
    assert [(r["title"], r["status"], r["imported"]) for r in listed] == [("Sign in", "Implemented", True), ("Sign out", "Implemented", True)]
    wait_job(client, client.post("/api/projects/stylesync/analyses", json={"text": "M1 Pay"}).json()["id"])
    listed = client.get(base).json()
    assert [r["imported"] for r in listed] == [False, False, True, True] and [r["rank"] for r in listed] == [1, 2, 3, 4]
    summary = client.get(f"{base}/summary").json()
    assert summary["total"] == 4 and summary["byStatus"]["Implemented"] == 2 and sum(summary["byMoscow"].values()) == 2
    assert client.post(f"{base}/import", json={"format": "json", "text": "{"}).status_code == 400
    assert client.post(f"{base}/import", json={"format": "xml", "text": "x"}).status_code == 422
    assert client.post("/api/projects/ghost/requirements/import", json={"format": "lines", "text": "x"}).status_code == 404


def test_folders_can_be_browsed_under_the_allowed_roots_only(client, tmp_path, monkeypatch):
    from requirements_analysis.config import settings

    (tmp_path / "shop" / ".git").mkdir(parents=True)
    monkeypatch.setattr(settings, "repo_browse_roots", [tmp_path])
    view = client.get("/api/repositories/browse").json()
    assert view["path"] == str(tmp_path.resolve()) and view["folders"] == [{"name": "shop", "path": str(tmp_path.resolve() / "shop"), "isGit": True, "hasAaeConfig": False}]
    assert client.get("/api/repositories/browse", params={"path": "/"}).status_code == 400
    assert client.get("/api/repositories/browse", params={"path": str(tmp_path / "gone")}).status_code == 404
