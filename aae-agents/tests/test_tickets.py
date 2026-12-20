import pytest

from requirements_analysis.service import ServiceError
from requirements_analysis.tickets import TicketError, TicketNotFound, TicketStore


@pytest.fixture
def st():
    return TicketStore(":memory:")


def test_keys_hierarchy_and_workflow(st):
    acr = st.create("aae", type="architecture-change-request", title="Pay with gift cards", reporter="ann")
    assert acr.key == "AAE-1" and acr.status == "incoming" and acr.priority == "Medium"
    task = st.create("aae", type="task", title="Add endpoint", parent_key=acr.key)
    bug = st.create("aae", type="bug", title="Rounding", parent_key=acr.key)
    assert [task.key, bug.key] == ["AAE-2", "AAE-3"] and st.create("other", type="task", title="x").key == "OTHER-1"
    for gone in ("requirement", "sub-task", "adr", "artifact-update"):
        with pytest.raises(TicketError, match="type must be one of"):
            st.create("aae", type=gone, title="removed")
    with pytest.raises(TicketError, match="cannot be placed under"):
        st.create("aae", type="task", title="bad", parent_key=task.key)
    with pytest.raises(TicketError, match="cannot be placed under"):
        st.create("aae", type="architecture-change-request", title="nested", parent_key=acr.key)
    with pytest.raises(TicketError, match="title is required"):
        st.create("aae", type="task", title="  ")
    with pytest.raises(TicketNotFound):
        st.get("aae", "AAE-99")

    with pytest.raises(TicketError, match="cannot move"):
        st.transition("aae", "AAE-1", "awaiting-input")  # incoming -> awaiting input is not allowed
    st.transition("aae", "aae-2", "in-progress", actor="bob")
    with pytest.raises(TicketError, match="finish the child tickets"):
        st.transition("aae", "AAE-1", "done")
    st.transition("aae", "AAE-2", "done")
    st.transition("aae", "AAE-3", "done")
    done = st.transition("aae", "AAE-1", "done")
    assert done.resolved_at and st.transition("aae", "AAE-1", "in-progress").resolved_at is None  # reopening clears it
    assert st.counts("aae") == {"incoming": 0, "triaged": 0, "in-progress": 1, "awaiting-input": 0, "done": 2}
    assert [a.action for a in st.activity("aae", "AAE-1")][:2] == ["transitioned", "transitioned"]


def test_update_comment_links_search_and_delete(st):
    a = st.create("aae", type="task", title="Alpha", description="payment gateway", labels=["M1"])
    b = st.create("aae", type="bug", title="Beta")
    st.update("aae", a.key, actor="ann", priority="High", assignee="bob", labels=["M1", "x"], title="Alpha 2")
    t = st.get("aae", a.key)
    assert (t.priority, t.assignee, t.labels, t.title) == ("High", "bob", ["M1", "x"], "Alpha 2")
    with pytest.raises(TicketError):
        st.update("aae", a.key, priority="Urgent")
    assert "priority: Medium → High" in st.activity("aae", a.key)[0].detail
    c = st.add_comment("aae", a.key, "ann", " looks good ")
    assert c.body == "looks good" and len(st.comments("aae", a.key)) == 1
    with pytest.raises(TicketError):
        st.add_comment("aae", a.key, "ann", " ")
    st.link("aae", a.key, b.key, "blocks")
    assert st.links("aae", a.key)[0]["type"] == "blocks" and st.links("aae", b.key)[0]["type"] == "is blocked by"
    with pytest.raises(TicketError, match="itself"):
        st.link("aae", a.key, a.key, "relates to")
    assert [x.key for x in st.list("aae", q="gateway")] == [a.key] and [x.key for x in st.list("aae", type="bug")] == [b.key] and [x.key for x in st.list("aae", assignee="bob")] == [a.key]
    st.unlink("aae", b.key, a.key)
    assert st.links("aae", a.key) == []
    st.delete("aae", b.key)
    with pytest.raises(TicketNotFound):
        st.get("aae", b.key)


def test_source_ref_is_unique_per_project(st):
    st.create("aae", type="task", title="x", source_ref="task:1")
    assert st.by_source("aae", "task:1").title == "x"
    with pytest.raises(Exception):
        st.create("aae", type="task", title="dup", source_ref="task:1")
    st.create("other", type="task", title="ok", source_ref="task:1")


def test_analysis_creates_task_tickets_without_a_change_plan(svc):
    """Regression (AAE-20): the tasks of a requirement analysis are listed in the tickets section as soon as the analysis finishes."""
    job = svc.wait(svc.add_requirement("aae", title="Pay with gift cards", description="Customers can pay with a gift card", external_id="M1", analyze_impact=False).id, 30)
    assert job.status == "succeeded" and any("task ticket(s)" in line for line in job.progress)
    tickets = svc.list_tickets("aae")
    analysed_tasks = svc.get_run("aae").requirements[0].tasks
    assert tickets and len(tickets) == len(analysed_tasks)
    assert {t.key for t in tickets} == {t.id for t in analysed_tasks}
    assert all(t.type == "task" and t.status == "incoming" and t.labels[0] == "M1" and t.source["kind"] == "analysis" for t in tickets)
    svc.wait(svc.start_requirement_plan("aae", "M1").id, 60)  # building the brief later must not duplicate them
    assert len(svc.list_tickets("aae")) == len(tickets)


def test_analysis_tickets_are_not_duplicated_by_a_second_sync(svc):
    svc.wait(svc.add_requirement("aae", title="Pay with gift cards", description="d", external_id="M1", analyze_impact=False).id, 30)
    before = len(svc.list_tickets("aae"))
    assert svc.sync_analysis_tickets("aae", svc.get_run("aae")) == 0
    assert len(svc.list_tickets("aae")) == before


def test_analysis_converts_the_briefs_tasks_into_tickets(svc):
    from test_agent import FakeLLM  # noqa: F401  (svc already wires the fake LLM)

    svc.wait(svc.add_requirement("aae", title="Pay with gift cards", description="Customers can pay with a gift card", external_id="M1", analyze_impact=False).id, 30)
    job = svc.wait(svc.start_requirement_plan("aae", "M1").id, 60)
    assert job.status == "succeeded"
    tickets = svc.list_tickets("aae")
    assert all(t.type == "task" for t in tickets)  # no Requirement ticket any more
    tasks = tickets
    assert all(t.labels[0] == "M1" and t.source["requirement_id"] == "REQ-AAE-01" and "sub_requirement_id" not in t.source for t in tasks) and all(t.reporter == "analysis" and t.artifacts[0]["kind"] == "brief" for t in tasks)  # the brief links itself to the tickets
    brief_tasks = svc.get_brief("aae", "M1")[0].content["requirement"]["tasks"]
    assert brief_tasks and len(tasks) == len(brief_tasks) and all(t.parent_key is None and t.status == "incoming" for t in tasks)
    assert {t.title for t in tasks} == {t["title"] for t in brief_tasks}

    # re-analysing never duplicates, and keeps human edits
    svc.tickets.update("aae", tasks[0].key, title=tasks[0].title, assignee="ann")
    svc.wait(svc.start_requirement_plan("aae", "M1").id, 60)
    again = svc.list_tickets("aae")
    assert len(again) == len(tickets) and next(t for t in again if t.key == tasks[0].key).assignee == "ann"

    d = svc.ticket_detail("aae", tasks[0].key)
    assert d["children"] == [] and d["transitions"] == ["triaged", "in-progress", "done"] and d["parent"] is None
    meta = svc.ticket_meta("aae")
    assert [t["id"] for t in meta["types"]] == ["architecture-change-request", "impact-analysis-task", "governance-review", "task", "bug"] and meta["counts"]["incoming"] == len(tickets)


def test_aa_rag_suggestions_for_the_create_dialog(svc):
    svc.wait(svc.add_requirement("aae", title="Pay with gift cards", description="Customers can pay with a gift card", external_id="M1", analyze_impact=False).id, 30)
    svc.wait(svc.start_requirement_plan("aae", "M1").id, 60)
    s = svc.suggest_ticket_context("aae", "task", "Support gift card payments for orders. Needs a new endpoint.")
    assert s["title"] == "Support gift card payments for orders"
    assert "related_decisions" not in s
    assert any(a["kind"] == "diagram" for a in s["all_artifacts"]) and s["total_artifacts"] >= 2 and {x["id"] for x in s["standards"]} >= {"security"}
    empty = svc.suggest_ticket_context("aae", "task", "")
    assert empty["title"] == "" and empty["impacted_systems"] == [] and empty["impact"] is None


def test_agents_can_be_assigned_tickets_like_users(st):
    names = [a.name for a in st.agents()]
    assert "Code Generation Agent" in names and "Test Analysis Agent" in names and len(names) == 9 and all(a.enabled for a in st.agents())
    t = st.create("aae", type="task", title="Implement", assignee="bob")
    assert (t.assignee, t.assignee_type) == ("bob", "user")
    t = st.update("aae", t.key, actor="ann", assignee="code-generation")  # an agent id resolves to the agent
    assert (t.assignee, t.assignee_type) == ("Code Generation Agent", "agent") and "bob → Code Generation Agent (agent)" in st.activity("aae", t.key)[0].detail
    assert [x.key for x in st.list("aae", assignee_type="agent")] == [t.key] and st.list("aae", assignee="bob") == []
    t = st.update("aae", t.key, assignee="Bob", assignee_type="user")  # explicit kind wins
    assert (t.assignee, t.assignee_type) == ("Bob", "user")
    assert st.update("aae", t.key, assignee="").assignee is None and st.get("aae", t.key).assignee_type is None  # "" unassigns
    with pytest.raises(TicketNotFound):
        st.update("aae", t.key, assignee="Ghost Agent", assignee_type="agent")

    st.update_agent("code-generation", enabled=False)
    with pytest.raises(TicketError, match="disabled"):
        st.update("aae", t.key, assignee="Code Generation Agent")
    mine = st.create_agent("Docs Agent", "Writes docs", ["architecture-change-request"])
    assert mine.id == "docs-agent" and st.create("aae", type="task", title="Docs", assignee="Docs Agent").assignee_type == "agent"
    with pytest.raises(TicketError, match="already exists"):
        st.create_agent("docs agent")
    with pytest.raises(TicketError, match="unknown ticket type"):
        st.create_agent("Bad", ticket_types=["epic"])
    assert [a.name for a in st.agents(include_disabled=False)].count("Code Generation Agent") == 0


def test_existing_databases_gain_the_assignee_type_column(tmp_path):
    import sqlite3

    path = tmp_path / "old.db"
    db = sqlite3.connect(path)
    db.execute("CREATE TABLE tickets (project_id TEXT NOT NULL, number INTEGER NOT NULL, key TEXT NOT NULL, type TEXT NOT NULL, title TEXT NOT NULL, description TEXT DEFAULT '', "
               "status TEXT NOT NULL, priority TEXT NOT NULL, assignee TEXT, reporter TEXT, parent_key TEXT, labels TEXT, architecture TEXT, artifacts TEXT, source TEXT, "
               "source_ref TEXT, created_at TEXT, updated_at TEXT, resolved_at TEXT, PRIMARY KEY (project_id, number))")
    db.execute("INSERT INTO tickets VALUES ('aae',1,'AAE-1','task','Old','', 'incoming','Medium','ann','x',NULL,'[]','{}','[]','{}',NULL,'t','t',NULL)")
    db.commit()
    db.close()
    old = TicketStore(path)
    assert old.get("aae", "AAE-1").assignee_type == "user"
    assert old.create("aae", type="task", title="New", assignee="Code Generation Agent").assignee_type == "agent"


def test_ticket_keys_follow_the_id_convention(svc):
    svc.wait(svc.add_requirement("aae", title="Pay with gift cards", description="pay", external_id="M1", analyze_impact=False).id, 30)
    svc.wait(svc.start_requirement_plan("aae", "M1").id, 60)
    run = svc.get_run("aae")
    br = run.requirements[0]
    tickets = svc.list_tickets("aae")
    assert br.id == "REQ-AAE-01" and not any(t.type == "requirement" for t in tickets)
    task_ids = sorted(t.id for r in run.requirements for t in r.tasks)
    assert sorted(t.key for t in tickets if t.type == "task") == task_ids and all(k.startswith("TSK-AAE-") for k in task_ids)

    # manual tickets draw from the same counter, so keys never collide
    nxt_task = svc.create_ticket("aae", type="task", title="By hand")
    assert nxt_task.key == f"TSK-AAE-{len(task_ids) + 1:02d}"
    assert svc.create_ticket("aae", type="bug", title="Bug").key == "BUG-AAE-01"  # bugs: BUG-<acronym>-nn, own counter
    assert svc.create_ticket("aae", type="bug", title="Another bug").key == "BUG-AAE-02"
    assert svc.create_ticket("aae", type="governance-review", title="Review").key.startswith("AAE-")  # the other types keep <acronym>-n
    assert svc.create_ticket("aae", type="task", title="Next by hand").key == f"TSK-AAE-{len(task_ids) + 2:02d}"  # bugs do not consume task numbers
    assert svc.ticket_detail("aae", nxt_task.key.lower())["key"] == nxt_task.key  # keys are case-insensitive
    with pytest.raises(TicketError, match="already exists"):
        svc.tickets.create("aae", type="task", title="dup", key=nxt_task.key)


def test_project_acronym_rules(svc):
    ps = svc.projects
    assert [(p.id, p.acronym) for p in ps.list()] == [("aae", "AAE"), ("stylesync", "SW")] or {p.id: p.acronym for p in ps.list()} == {"aae": "AAE", "stylesync": "SW"}
    made = ps.create(name="Mobile Banking App")
    assert made.acronym == "MBA" and ps.create(name="Mega Brand Agency").acronym == "MBA2"  # unique
    assert ps.create(name="Checkout", acronym="chk1").acronym == "CHK1"
    with pytest.raises(ValueError, match="2-8 letters"):
        ps.create(name="Bad One", acronym="1")
    assert ps.set_acronym(made.id, "mb").acronym == "MB"  # changeable until an id has been issued
    with pytest.raises(ValueError, match="already used"):
        ps.set_acronym(made.id, "AAE")
    ps.next_ref(made.id, "requirement")
    from requirements_analysis.projects import AcronymLocked

    with pytest.raises(AcronymLocked):
        ps.set_acronym(made.id, "MBX")
    assert ps.set_acronym(made.id, "MB").acronym == "MB"  # setting the same value is fine
    assert ps.next_ref(made.id, "requirement") == "REQ-MB-02" and ps.next_ref(made.id, "task") == "TSK-MB-01"
    for gone in ("epic", "sub_task", "sub_requirement"):
        with pytest.raises(ValueError, match="unknown id kind"):
            ps.next_ref(made.id, gone)


def test_tickets_of_removed_types_are_purged_on_start(tmp_path):
    path = tmp_path / "t.db"
    st = TicketStore(path)
    st.create("aae", type="task", title="Keep me")
    for n, ty in enumerate(("requirement", "sub-task", "adr", "artifact-update"), 1):  # rows written by an older version
        st._db.execute("INSERT INTO tickets (project_id, number, key, type, title, status, priority, parent_key, labels, architecture, artifacts, source, created_at, updated_at) "
                       "VALUES ('aae', ?, ?, ?, 'old', 'incoming', 'Medium', ?, '[]', '{}', '[]', '{}', 't', 't')", (n + 1, f"OLD-{n}", ty, "OLD-1" if ty == "sub-task" else None))
    st._db.execute("UPDATE tickets SET parent_key='OLD-1' WHERE key='AAE-1'")
    st._db.execute("INSERT INTO ticket_comments (project_id, key, author, body, created_at) VALUES ('aae','OLD-1','a','b','t')")
    st._db.execute("UPDATE agents SET ticket_types=? WHERE id='architecture-agent'", ('["artifact-update", "adr", "architecture-change-request"]',))
    st._db.commit()
    st2 = TicketStore(path)
    assert [t.key for t in st2.list("aae")] == ["AAE-1"] and st2.get("aae", "AAE-1").parent_key is None
    assert st2._db.execute("SELECT COUNT(*) FROM ticket_comments").fetchone()[0] == 0
    assert st2.agent("architecture-agent").ticket_types == ["architecture-change-request"]


def test_standards_tagged_on_a_ticket_are_pulled_in_at_their_version(svc):
    t = svc.create_ticket("aae", type="task", title="Add endpoint", standards=[{"id": "security", "version": "1.0"}, {"id": "coding-python"}, {"id": "security", "version": "1.0"}])
    assert t.standards == [{"id": "security", "version": "1.0"}, {"id": "coding-python", "version": "1.0"}]  # no version = latest published; tagged once
    d = svc.ticket_detail("aae", t.key)
    sec = next(s for s in d["standards"] if s["id"] == "security")
    assert sec["version"] == "1.0" and sec["title"] and sec["available"] and sec["outdated"] is False and sec["rules"] and {"level", "title", "description"} <= set(sec["rules"][0])
    assert "## Standards to follow" in d["standards_markdown"] and f"{sec['title']} v1.0" in d["standards_markdown"] and sec["rules"][0]["title"] in d["standards_markdown"]

    # a newer version is published later: the ticket stays on the tagged one and says it is outdated
    from requirements_analysis.standards import Rule

    svc.standards.import_rules("security", [Rule(title="Rotate keys every 90 days")], by="ann")
    svc.standards.publish("security", by="ann", change_type="Minor")
    again = next(s for s in svc.ticket_detail("aae", t.key)["standards"] if s["id"] == "security")
    assert again["version"] == "1.0" and again["outdated"] is True and again["latest_version"] == "1.1"
    assert svc.update_ticket("aae", t.key, actor="ann", standards=[{"id": "security", "version": "1.1"}]).standards == [{"id": "security", "version": "1.1"}]
    assert svc.update_ticket("aae", t.key, actor="ann", standards=[]).standards == [] and svc.ticket_detail("aae", t.key)["standards_markdown"] == ""
    assert "standards" in svc.tickets.activity("aae", t.key)[0].detail

    for bad, msg in (({"id": "ghost"}, "not found"), ({"id": "security", "version": "9.9"}, "no published version 9.9")):
        with pytest.raises(ServiceError, match=msg):
            svc.create_ticket("aae", type="task", title="x", standards=[bad])
        with pytest.raises(ServiceError, match=msg):
            svc.update_ticket("aae", t.key, standards=[bad])
    assert svc.create_ticket("aae", type="bug", title="no standards").standards == []


def test_the_coding_agents_can_be_assigned_tickets_and_have_a_work_queue_name(st):
    assert {"Claude", "GitHub Copilot", "Antigravity"} <= {a.name for a in st.agents()}
    for ref, name in (("claude", "Claude"), ("github-copilot", "GitHub Copilot"), ("antigravity", "Antigravity"), ("Antigravity", "Antigravity")):  # by id or by name
        t = st.create("aae", type="task", title=f"For {name}", assignee=ref)
        assert (t.assignee, t.assignee_type) == (name, "agent")
        assert set(st.agent(ref).ticket_types) == {"task", "bug"}


def test_databases_created_before_the_coding_agents_get_them_on_start_without_touching_other_agents(tmp_path):
    path = tmp_path / "old.db"
    old = TicketStore(path)
    old._db.execute("DELETE FROM agents WHERE id IN ('claude', 'github-copilot', 'antigravity')")  # what an older database looks like
    old._db.execute("UPDATE agents SET enabled=0, description='tuned' WHERE id='code-generation'")  # an admin's change to an existing agent
    old._db.execute("INSERT INTO agents (id, name, description, ticket_types, enabled, created_at) VALUES ('my-claude', 'claude', 'my own agent', '[]', 1, '2026-01-01')")  # an admin-made agent that already uses a default's name
    old._db.commit()

    reopened = TicketStore(path)

    names = [a.name for a in reopened.agents()]
    assert {"GitHub Copilot", "Antigravity"} <= set(names)
    assert names.count("claude") == 1 and "Claude" not in names  # the name was taken: the admin's agent is left alone
    kept = reopened.agent("code-generation")
    assert kept.enabled is False and kept.description == "tuned"
    again = TicketStore(path)
    assert len(again.agents()) == len(reopened.agents())  # idempotent: reopening adds nothing more
