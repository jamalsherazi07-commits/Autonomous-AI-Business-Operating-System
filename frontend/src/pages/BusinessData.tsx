import { useState } from "react";
import { money, useApi } from "../api";

type Biz = {
  invoices: { id: number; party: string; kind: string; amount: number; due_date: string; status: string; description: string; reminders_sent: number }[];
  deals: { id: number; company: string; contact: string; value: number; stage: string; probability: number; last_activity: string; discount_pct: number }[];
  employees: { id: number; name: string; role: string; department: string; salary: number; status: string }[];
  leave_requests: { id: number; employee_name: string; days: number; reason: string; status: string }[];
  inventory: { id: number; sku: string; name: string; qty: number; reorder_level: number; unit_cost: number; supplier: string }[];
  purchase_orders: { id: number; sku: string; qty: number; total: number; supplier: string; status: string }[];
};

const TABS = [
  ["invoices", "Finance · Invoices"],
  ["deals", "Sales · Pipeline"],
  ["hr", "HR · People & Leave"],
  ["ops", "Operations · Inventory & POs"],
] as const;
type Tab = (typeof TABS)[number][0];

export default function BusinessData() {
  const { data } = useApi<Biz>("/business");
  const [tab, setTab] = useState<Tab>("invoices");

  return (
    <>
      <h1>Live Operations Data</h1>
      <p className="muted">Underlying business records updated automatically when agents act or when you approve gated actions.</p>
      <div className="tabs">
        {TABS.map(([id, label]) => (
          <button key={id} className={`tab ${tab === id ? "active" : ""}`} onClick={() => setTab(id)}>{label}</button>
        ))}
      </div>

      {tab === "invoices" && (
        <div className="card table-wrap">
          <table className="data-table">
            <thead>
              <tr><th>#</th><th>Party</th><th>Type</th><th>Amount</th><th>Due</th><th>Status</th><th>Reminders</th><th>Note</th></tr>
            </thead>
            <tbody>
              {data?.invoices.map((i) => (
                <tr key={i.id}>
                  <td>#{i.id}</td><td><b>{i.party}</b></td><td><span className="chip">{i.kind}</span></td>
                  <td>{money(i.amount)}</td><td>{i.due_date}</td>
                  <td><span className={`status ${i.status === "paid" ? "completed" : "pending"}`}>{i.status}</span></td>
                  <td>{i.reminders_sent}</td><td className="muted">{i.description}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {tab === "deals" && (
        <div className="card table-wrap">
          <table className="data-table">
            <thead>
              <tr><th>Company</th><th>Contact</th><th>Value</th><th>Stage</th><th>Prob.</th><th>Discount</th><th>Last Activity</th></tr>
            </thead>
            <tbody>
              {data?.deals.map((d) => (
                <tr key={d.id}>
                  <td><b>{d.company}</b></td><td className="muted">{d.contact}</td><td>{money(d.value)}</td>
                  <td><span className={`status ${d.stage === "won" ? "completed" : "running"}`}>{d.stage}</span></td>
                  <td>{Math.round(d.probability * 100)}%</td>
                  <td>{d.discount_pct ? `${d.discount_pct}%` : "—"}</td>
                  <td>{d.last_activity}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {tab === "hr" && (
        <>
          <div className="card table-wrap">
            <h2>Employees & Candidates</h2>
            <table className="data-table">
              <thead><tr><th>Name</th><th>Role</th><th>Department</th><th>Salary</th><th>Status</th></tr></thead>
              <tbody>
                {data?.employees.map((e) => (
                  <tr key={e.id}>
                    <td><b>{e.name}</b></td><td>{e.role}</td><td>{e.department}</td>
                    <td>{money(e.salary)}/yr</td>
                    <td><span className={`status ${e.status === "active" ? "completed" : e.status === "offered" ? "running" : "awaiting_approval"}`}>{e.status}</span></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <div className="card table-wrap">
            <h2>Leave Requests</h2>
            <table className="data-table">
              <thead><tr><th>Employee</th><th>Days</th><th>Reason</th><th>Status</th></tr></thead>
              <tbody>
                {data?.leave_requests.map((l) => (
                  <tr key={l.id}>
                    <td><b>{l.employee_name}</b></td><td>{l.days}d</td><td className="muted">{l.reason}</td>
                    <td><span className={`status ${l.status === "approved" ? "completed" : "awaiting_approval"}`}>{l.status}</span></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      )}

      {tab === "ops" && (
        <>
          <div className="card table-wrap">
            <h2>Inventory</h2>
            <table className="data-table">
              <thead><tr><th>SKU</th><th>Item</th><th>Qty</th><th>Reorder Level</th><th>Unit Cost</th><th>Supplier</th></tr></thead>
              <tbody>
                {data?.inventory.map((it) => {
                  const low = it.qty <= it.reorder_level;
                  return (
                    <tr key={it.id}>
                      <td><code>{it.sku}</code></td><td><b>{it.name}</b></td>
                      <td className={low ? "warn" : ""}><b>{it.qty}</b> {low && "⚠️"}</td>
                      <td>{it.reorder_level}</td><td>${it.unit_cost.toFixed(2)}</td><td className="muted">{it.supplier}</td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
          <div className="card table-wrap">
            <h2>Purchase Orders</h2>
            {!data?.purchase_orders.length ? (
              <p className="muted small">No purchase orders placed yet. Ask the Operations Agent to “Reorder low stock inventory”.</p>
            ) : (
              <table className="data-table">
                <thead><tr><th>PO #</th><th>SKU</th><th>Qty</th><th>Total</th><th>Supplier</th><th>Status</th></tr></thead>
                <tbody>
                  {data.purchase_orders.map((po) => (
                    <tr key={po.id}>
                      <td>#{po.id}</td><td><code>{po.sku}</code></td><td>{po.qty}</td>
                      <td>{money(po.total)}</td><td>{po.supplier}</td>
                      <td><span className="status completed">{po.status}</span></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
          </div>
        </>
      )}
    </>
  );
}
