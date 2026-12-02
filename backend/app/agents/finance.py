from datetime import date, timedelta

from sqlalchemy import select

from ..models import Budget, Deal, Invoice, utcnow
from .base import Agent, Skill
from .context import AgentContext
from .types import AgentReply
from .util import amount_from, id_from, match_name, money


def overview(ctx: AgentContext, _: str) -> AgentReply:
    s, today = ctx.session, date.today()
    invs = s.scalars(select(Invoice).where(Invoice.status == "open")).all()
    ar = [i for i in invs if i.kind == "receivable"]
    ap = [i for i in invs if i.kind == "payable"]
    overdue = [i for i in ar if i.due_date < today]
    due_soon = [i for i in ap if i.due_date <= today + timedelta(days=7)]
    lines = [
        f"- Receivables open: **{money(sum(i.amount for i in ar))}** ({len(ar)} invoices), overdue **{money(sum(i.amount for i in overdue))}** ({len(overdue)})",
        f"- Payables open: **{money(sum(i.amount for i in ap))}** ({len(ap)} invoices), due within 7 days {money(sum(i.amount for i in due_soon))}",
    ]
    for b in s.scalars(select(Budget).order_by(Budget.department)):
        pct = 100 * b.spent / b.monthly_limit if b.monthly_limit else 0
        flag = " ⚠️" if pct >= 90 else ""
        lines.append(f"- Budget {b.department}: {money(b.spent)} / {money(b.monthly_limit)} ({pct:.0f}%){flag}")
    return AgentReply("\n".join(lines), {"ar_open": sum(i.amount for i in ar), "ar_overdue": sum(i.amount for i in overdue)})


def overdue_invoices(ctx: AgentContext, _: str) -> AgentReply:
    today = date.today()
    rows = ctx.session.scalars(
        select(Invoice).where(Invoice.kind == "receivable", Invoice.status == "open", Invoice.due_date < today).order_by(Invoice.due_date)
    ).all()
    if not rows:
        return AgentReply("No overdue receivables. 🎉")
    out = []
    for inv in rows:
        days = (today - inv.due_date).days
        if inv.last_reminder_at and (utcnow() - inv.last_reminder_at).days < 3:
            out.append(f"- {inv.party} #{inv.id} {money(inv.amount)} ({days}d late): reminder already sent recently, skipped")
            continue
        status, _ = ctx.propose(
            "send_payment_reminder", {"invoice_id": inv.id},
            f"Send payment reminder to {inv.party} for {money(inv.amount)} ({days}d overdue)",
        )
        out.append(f"- {inv.party} #{inv.id} {money(inv.amount)} ({days}d late): {status}")
        if days >= 14:
            ctx.remember(f"{inv.party} paid invoice #{inv.id} {days} days late - treat as a collections risk", "fact", 2)
    return AgentReply("Overdue receivables:\n" + "\n".join(out), {"count": len(rows)})


def pay_invoice(ctx: AgentContext, text: str) -> AgentReply:
    s = ctx.session
    payables = s.scalars(select(Invoice).where(Invoice.kind == "payable", Invoice.status == "open").order_by(Invoice.due_date)).all()
    inv = None
    if (n := id_from(text)) is not None:
        inv = next((i for i in payables if i.id == n), None)
    elif (party := match_name(text, [i.party for i in payables])):
        inv = next(i for i in payables if i.party == party)
    if inv is None:
        listing = "\n".join(f"- #{i.id} {i.party} {money(i.amount)} due {i.due_date}" for i in payables) or "none"
        return AgentReply(f"Tell me which payable to settle (e.g. 'pay invoice #3'). Open payables:\n{listing}")
    status, _ = ctx.propose(
        "pay_invoice", {"invoice_id": inv.id, "amount": inv.amount},
        f"Pay {inv.party} {money(inv.amount)} (invoice #{inv.id}, due {inv.due_date})",
    )
    return AgentReply(status, {"invoice_id": inv.id})


def budget_check(ctx: AgentContext, text: str) -> AgentReply:
    budgets = ctx.session.scalars(select(Budget)).all()
    dept = match_name(text, [b.department for b in budgets]) or "Operations"
    b = next(x for x in budgets if x.department == dept)
    headroom = b.monthly_limit - b.spent
    amount = amount_from(text) or 0.0
    ok = amount <= headroom
    verdict = "within budget ✅" if ok else "OVER budget ❌"
    return AgentReply(
        f"{dept}: requested {money(amount)} vs headroom {money(headroom)} → {verdict}",
        {"within_budget": ok, "headroom": headroom, "department": dept, "amount": amount},
    )


def customer_credit(ctx: AgentContext, text: str) -> AgentReply:
    s, today = ctx.session, date.today()
    names = list({i.party for i in s.scalars(select(Invoice)).all()} | {d.company for d in s.scalars(select(Deal)).all()})
    who = match_name(text, names)
    if not who:
        return AgentReply("Which customer? I could not identify one.", {"outstanding": 0, "overdue": 0})
    open_ar = s.scalars(select(Invoice).where(Invoice.party == who, Invoice.kind == "receivable", Invoice.status == "open")).all()
    overdue = sum(i.amount for i in open_ar if i.due_date < today)
    notes = [m.content for m in ctx.recall(who, k=2)]
    txt = f"{who}: outstanding {money(sum(i.amount for i in open_ar))}, overdue {money(overdue)}"
    if notes:
        txt += " · Memory: " + "; ".join(notes)
    return AgentReply(txt, {"customer": who, "outstanding": sum(i.amount for i in open_ar), "overdue": overdue})


class FinanceAgent(Agent):
    name = "finance"
    title = "Finance Agent"
    description = "Cash position, invoices, collections, payments and budget control."
    keywords = ("invoice", "invoices", "payment", "payments", "pay", "cash", "budget", "budgets", "expense", "expenses",
                "payable", "payables", "receivable", "receivables", "overdue", "finance", "financial", "collections", "credit", "reminder", "reminders")
    skills = [
        Skill("overview", "Cash, AR/AP and budget status", ("overview", "status", "summary", "cash", "position"), overview),
        Skill("overdue_invoices", "Chase overdue receivables with reminders", ("overdue", "late", "collect", "collections", "chase", "reminder", "reminders"), overdue_invoices),
        Skill("pay_invoice", "Pay a vendor invoice (large payments need approval)", ("pay", "payment", "settle", "paying", "vendor", "pay invoice"), pay_invoice),
        Skill("budget_check", "Check department budget headroom for a spend", ("budget", "headroom", "afford", "spend"), budget_check),
        Skill("customer_credit", "Customer receivable exposure / credit check", ("credit", "exposure", "outstanding"), customer_credit),
    ]
