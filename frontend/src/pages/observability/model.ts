import type { DataStatus, Point, SpanView, TimeWindow } from "../../services/observability";

export const statusLabel: Record<DataStatus, string> = { available: "Available", no_data: "No data", partial: "Partial data", unavailable: "Unavailable" };
export function label(key: string): string { return key.replace(/_/g, " ").replace(/^./, (s) => s.toUpperCase()); }
export function number(value: number | null | undefined, digits = 2): string {
  return typeof value === "number" && Number.isFinite(value) ? value.toLocaleString(undefined, { maximumFractionDigits: digits }) : "—";
}
export function date(value: string): string { const parsed = new Date(value); return Number.isNaN(parsed.getTime()) ? "—" : parsed.toLocaleString(); }
export function metricText(value: number | null | undefined, status: DataStatus, suffix = ""): string {
  if (status === "no_data" || status === "unavailable" || value == null || !Number.isFinite(value)) return "—";
  return `${number(value)}${suffix}`;
}

// Never connect a missing sample or a gap greater than the reported interval.
export function chartSegments(points: Point[], window: TimeWindow, step: number) {
  const start = Date.parse(window.start), end = Date.parse(window.end);
  const rows = points.map(p => ({ t: Date.parse(p.timestamp), value: p.value }))
    .filter(p => Number.isFinite(p.t) && p.t >= start && p.t <= end).sort((a,b) => a.t-b.t);
  const segments: {t: number; value: number}[][] = [];
  let current: {t: number; value: number}[] = [];
  const flush = () => { if (current.length) segments.push(current); current = []; };
  for (const p of rows) {
    if (p.value == null || !Number.isFinite(p.value)) { flush(); continue; }
    if (current.length && p.t - current[current.length-1].t > step * 1000 * 1.1) flush();
    current.push({t: p.t, value: p.value});
  }
  flush();
  return segments;
}

// Date.parse truncates sub-millisecond fractions. Preserve the extra precision
// supplied by OTLP timestamps (limited by JS floating point at epoch scale).
export function timestampMs(value: string): number {
  const base = Date.parse(value);
  const fraction = /\.(\d+)(?:Z|[+-]\d{2}:?\d{2})$/i.exec(value)?.[1];
  return fraction && fraction.length > 3 ? base + Number(`0.${fraction.slice(3)}`) : base;
}

export interface SpanRow { span: SpanView; depth: number; hasChildren: boolean; detached: boolean }
// Handles unsorted spans, orphan parents, duplicate IDs, cycles and deep trees.
export function spanRows(spans: SpanView[], collapsed: ReadonlySet<string>): SpanRow[] {
  const byId = new Map<string, SpanView>();
  for (const span of spans) if (!byId.has(span.span_id)) byId.set(span.span_id, span);
  const ordered = [...byId.values()].sort((a,b) => timestampMs(a.start_time)-timestampMs(b.start_time));
  const children = new Map<string, SpanView[]>();
  const roots: SpanView[] = [];
  for (const s of ordered) {
    if (!s.parent_span_id || !byId.has(s.parent_span_id) || s.parent_span_id === s.span_id) roots.push(s);
    else { const list = children.get(s.parent_span_id) ?? []; list.push(s); children.set(s.parent_span_id, list); }
  }
  const visited = new Set<string>(), result: SpanRow[] = [];
  function walk(root: SpanView, detached: boolean) {
    const stack = [{ span: root, depth: 0, hidden: false }];
    while (stack.length) {
      const {span, depth, hidden} = stack.pop()!;
      if (visited.has(span.span_id)) continue;
      visited.add(span.span_id);
      const kids = children.get(span.span_id) ?? [];
      if (!hidden) result.push({span, depth, hasChildren: kids.length > 0, detached});
      for (let i = kids.length-1; i >= 0; i--) stack.push({span: kids[i], depth: depth+1, hidden: hidden || collapsed.has(span.span_id)});
    }
  }
  roots.forEach(s => walk(s, Boolean(s.parent_span_id)));
  // A pure parent cycle has no root; retain its data without recursion.
  ordered.forEach(s => { if (!visited.has(s.span_id)) walk(s, true); });
  return result;
}
export function spanBounds(spans: SpanView[]) {
  let start = Infinity, end = -Infinity;
  for (const s of spans) { const t = timestampMs(s.start_time); if (Number.isFinite(t) && Number.isFinite(s.duration_ms) && s.duration_ms >= 0) { start = Math.min(start, t); end = Math.max(end, t + s.duration_ms); } }
  return Number.isFinite(start) ? {start, duration: Math.max(end-start, 0)} : {start: 0, duration: 0};
}
