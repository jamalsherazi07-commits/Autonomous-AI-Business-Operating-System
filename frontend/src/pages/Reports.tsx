import { useState } from "react";
import Markdown from "react-markdown";
import { ago, post, useApi } from "../api";

type Rep = { id: number; title: string; body: string; created_at: string };

export default function Reports() {
  const { data, reload } = useApi<Rep[]>("/reports");
  const [sel, setSel] = useState<number | null>(null);
  const current = sel ?? data?.[0]?.id ?? null;
  const { data: full } = useApi<Rep>(current ? `/reports/${current}` : null);
  const [busy, setBusy] = useState(false);

  const generate = async () => {
    setBusy(true);
    try { const r = await post<Rep>("/reports"); setSel(r.id); reload(); } finally { setBusy(false); }
  };

  return (
    <>
      <h1>Automated Reports</h1>
      <div className="row-inline">
        <button className="primary" onClick={generate} disabled={busy}>{busy ? "Generating…" : "Generate report now"}</button>
        <span className="muted">Scheduled workflows also publish reports automatically.</span>
      </div>
      <div className="split">
        <div className="card list">
          {data?.map((r) => (
            <div key={r.id} className={`row ${current === r.id ? "sel" : ""}`} onClick={() => setSel(r.id)}>
              <span className="grow ellipsis">{r.title}</span>
              <span className="muted small">{ago(r.created_at)}</span>
            </div>
          ))}
          {data?.length === 0 && <span className="muted">No reports yet.</span>}
        </div>
        <div className="card detail report">
          {full && full.id === current ? <Markdown>{full.body}</Markdown> : <span className="muted">Select or generate a report.</span>}
        </div>
      </div>
    </>
  );
}
