"""Side-effecting business actions. Integrations (email, bank, ERP) are simulated by DB updates;
swap the bodies for real connectors. Agents never call these directly - they go through
AgentContext.propose(), which applies the approval policy first."""
from sqlalchemy import select
from sqlalchemy.orm import Session

from .models import Budget, Deal, Employee, InventoryItem, Invoice, LeaveRequest, PurchaseOrder, utcnow


def _get(session: Session, model, pk, label: str):
    obj = session.get(model, pk)
    if obj is None:
        raise ValueError(f"{label} #{pk} not found")
    return obj


def send_payment_reminder(s: Session, p: dict) -> str:
    inv = _get(s, Invoice, p["invoice_id"], "Invoice")
    inv.reminders_sent += 1
    inv.last_reminder_at = utcnow()
    return f"Reminder #{inv.reminders_sent} sent to {inv.party} for invoice #{inv.id}"


def pay_invoice(s: Session, p: dict) -> str:
    inv = _get(s, Invoice, p["invoice_id"], "Invoice")
    if inv.status == "paid":
        raise ValueError(f"Invoice #{inv.id} is already paid")
    inv.status = "paid"
    fin = s.scalar(select(Budget).where(Budget.department == "Finance"))
    if fin:
        fin.spent += inv.amount
    return f"Paid ${inv.amount:,.2f} to {inv.party} (invoice #{inv.id})"


def send_followup(s: Session, p: dict) -> str:
    deal = _get(s, Deal, p["deal_id"], "Deal")
    deal.last_activity = utcnow().date()
    return f"Follow-up email sent to {deal.contact or deal.company}"


def apply_discount(s: Session, p: dict) -> str:
    deal = _get(s, Deal, p["deal_id"], "Deal")
    pct = float(p["pct"])
    deal.value = round(deal.value * (1 - pct / 100), 2)
    deal.discount_pct = pct
    deal.last_activity = utcnow().date()
    return f"Applied {pct:g}% discount to {deal.company}; new deal value ${deal.value:,.2f}"


def approve_leave(s: Session, p: dict) -> str:
    leave = _get(s, LeaveRequest, p["leave_id"], "Leave request")
    leave.status = "approved"
    emp = s.get(Employee, leave.employee_id)
    return f"Approved {leave.days}-day leave for {emp.name if emp else leave.employee_id}"


def extend_offer(s: Session, p: dict) -> str:
    emp = _get(s, Employee, p["employee_id"], "Candidate")
    emp.status = "offered"
    return f"Offer extended to {emp.name} ({emp.role}, ${emp.salary:,.0f}/yr)"


def create_purchase_order(s: Session, p: dict) -> str:
    po = PurchaseOrder(sku=p["sku"], qty=int(p["qty"]), total=float(p["total"]), supplier=p.get("supplier", ""))
    s.add(po)
    ops = s.scalar(select(Budget).where(Budget.department == "Operations"))
    if ops:
        ops.spent += po.total
    s.flush()
    return f"PO #{po.id} placed with {po.supplier or 'supplier'}: {po.qty} x {po.sku} (${po.total:,.2f})"


REGISTRY = {
    "send_payment_reminder": send_payment_reminder,
    "pay_invoice": pay_invoice,
    "send_followup": send_followup,
    "apply_discount": apply_discount,
    "approve_leave": approve_leave,
    "extend_offer": extend_offer,
    "create_purchase_order": create_purchase_order,
}


def execute(session: Session, action: str, params: dict) -> str:
    if action not in REGISTRY:
        raise ValueError(f"Unknown action '{action}'")
    return REGISTRY[action](session, params)
