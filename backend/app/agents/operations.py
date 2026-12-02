from sqlalchemy import select

from ..models import InventoryItem, PurchaseOrder
from .base import Agent, Skill
from .context import AgentContext
from .types import AgentReply
from .util import money


def _low(s):
    return [i for i in s.scalars(select(InventoryItem).order_by(InventoryItem.name)).all() if i.qty <= i.reorder_level]


def overview(ctx: AgentContext, _: str) -> AgentReply:
    s = ctx.session
    items = s.scalars(select(InventoryItem)).all()
    low = _low(s)
    open_pos = s.scalars(select(PurchaseOrder).where(PurchaseOrder.status == "ordered")).all()
    lines = [
        f"- Inventory value: **{money(sum(i.qty * i.unit_cost for i in items))}** across {len(items)} SKUs",
        f"- Low stock: {len(low)}" + (" ⚠️ " + ", ".join(i.name for i in low) if low else ""),
        f"- Open purchase orders: {len(open_pos)} ({money(sum(p.total for p in open_pos))})",
    ]
    return AgentReply("\n".join(lines), {"low_stock": len(low)})


def inventory_status(ctx: AgentContext, _: str) -> AgentReply:
    items = ctx.session.scalars(select(InventoryItem).order_by(InventoryItem.name)).all()
    lines = [f"- {i.name} ({i.sku}): {i.qty} on hand / reorder at {i.reorder_level}" + (" ⚠️ LOW" if i.qty <= i.reorder_level else "") for i in items]
    return AgentReply("Inventory:\n" + "\n".join(lines))


def reorder(ctx: AgentContext, _: str) -> AgentReply:
    s = ctx.session
    ordered_skus = {p.sku for p in s.scalars(select(PurchaseOrder).where(PurchaseOrder.status == "ordered"))}
    todo = [i for i in _low(s) if i.sku not in ordered_skus]
    if not todo:
        return AgentReply("Nothing to reorder - no low-stock SKUs without an open PO.")
    plan = [(i, max(i.reorder_level * 2 - i.qty, 1)) for i in todo]
    grand = sum(q * i.unit_cost for i, q in plan)
    fin = ctx.ask("finance", f"Budget check for Operations: ${grand:,.0f} for restocking {len(plan)} SKUs", skill="budget_check")
    over = not fin.data.get("within_budget", True)
    out = []
    for item, qty in plan:
        total = round(qty * item.unit_cost, 2)
        status, _ = ctx.propose(
            "create_purchase_order",
            {"sku": item.sku, "qty": qty, "unit_cost": item.unit_cost, "total": total, "supplier": item.supplier, "over_budget": over},
            f"Order {qty} x {item.name} from {item.supplier} for {money(total)}",
        )
        out.append(f"- {item.name}: {status}")
    return AgentReply(f"Finance says: {fin.text}\n" + "\n".join(out), {"count": len(plan)})


class OperationsAgent(Agent):
    name = "operations"
    title = "Operations Agent"
    description = "Inventory, supplier orders and fulfilment (budget-checked via Finance)."
    keywords = ("inventory", "stock", "supplier", "suppliers", "purchase", "reorder", "restock", "operations", "logistics", "warehouse", "supply", "order", "orders")
    skills = [
        Skill("overview", "Inventory and purchase-order status", ("overview", "status", "summary"), overview),
        Skill("inventory_status", "List all inventory levels", ("levels", "list", "show", "all stock"), inventory_status),
        Skill("reorder", "Reorder low-stock items (asks finance for budget)", ("reorder", "restock", "order", "purchase", "replenish", "low"), reorder),
    ]
