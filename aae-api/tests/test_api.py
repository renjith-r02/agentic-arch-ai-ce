from requirements_analysis.config import local_user
import time


def wait_job(client, job_id, timeout=30):
    end = time.time() + timeout
    while time.time() < end:
        j = client.get(f"/api/jobs/{job_id}").json()
        if j["status"] in ("succeeded", "failed"):
            return j
        time.sleep(0.1)
    raise AssertionError("job timed out")


def test_health(client):
    j = client.get("/api/health").json()
    assert j["status"] == "ok" and j["knowledgeChunks"] > 0


def test_projects_crud_and_options(client):
    ps = client.get("/api/projects").json()
    assert {p["id"] for p in ps} >= {"stylesync", "aae"} and "updatedAt" in ps[0]
    assert [p["id"] for p in client.get("/api/projects", params={"search": "wardrobe"}).json()] == ["stylesync"]
    r = client.post("/api/projects", json={"name": "Ledger", "techStack": ["React"]})
    assert r.status_code == 201 and r.json()["id"] == "ledger" and r.json()["updatedBy"] == local_user()["name"]
    assert client.post("/api/projects", json={"name": "ledger"}).status_code == 409
    assert client.get("/api/projects/ghost").status_code == 404
    assert "standardOptions" in client.get("/api/onboarding/options").json()


def test_requirements_empty_before_first_analysis(client):
    assert client.get("/api/projects/stylesync/requirements").json() == []
    s = client.get("/api/projects/stylesync/requirements/summary").json()
    assert s["total"] == 0 and s["runId"] is None


def test_analysis_flow_and_human_override(client):
    r = client.post("/api/projects/stylesync/analyses", json={"text": "M1 Sign in\nM2 Pay", "name": "first"})
    assert r.status_code == 202
    job = wait_job(client, r.json()["id"])
    assert job["status"] == "succeeded", job
    reqs = client.get("/api/projects/stylesync/requirements").json()
    assert len(reqs) == 2 and reqs[0]["rank"] == 1
    first = reqs[0]
    assert first["quadrant"] in ("Q1", "Q2", "Q3", "Q4") and first["wiegers"]["band"] in ("High", "Medium", "Low")
    assert first["tasks"] and first["taskDetails"][0]["estCodingTokens"] > 0 and "subtasks" not in first and "parentRequirementId" not in first
    assert client.get("/api/projects/aae/requirements").json() == []  # project isolation
    summary = client.get("/api/projects/stylesync/requirements/summary").json()
    assert summary["total"] == 2 and summary["estimatedEffort"] > 0 and summary["runName"] == "first"

    last = reqs[-1]["id"]
    p = client.patch(f"/api/projects/stylesync/requirements/{last}/priority",
                     json={"priority": "High", "rank": 1, "note": "board ask", "by": "ann"})
    assert p.status_code == 200 and p.json()["overridden"] and p.json()["humanPriority"] == "High"
    assert client.get("/api/projects/stylesync/requirements").json()[0]["id"] == last
    p = client.patch(f"/api/projects/stylesync/requirements/{last}/priority", json={"clear": True})
    assert not p.json()["overridden"] and p.json()["history"][-1]["by"] == "human"
    assert client.patch(f"/api/projects/stylesync/requirements/{last}/priority", json={}).status_code == 400
    assert client.patch("/api/projects/stylesync/requirements/NOPE/priority", json={"priority": "Low"}).status_code == 404
    assert client.get(f"/api/projects/stylesync/requirements/{last}").json()["id"] == last

    runs = client.get("/api/projects/stylesync/analyses").json()
    assert runs[0]["name"] == "first"
    e = client.get(f"/api/projects/stylesync/analyses/{runs[0]['runId']}/export", params={"format": "csv"})
    assert e.headers["content-type"].startswith("text/csv") and "rank,id" in e.text
    assert client.get("/api/projects/stylesync/analyses/latest/export", params={"format": "xml"}).status_code == 400


def test_list_mode_and_validation_errors(client):
    body = {"requirements": [{"id": "A", "title": "t", "description": "d"}]}
    job = wait_job(client, client.post("/api/projects/stylesync/analyses", json=body).json()["id"])
    assert job["status"] == "succeeded"
    assert client.post("/api/projects/stylesync/analyses", json={}).status_code == 400
    assert client.post("/api/projects/ghost/analyses", json={"text": "x"}).status_code == 404
    assert client.get("/api/jobs/nope").status_code == 404


def test_job_failure_reported(client, service):
    service._llm_factory = lambda p=None, m=None: (_ for _ in ()).throw(RuntimeError("No API key found"))
    r = client.post("/api/projects/stylesync/analyses", json={"text": "x"})
    assert r.status_code == 503 and "No API key" in r.json()["detail"]


def test_knowledge_search(client):
    r = client.get("/api/knowledge/search", params={"q": "prioritization MoSCoW", "op": "prioritization", "limit": 3})
    assert r.status_code == 200 and 0 < len(r.json()) <= 3 and "prioritization" in r.json()[0]["operation"]


def test_internal_and_external_ids_and_add_one_requirement(client):
    job = wait_job(client, client.post("/api/projects/stylesync/analyses", json={"requirements": [
        {"id": "M1", "title": "Sign in", "description": "d"}]}).json()["id"])
    reqs = client.get("/api/projects/stylesync/requirements").json()
    assert {r["id"] for r in reqs} == {"REQ-SW-01"} and {r["externalId"] for r in reqs} == {"M1"} and reqs[0]["status"] == "In Review"
    # lookup by either id
    assert client.get("/api/projects/stylesync/requirements/m1").json()["id"] == "REQ-SW-01"
    assert client.get("/api/projects/stylesync/requirements/REQ-SW-SUB-01").status_code == 404  # no sub-requirements any more
    p = client.patch("/api/projects/stylesync/requirements/M1/priority", json={"priority": "Low", "note": "x"})
    assert p.status_code == 200 and p.json()["id"] == "REQ-SW-01" and p.json()["humanPriority"] == "Low"

    r = client.post("/api/projects/stylesync/requirements", json={"externalId": "JIRA-42", "title": "Gift cards", "description": "Buy gift cards"})
    assert r.status_code == 202
    done = wait_job(client, r.json()["id"])
    assert done["status"] == "succeeded" and done["runId"] == job["runId"]
    after = client.get("/api/projects/stylesync/requirements").json()
    assert len(after) == 2 and {x["externalId"] for x in after if x["id"] not in {y["id"] for y in reqs}} == {"JIRA-42"}
    assert next(x for x in after if x["id"] == "REQ-SW-01")["overridden"] is True  # human override kept
    assert client.get("/api/projects/stylesync/requirements/summary").json()["total"] == 2
    assert len(client.get("/api/projects/stylesync/analyses").json()) == 1

    assert client.post("/api/projects/stylesync/requirements", json={"externalId": "jira-42", "title": "Dup"}).status_code == 409
    assert client.post("/api/projects/stylesync/requirements", json={"title": ""}).status_code == 422
    assert client.post("/api/projects/ghost/requirements", json={"title": "t"}).status_code == 404
    only_title = wait_job(client, client.post("/api/projects/stylesync/requirements", json={"title": "No external id"}).json()["id"])
    assert only_title["status"] == "succeeded"


def test_knowledge_is_ingested_through_the_running_server(client):  # 87 business-analysis chunks + 12 of the testing reference
    r = client.post("/api/knowledge/ingest", json={"recreate": True})
    assert r.status_code == 200 and r.json()["indexed"] == 99 and r.json()["total"] == 99 and r.json()["collection"]
    assert client.get("/api/health").json()["knowledgeChunks"] == 99
