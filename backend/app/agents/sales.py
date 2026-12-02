from datetime import date, timedelta

from sqlalchemy import select

from ..models import Deal
from .base import Agent, Skill
from .context import AgentContext
from .types import AgentReply
from .util import match_name, money, percent_from

OPEN = ("lead", "qualified", "proposal", "negotiation")


def overview(ctx: AgentContext, _: str) -> AgentReply:
    deals = ctx.session.scalars(select(Deal)).all()
    open_deals = [d for d in deals if d.stage in OPEN]
    won = [d for d in deals if d.stage == "won"]
    stale = [d for d in open_deals if d.last_activity < date.today() - timedelta(days=14)]
    lines = [
        f"- Open pipeline: **{money(sum(d.value for d in open_deals))}** across {len(open_deals)} deals, weighted forecast **{money(sum(d.value * d.probability for d in open_deals))}**",
        f"- Closed-won: {money(sum(d.value for d in won))} ({len(won)} deals)",
        f"- Stale deals (no activity 14d+): {len(stale)}" + (" ⚠️" if stale else ""),
    ]
    for stage in OPEN:
        ds = [d for d in open_deals if d.stage == stage]
        if ds:
            lines.append(f"  - {stage}: {len(ds)} · {money(sum(d.value for d in ds))}")
    return AgentReply("\n".join(lines), {"pipeline": sum(d.value for d in open_deals), "stale": len(stale)})


def stale_deals(ctx: AgentContext, _: str) -> AgentReply:
    cutoff = date.today() - timedelta(days=14)
    rows = [d for d in ctx.session.scalars(select(Deal).order_by(Deal.last_activity)).all() if d.stage in OPEN and d.last_activity < cutoff]
    if not rows:
        return AgentReply("No stale deals - every open deal has recent activity.")
    out = []
    for d in rows:
        days = (date.today() - d.last_activity).days
        status, _ = ctx.propose("send_followup", {"deal_id": d.id}, f"Follow up with {d.company} ({d.stage}, {money(d.value)}, quiet {days}d)")
        out.append(f"- {d.company}: {status}")
    return AgentReply("Stale deals re-engaged:\n" + "\n".join(out), {"count": len(rows)})


def offer_discount(ctx: AgentContext, text: str) -> AgentReply:
    s = ctx.session
    deals = s.scalars(select(Deal).where(Deal.stage.in_(OPEN))).all()
    company = match_name(text, [d.company for d in deals])
    pct = percent_from(text)
    if not company or pct is None:
        listing = ", ".join(d.company for d in deals)
        return AgentReply(f"Need a company and a percentage, e.g. 'give Acme Corp a 10% discount'. Open deals: {listing}")
    deal = next(d for d in deals if d.company == company)
    credit = ctx.ask("finance", f"Credit check for customer {company}", skill="customer_credit")
    status, _ = ctx.propose(
        "apply_discount", {"deal_id": deal.id, "pct": pct, "overdue": credit.data.get("overdue", 0)},
        f"Give {company} a {pct:g}% discount on {money(deal.value)} deal",
    )
    return AgentReply(f"Finance says: {credit.text}\n{status}", {"deal_id": deal.id})


class SalesAgent(Agent):
    name = "sales"
    title = "Sales Agent"
    description = "Pipeline health, forecasting, deal follow-ups and discount requests."
    keywords = ("deal", "deals", "pipeline", "lead", "leads", "discount", "customer", "customers", "sales", "prospect", "prospects", "forecast", "quote", "follow-up", "followup", "stale")
    skills = [
        Skill("overview", "Pipeline and forecast summary", ("overview", "status", "summary", "pipeline", "forecast"), overview),
        Skill("stale_deals", "Follow up on deals with no recent activity", ("stale", "follow-up", "followup", "follow up", "stuck", "inactive", "chase", "engage", "re-engage"), stale_deals),
        Skill("offer_discount", "Apply a customer discount (checks finance credit first)", ("discount", "discounts", "price", "reduce"), offer_discount),
    ]
