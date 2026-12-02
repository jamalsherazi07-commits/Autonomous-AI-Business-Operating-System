def submit(client, goal, agent=None):
    r = client.post("/api/tasks", json={"goal": goal, **({"agent": agent} if agent else {})})
    assert r.status_code == 202
    return client.get(f"/api/tasks/{r.json()['id']}").json()


def kinds(task):
    return [s["kind"] for s in task["steps"]]


def test_health(client):
    body = client.get("/api/health").json()
    assert body["status"] == "ok" and body["event_bus"] == "memory"


def test_agents_listed(client):
    names = {a["name"] for a in client.get("/api/agents").json()}
    assert names == {"finance", "sales", "hr", "operations"}


def test_collections_auto_executes_non_sensitive_actions(client):
    t = submit(client, "Chase overdue invoices with payment reminders")
    assert t["status"] == "completed" and t["agents"] == ["finance"]
    assert "Acme Corp" in t["summary"] and "Globex" in t["summary"]
    assert client.get("/api/approvals?status=pending").json() == []
    # running it again within 3 days must not spam reminders
    t2 = submit(client, "Chase overdue invoices with payment reminders")
    assert "skipped" in t2["summary"]


def test_large_payment_requires_approval_then_executes(client):
    t = submit(client, "Pay invoice #6")
    assert t["status"] == "awaiting_approval"
    [appr] = t["approvals"]
    assert appr["status"] == "pending" and appr["action_type"] == "pay_invoice"

    r = client.post(f"/api/approvals/{appr['id']}/decision", json={"approve": True, "decided_by": "cfo", "note": "ok"})
    assert r.status_code == 200 and r.json()["status"] == "executed"
    assert client.get(f"/api/tasks/{t['id']}").json()["status"] == "completed"
    # decision persisted to long-term memory
    mems = client.get("/api/memory?q=Office Landlord rent").json()
    assert any(m["kind"] == "decision" and "cfo" in m["content"] for m in mems)
    # cannot decide twice
    assert client.post(f"/api/approvals/{appr['id']}/decision", json={"approve": False}).status_code == 409


def test_small_payment_auto_pays(client):
    t = submit(client, "Pay invoice #5")
    assert t["status"] == "completed" and "Paid $1,850" in t["summary"]


def test_discount_delegates_to_finance_and_is_gated_on_overdue(client):
    t = submit(client, "Give Acme Corp a 10% discount")
    assert t["status"] == "awaiting_approval"  # 10% is under limit, but Acme has overdue invoices
    delegations = [s for s in t["steps"] if s["kind"] == "delegate" and s["to_agent"] == "finance"]
    replies = [s for s in t["steps"] if s["kind"] == "reply" and s["to_agent"] == "sales"]
    assert delegations and replies and "overdue" in replies[0]["content"]
    [appr] = t["approvals"]
    assert "overdue" in appr["reason"].lower() and "Precedent" in appr["reason"]

    client.post(f"/api/approvals/{appr['id']}/decision", json={"approve": False, "note": "collect first"})
    t = client.get(f"/api/tasks/{t['id']}").json()
    assert t["status"] == "completed" and t["approvals"][0]["status"] == "rejected"


def test_hiring_flags_over_budget_via_finance(client):
    t = submit(client, "Hire Priya Sharma")
    assert t["agents"] == ["hr"] and t["status"] == "awaiting_approval"
    [appr] = t["approvals"]
    assert appr["risk"] == "high" and "OVER BUDGET" in appr["summary"]
    client.post(f"/api/approvals/{appr['id']}/decision", json={"approve": True})
    emp = [a for a in client.get("/api/approvals").json() if a["id"] == appr["id"]][0]
    assert emp["status"] == "executed" and "Offer extended" in emp["result"]


def test_leave_splits_auto_and_gated(client):
    t = submit(client, "Process pending leave requests")
    assert len(t["approvals"]) == 1 and t["approvals"][0]["params"]["days"] == 8
    assert "Approved 3-day leave" in t["summary"]


def test_reorder_mixes_auto_orders_and_approval(client):
    t = submit(client, "Reorder low stock inventory")
    assert t["agents"] == ["operations"] and t["status"] == "awaiting_approval"
    assert "PO #" in t["summary"]  # cheap paper auto-ordered
    [appr] = t["approvals"]
    assert appr["params"]["sku"] == "BATT-LI-50"
    # second run must not duplicate the auto-ordered PO nor queue a second approval
    t2 = submit(client, "Reorder low stock inventory")
    assert len(client.get("/api/approvals?status=pending").json()) == 1
    assert "already awaiting" in t2["summary"] and "PO #" not in t2["summary"]


def test_multi_agent_overview_routes_to_all(client):
    t = submit(client, "Give me a business overview")
    assert sorted(t["agents"]) == ["finance", "hr", "operations", "sales"] and t["status"] == "completed"
    assert "Pipeline" in t["summary"] or "pipeline" in t["summary"]


def test_forced_agent_and_unroutable_goal(client):
    assert submit(client, "show status", agent="sales")["agents"] == ["sales"]
    t = submit(client, "make me a sandwich")
    assert t["status"] == "failed" and "couldn't route" in t["summary"]


def test_task_history_is_ordered_and_complete(client):
    t = submit(client, "Pay invoice #5")
    assert [s["seq"] for s in t["steps"]] == sorted(s["seq"] for s in t["steps"])
    assert {"plan", "tool", "result", "system"} <= set(kinds(t))


def test_report_generation(client):
    r = client.post("/api/reports")
    assert r.status_code == 201
    body = client.get(f"/api/reports/{r.json()['id']}").json()["body"]
    for heading in ("Finance Agent", "Sales Agent", "HR Agent", "Operations Agent"):
        assert heading in body


def test_workflow_runs_tasks_and_report(client):
    wfs = client.get("/api/workflows").json()
    sweep = next(w for w in wfs if "sweep" in w["name"].lower())
    assert client.post(f"/api/workflows/{sweep['id']}/run").status_code == 202
    tasks = [t for t in client.get("/api/tasks").json() if t["source"] == "workflow"]
    assert len(tasks) == 3
    assert any(sweep["name"] in r["title"] for r in client.get("/api/reports").json())


def test_workflow_validation_and_patch(client):
    assert client.post("/api/workflows", json={"name": "x", "steps": [{"type": "bogus"}]}).status_code == 422
    wf = client.post("/api/workflows", json={"name": "ok", "steps": [{"type": "report"}]}).json()
    assert client.patch(f"/api/workflows/{wf['id']}", json={"enabled": False}).json()["enabled"] is False


def test_memory_crud_and_dashboard(client):
    m = client.post("/api/memory", json={"content": "Globex prefers invoices on net-45 terms", "agent": "finance"}).json()
    assert any(x["id"] == m["id"] for x in client.get("/api/memory?q=Globex terms").json())
    assert client.delete(f"/api/memory/{m['id']}").status_code == 204
    k = client.get("/api/dashboard").json()["kpis"]
    assert k["receivables_overdue"] == 20600 and k["headcount"] == 8


def test_events_stream_records_activity(client):
    submit(client, "Pay invoice #6")
    types = {e["type"] for e in client.get("/api/events").json()}
    assert {"task_created", "approval_requested", "task_updated"} <= types


def test_business_data_and_logs_endpoints(client):
    submit(client, "Give Acme Corp a 10% discount")
    biz = client.get("/api/business").json()
    assert len(biz["invoices"]) >= 7 and len(biz["deals"]) >= 5 and len(biz["employees"]) >= 10
    assert len(biz["leave_requests"]) == 2 and biz["leave_requests"][0]["employee_name"]
    logs = client.get("/api/logs?kind=delegate").json()
    assert any(l["agent"] == "sales" and l["to_agent"] == "finance" for l in logs)
    fin_logs = client.get("/api/logs?agent=finance").json()
    assert fin_logs and all(l["agent"] == "finance" or l["to_agent"] == "finance" for l in fin_logs)

