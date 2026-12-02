"""Human-in-the-loop policy: decides which agent actions are sensitive."""
from dataclasses import dataclass

from .config import settings


@dataclass
class Decision:
    needs_approval: bool
    reason: str = ""
    risk: str = "low"


def check(action: str, params: dict) -> Decision:
    if action == "pay_invoice":
        amt = float(params.get("amount", 0))
        if amt > settings.pay_invoice_threshold:
            return Decision(True, f"Payment of ${amt:,.0f} exceeds the ${settings.pay_invoice_threshold:,.0f} auto-pay limit", "high")
    elif action == "create_purchase_order":
        total = float(params.get("total", 0))
        if params.get("over_budget"):
            return Decision(True, f"Purchase of ${total:,.0f} exceeds the department budget headroom", "high")
        if total > settings.purchase_order_threshold:
            return Decision(True, f"Purchase of ${total:,.0f} exceeds the ${settings.purchase_order_threshold:,.0f} auto-order limit", "medium")
    elif action == "apply_discount":
        pct = float(params.get("pct", 0))
        if pct > settings.discount_threshold_pct:
            return Decision(True, f"Discount of {pct:g}% exceeds the {settings.discount_threshold_pct:g}% limit", "high")
        if float(params.get("overdue", 0)) > 0:
            return Decision(True, "Customer has overdue invoices", "medium")
    elif action == "extend_offer":
        risk = "high" if params.get("over_budget") else "medium"
        return Decision(True, "Hiring offers always require human approval", risk)
    elif action == "approve_leave":
        days = int(params.get("days", 0))
        if days > settings.leave_days_threshold:
            return Decision(True, f"{days}-day leave exceeds the {settings.leave_days_threshold}-day auto-approve limit", "low")
    return Decision(False)
