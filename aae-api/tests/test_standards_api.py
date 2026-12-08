from requirements_analysis.config import local_user
def test_meta_and_list(client):
    m = client.get("/api/standards/meta").json()
    assert [c["id"] for c in m["categories"]] == ["security", "coding", "architecture", "testing"]
    assert "Python" in m["techStackSuggestions"]
    coding = client.get("/api/standards", params={"category": "coding"}).json()
    assert {s["techStack"] for s in coding} == {"Python", "Spring Boot", "Java", "Unix"}
    assert next(s for s in coding if s["techStack"] == "Spring Boot")["hasDraft"] is True
    assert len(client.get("/api/standards").json()) == 7


def test_detail_shows_draft_with_changes_and_history(client):
    d = client.get("/api/standards/coding-spring-boot").json()
    assert [v["status"] for v in d["versions"]] == ["draft", "published"]
    cur = d["current"]
    assert cur["status"] == "draft" and cur["targetVersion"] == "1.1" and cur["changes"]["total"] == 2
    assert cur["reviewers"][0]["name"] == local_user()["name"] and cur["content"]["rules"][0]["level"] in ("Required", "Recommended")
    pub = client.get(f"/api/standards/coding-spring-boot/versions/{d['versions'][1]['id']}").json()
    assert pub["version"] == "1.0" and pub["changes"] is None


def test_edit_publish_flow(client):
    d = client.post("/api/standards/coding-python/draft", json={}).json()
    cur = d["current"]
    assert cur["status"] == "draft" and cur["changes"]["total"] == 0
    assert client.post("/api/standards/coding-python/draft", json={}).status_code == 409
    assert client.post("/api/standards/coding-python/publish", json={}).status_code == 400  # nothing changed
    content = cur["content"]
    content["rules"].append({"title": "Use pathlib", "description": "Prefer pathlib over os.path", "level": "Recommended"})
    d = client.put("/api/standards/coding-python/draft", json={"content": content, "changeType": "Major",
                                                              "versionNotes": "notes", "reviewers": ["u-local"], "by": "Ann"}).json()
    assert d["current"]["targetVersion"] == "2.0" and d["current"]["changes"]["added"] == 1 and d["current"]["updatedBy"] == "Ann"
    d = client.post("/api/standards/coding-python/publish", json={"by": "Ann"}).json()
    assert d["standard"]["latestPublished"] == "2.0" and d["standard"]["hasDraft"] is False
    assert d["current"]["version"] == "2.0" and d["current"]["publishedBy"] == "Ann" and len(d["versions"]) == 2
    opts = client.get("/api/onboarding/options").json()["standardOptions"]
    assert next(o for o in opts if o["id"] == "coding-python")["version"] == "2.0"


def test_create_tech_stack_validation_and_discard(client):
    r = client.post("/api/standards", json={"category": "coding", "techStack": "Go"})
    assert r.status_code == 201 and r.json()["standard"]["id"] == "coding-go" and r.json()["current"] is None
    assert client.post("/api/standards", json={"category": "coding", "techStack": "go"}).status_code == 409
    assert client.post("/api/standards", json={"category": "coding"}).status_code == 400
    assert client.post("/api/standards", json={"category": "nope"}).status_code == 422
    assert client.get("/api/standards/ghost").status_code == 404
    bad = client.put("/api/standards/coding-go/draft", json={"content": {"rules": [{"title": ""}]}})
    assert bad.status_code == 422
    ok = client.put("/api/standards/coding-go/draft", json={"content": {"rules": [{"title": "One"}]}})
    assert ok.status_code == 200 and ok.json()["current"]["targetVersion"] == "1.0"
    assert client.delete("/api/standards/coding-go/draft").json()["current"] is None
    assert client.delete("/api/standards/coding-go/draft").status_code == 404


TEXT = """Coding rules

1. Name tests after behaviour: tests must describe the behaviour they check.
2. [Recommended] Keep functions short - functions should stay under 40 lines.
3. Comments may explain why, not what.
"""


def rule_titles(client, sid="coding-python"):
    return [r["title"] for r in client.get(f"/api/standards/{sid}").json()["current"]["content"]["rules"]]


def test_import_preview_reads_rules_without_saving_anything(client, service):
    before = client.get("/api/standards/coding-python").json()
    r = client.post("/api/standards/coding-python/import/preview", json={"text": TEXT + "\n4. Format and lint with ruff: already there."})
    assert r.status_code == 200 and r.json()["method"] == "parser"
    rules = r.json()["rules"]
    assert [(x["level"], x["title"], x["exists"]) for x in rules] == [("Required", "Name tests after behaviour", False), ("Recommended", "Keep functions short", False),
                                                                      ("Optional", "Comments may explain why, not what", False), ("Required", "Format and lint with ruff", True)]
    assert any("introduction" in w for w in r.json()["warnings"])
    assert client.get("/api/standards/coding-python").json() == before  # nothing was saved: no draft was created
    assert client.post("/api/standards/coding-python/import/preview", json={"text": ""}).status_code == 422
    assert client.post("/api/standards/ghost/import/preview", json={"text": TEXT}).status_code == 404
    from requirements_analysis.standards_import import ExtractedRule, ExtractedRules

    class Model:  # opt-in AI mode: one model call that structures the text (the real one costs tokens)
        calls = 0

        def generate(self, system, user, schema, *a):
            Model.calls += 1
            return ExtractedRules(rules=[ExtractedRule(title="Hash passwords", description="Use bcrypt.", level="Required")])

    service._llm_factory = lambda p=None, m=None: Model()
    ai = client.post("/api/standards/coding-python/import/preview", json={"text": TEXT, "useAi": True})
    assert ai.status_code == 200 and ai.json()["method"] == "llm" and [r["title"] for r in ai.json()["rules"]] == ["Hash passwords"] and Model.calls == 1
    client.post("/api/standards/coding-python/import/preview", json={"text": TEXT})  # the default is the free parser: no model call
    assert Model.calls == 1
    service._llm_factory = lambda p=None, m=None: (_ for _ in ()).throw(RuntimeError("No API key"))
    assert client.post("/api/standards/coding-python/import/preview", json={"text": TEXT, "useAi": True}).status_code == 503


def test_import_adds_the_rules_to_the_draft_and_nothing_is_published(client):
    published = rule_titles(client)
    r = client.post("/api/standards/coding-python/import", json={"text": TEXT + "\n4. Format and lint with ruff: dup", "by": "ann"})
    assert r.status_code == 200 and r.json()["added"] == 3 and r.json()["skippedDuplicates"] == 1 and r.json()["method"] == "parser" and r.json()["total"] == len(published) + 3
    detail = client.get("/api/standards/coding-python").json()
    assert detail["standard"]["hasDraft"] is True and detail["current"]["status"] == "draft" and "Keep functions short" in rule_titles(client)
    assert [v for v in detail["versions"] if v["status"] == "published"][0]["content"]["rules"].__len__() == len(published)  # published version unchanged
    assert all(x["id"] for x in detail["current"]["content"]["rules"])
    replaced = client.post("/api/standards/coding-python/import", json={"text": "- Only this one must hold", "replace": True}).json()
    assert replaced["removed"] == len(published) + 3 and replaced["added"] == 1 and rule_titles(client) == ["Only this one must hold"]
    assert client.post("/api/standards/coding-python/import", json={"text": "???"}).status_code == 400  # nothing readable: refused, not an empty import


def test_delete_one_several_or_all_rules_of_the_draft(client):
    n = len(rule_titles(client))
    client.post("/api/standards/coding-python/draft", json={})
    ids = [r["id"] for r in client.get("/api/standards/coding-python").json()["current"]["content"]["rules"]]
    one = client.delete(f"/api/standards/coding-python/draft/rules/{ids[0]}", params={"by": "bob"})
    assert one.status_code == 200 and len(one.json()["current"]["content"]["rules"]) == n - 1 and ids[0] not in [r["id"] for r in one.json()["current"]["content"]["rules"]]
    assert client.delete("/api/standards/coding-python/draft/rules/nope").status_code == 404
    some = client.request("DELETE", "/api/standards/coding-python/draft/rules", json={"ruleIds": ids[1:3]})
    assert some.status_code == 200 and len(some.json()["current"]["content"]["rules"]) == n - 3
    assert client.request("DELETE", "/api/standards/coding-python/draft/rules", json={"ruleIds": ["nope"]}).status_code == 404
    everything = client.delete("/api/standards/coding-python/draft/rules")
    assert everything.status_code == 200 and everything.json()["current"]["content"]["rules"] == []
    published = [v for v in everything.json()["versions"] if v["status"] == "published"][0]
    assert len(published["content"]["rules"]) == n  # the published version still has them
    back = client.delete("/api/standards/coding-python/draft")  # discarding the draft brings every rule back
    assert back.status_code == 200 and len(back.json()["current"]["content"]["rules"]) == n


def test_security_architecture_and_testing_standards_can_be_set_per_technology(client):
    created = client.post("/api/standards", json={"category": "security", "techStack": "Python", "by": "ann"})
    assert created.status_code == 201 and created.json()["standard"]["id"] == "security-python" and created.json()["standard"]["techStack"] == "Python"
    assert created.json()["standard"]["title"] == "Python Security Standards"
    assert client.post("/api/standards", json={"category": "security", "techStack": "python"}).status_code == 409  # one per category and technology
    assert client.post("/api/standards", json={"category": "testing", "techStack": "React"}).status_code == 201
    assert client.post("/api/standards", json={"category": "coding"}).status_code == 400  # a coding standard still needs a technology
    sec = client.get("/api/standards", params={"category": "security"}).json()
    assert [(s["id"], s["techStack"]) for s in sec] == [("security", None), ("security-python", "Python")]  # the general one first
    assert client.get("/api/standards/security").json()["standard"]["techStack"] is None
    assert client.put("/api/standards/security-python/draft", json={"content": {"rules": [{"title": "Pin dependencies", "level": "Required"}]}}).status_code == 200
    assert client.post("/api/standards/security-python/publish", json={"by": "ann"}).json()["standard"]["latestPublished"] == "1.0"


def test_import_grouped_files_each_rule_under_its_category(client):
    text = "- Encrypt traffic with TLS: never send credentials in clear text.\n- Use type hints on public functions.\n- Unit tests must cover new code."
    r = client.post("/api/standards/import-grouped", json={"text": text, "techStack": "Python", "by": "ann"})
    assert r.status_code == 200
    by = {g["category"]: g for g in r.json()["groups"]}
    assert set(by) == {"security", "coding", "testing"} and by["security"]["standardId"] == "security-python" and by["security"]["created"] is True and r.json()["unplaced"] == []
    assert rule_titles(client, "security-python")[0].startswith("Encrypt traffic") and client.get("/api/standards/security-python").json()["standard"]["hasDraft"] is True
    # reviewed rules (with a category the user changed) are taken as they are; without a technology coding rules are not placed
    rules = [{"title": "Rotate keys", "category": "security"}, {"title": "Name things well", "category": "coding"}]
    g = client.post("/api/standards/import-grouped", json={"rules": rules}).json()
    assert g["method"] == "reviewed" and g["unplaced"] == ["Name things well"] and [x["standardId"] for x in g["groups"]] == ["security"]
    assert client.post("/api/standards/import-grouped", json={}).status_code == 400
    assert client.post("/api/standards/import-grouped", json={"text": "???"}).status_code == 400
    assert client.post("/api/standards/coding-python/import/preview", json={"text": text}).json()["rules"][0]["category"] == "security"
