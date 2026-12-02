import { createContext, useContext, useEffect, useRef, useState } from "react";

export async function api<T = any>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`/api${path}`, {
    headers: { "Content-Type": "application/json" },
    ...init,
  });
  if (!res.ok) {
    let detail = res.statusText;
    try {
      detail = (await res.json()).detail ?? detail;
    } catch {}
    throw new Error(typeof detail === "string" ? detail : JSON.stringify(detail));
  }
  return res.status === 204 ? (undefined as T) : res.json();
}

export const post = <T = any>(path: string, body?: unknown) =>
  api<T>(path, { method: "POST", body: body === undefined ? undefined : JSON.stringify(body) });

/** A counter that increments whenever the backend emits a new event (Redis-backed bus, polled). */
const LiveCtx = createContext(0);
export const useLiveTick = () => useContext(LiveCtx);

export function LiveProvider({ children }: { children: React.ReactNode }) {
  const [tick, setTick] = useState(0);
  const since = useRef(0);
  useEffect(() => {
    let stop = false;
    let timer: ReturnType<typeof setTimeout> | undefined;
    const poll = async () => {
      try {
        const evs = await api<{ id: number }[]>(`/events?since=${since.current}`);
        if (evs.length) {
          since.current = Math.max(...evs.map((e) => e.id));
          setTick((t) => t + 1);
        }
      } catch {}
      if (!stop) timer = setTimeout(poll, 1500);
    };
    poll();
    return () => {
      stop = true;
      if (timer) clearTimeout(timer);
    };
  }, []);
  return <LiveCtx.Provider value={tick}>{children}</LiveCtx.Provider>;
}

/** Fetch + auto-refresh on every live event. Pass null to skip fetching. */
export function useApi<T>(path: string | null): { data: T | undefined; error?: string; reload: () => void } {
  const tick = useLiveTick();
  const [data, setData] = useState<T>();
  const [error, setError] = useState<string>();
  const [n, setN] = useState(0);
  useEffect(() => {
    if (!path) {
      setData(undefined);
      setError(undefined);
      return;
    }
    let cancelled = false;
    api<T>(path)
      .then((d) => {
        if (!cancelled) {
          setData(d);
          setError(undefined);
        }
      })
      .catch((e) => {
        if (!cancelled) setError(e.message);
      });
    return () => {
      cancelled = true;
    };
  }, [path, tick, n]);
  return { data, error, reload: () => setN((x) => x + 1) };
}

export const AGENT_COLORS: Record<string, string> = {
  finance: "#34d399",
  sales: "#fbbf24",
  hr: "#a78bfa",
  operations: "#fb923c",
  orchestrator: "#38bdf8",
};

export const ago = (iso?: string | null) => {
  if (!iso) return "never";
  const normalized = /[zZ]|[+-]\d{2}:\d{2}$/.test(iso) ? iso : `${iso}Z`;
  const s = Math.max(0, (Date.now() - new Date(normalized).getTime()) / 1000);
  if (s < 60) return `${Math.floor(s)}s ago`;
  if (s < 3600) return `${Math.floor(s / 60)}m ago`;
  if (s < 86400) return `${Math.floor(s / 3600)}h ago`;
  return `${Math.floor(s / 86400)}d ago`;
};

export const money = (n: number) => `$${Math.round(n).toLocaleString()}`;
