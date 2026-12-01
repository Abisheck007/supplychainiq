import { useEffect, useState } from "react";

export interface Resource<T> { data: T | null; loading: boolean; refreshing: boolean; error: string | null; updatedAt: string | null }
interface State<T> extends Resource<T> { key: string }
function initial<T>(key: string): State<T> { return {key, data: null, loading: true, refreshing: false, error: null, updatedAt: null}; }
function message(error: unknown): string {
  // Do not echo raw upstream bodies or headers into the UI.
  const status = typeof error === "object" && error !== null && "status" in error ? error.status : undefined;
  const text = error instanceof Error ? error.message : "";
  if (status === 401 || /\b401\b|not authenticated|unauthorized|invalid token|expired token/i.test(text)) return "Authentication required. Sign in again and retry.";
  if (status === 403 || /\b403\b|forbidden|permission required/i.test(text)) return "Deployment operator permission is required.";
  if (status === 404 || /\b404\b|trace not found/i.test(text)) return "The requested resource was not found or is no longer retained.";
  if (status === 503 || /\b503\b|unavailable|not configured|disabled/i.test(text)) return "Observability is unavailable. Check deployment access and telemetry services.";
  return "Unable to load telemetry. Retry or check the backend connection.";
}

// Each panel owns its request. No overlapping poll requests; cancel on unmount
// or filter change. Ignore stale results even if apiRequest ignores AbortSignal.
export function useTelemetry<T>(key: string, fetcher: (signal: AbortSignal) => Promise<T>, refresh: number, pollMs = 0): Resource<T> {
  const [state, setState] = useState<State<T>>(() => initial(key));
  useEffect(() => {
    let disposed = false;
    let timer: ReturnType<typeof setTimeout> | undefined;
    let controller: AbortController | undefined;
    function schedule() { if (!disposed && pollMs > 0) timer = setTimeout(() => { if (document.visibilityState === "hidden") schedule(); else void run(); }, pollMs); }
    async function run() {
      controller = new AbortController();
      const signal = controller.signal;
      setState(old => old.key === key ? {...old, loading: old.data === null, refreshing: old.data !== null, error: null} : initial(key));
      try {
        const data = await fetcher(signal);
        if (!disposed && !signal.aborted) setState({key, data, loading: false, refreshing: false, error: null, updatedAt: new Date().toISOString()});
      } catch (error) {
        if (!disposed && !signal.aborted) setState({key, data: null, loading: false, refreshing: false, error: message(error), updatedAt: null});
      } finally { schedule(); }
    }
    void run();
    return () => { disposed = true; controller?.abort(); if (timer !== undefined) clearTimeout(timer); };
  }, [key, fetcher, refresh, pollMs]);
  return state.key === key ? state : initial(key);
}
