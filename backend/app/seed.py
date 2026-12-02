"""Demo dataset, seeded once on an empty database. Designed so each agent path is exercised:
auto-executed actions, approval-gated actions, cross-agent delegation and memory precedents."""
from datetime import date, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .models import Budget, Deal, Employee, InventoryItem, Invoice, LeaveRequest, Memory, Workflow


def seed(s: Session) -> bool:
    if s.scalar(select(func.count()).select_from(Invoice)):
        return False
    d = lambda n: date.today() + timedelta(days=n)  # noqa: E731

    s.add_all([
        Invoice(party="Acme Corp", kind="receivable", amount=12400, due_date=d(-21), description="Platform license Q3"),
        Invoice(party="Globex", kind="receivable", amount=8200, due_date=d(-5), description="Consulting retainer"),
        Invoice(party="Initech", kind="receivable", amount=3000, due_date=d(10), description="Support plan"),
        Invoice(party="Umbrella Ltd", kind="receivable", amount=15000, due_date=d(-30), status="paid", description="Implementation"),
        Invoice(party="CloudHost Inc", kind="payable", amount=1850, due_date=d(3), description="Hosting - November"),
        Invoice(party="Office Landlord LLC", kind="payable", amount=9500, due_date=d(5), description="Office rent"),
        Invoice(party="Freight Co", kind="payable", amount=2300, due_date=d(12), description="Shipping"),
    ])
    s.add_all([
        Budget(department="Finance", monthly_limit=12000, spent=3000),
        Budget(department="Sales", monthly_limit=30000, spent=18000),
        Budget(department="Engineering", monthly_limit=40000, spent=38500),
        Budget(department="Operations", monthly_limit=15000, spent=9000),
        Budget(department="HR", monthly_limit=8000, spent=2500),
    ])
    s.add_all([
        Deal(company="Acme Corp", contact="Jane Cooper", value=40000, stage="negotiation", probability=0.7, last_activity=d(-3)),
        Deal(company="Globex", contact="Hank Scorpio", value=25000, stage="proposal", probability=0.5, last_activity=d(-20)),
        Deal(company="Initech", contact="Bill Lumbergh", value=18000, stage="qualified", probability=0.3, last_activity=d(-25)),
        Deal(company="Hooli", contact="Gavin Belson", value=60000, stage="lead", probability=0.1, last_activity=d(-6)),
        Deal(company="Stark Industries", contact="Pepper Potts", value=52000, stage="won", probability=1.0, last_activity=d(-9)),
    ])
    people = [
        ("Dana Whitfield", "Account Executive", "Sales", 78000), ("Omar Haddad", "Backend Engineer", "Engineering", 105000),
        ("Lena Fischer", "Frontend Engineer", "Engineering", 98000), ("Sam Okafor", "DevOps Engineer", "Engineering", 110000),
        ("Mia Tanaka", "Warehouse Lead", "Operations", 62000), ("Noah Bennett", "Logistics Coordinator", "Operations", 58000),
        ("Ava Romero", "HR Manager", "HR", 82000), ("Leo Grant", "Accountant", "Finance", 76000),
    ]
    emps = [Employee(name=n, role=r, department=dep, salary=sal) for n, r, dep, sal in people]
    emps += [
        Employee(name="Priya Sharma", role="Senior Engineer", department="Engineering", salary=96000, status="candidate"),
        Employee(name="Marcus Lee", role="Sales Representative", department="Sales", salary=72000, status="candidate"),
    ]
    s.add_all(emps)
    s.flush()
    s.add_all([
        LeaveRequest(employee_id=emps[0].id, days=3, reason="Family event"),
        LeaveRequest(employee_id=emps[1].id, days=8, reason="Annual vacation"),
    ])
    s.add_all([
        InventoryItem(sku="PAPER-TH-80", name="Thermal printer paper", qty=40, reorder_level=100, unit_cost=3.5, supplier="PaperWorld"),
        InventoryItem(sku="BATT-LI-50", name="Lithium battery packs", qty=12, reorder_level=50, unit_cost=48, supplier="VoltSupply"),
        InventoryItem(sku="BOX-M-200", name="Shipping boxes (M)", qty=420, reorder_level=150, unit_cost=0.9, supplier="PackRight"),
        InventoryItem(sku="LBL-4X6", name="Shipping labels 4x6", qty=900, reorder_level=300, unit_cost=0.05, supplier="PackRight"),
    ])
    s.add_all([
        Memory(agent="shared", kind="fact", importance=3, content="Acme Corp has paid late on 3 of the last 4 invoices; avoid concessions while invoices are overdue."),
        Memory(agent="finance", kind="fact", importance=2, content="Office Landlord LLC rent is paid on the 5th via bank transfer; late fees are 2%."),
        Memory(agent="operations", kind="fact", importance=2, content="VoltSupply lead time is 9 days; battery packs are critical for the handheld scanner line."),
        Memory(agent="hr", kind="decision", importance=2, content="Engineering hiring was frozen last quarter due to budget overrun; revisit only with CFO sign-off."),
        Memory(agent="sales", kind="fact", importance=2, content="Company policy: discounts above 15% require leadership approval."),
    ])
    s.add_all([
        Workflow(name="Daily business report", description="Compile and store a cross-department report every 24h.",
                 steps=[{"type": "report"}], interval_minutes=1440, enabled=True),
        Workflow(name="Collections & restock sweep", description="Chase overdue invoices, re-engage stale deals, restock low inventory, then report.",
                 steps=[{"type": "task", "goal": "Chase overdue invoices with payment reminders"},
                        {"type": "task", "goal": "Follow up on stale deals"},
                        {"type": "task", "goal": "Reorder low stock inventory"},
                        {"type": "report"}],
                 interval_minutes=None, enabled=True),
    ])
    return True
