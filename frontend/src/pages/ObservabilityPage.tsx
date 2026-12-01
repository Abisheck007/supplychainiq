import { useCallback, useMemo, useState } from "react";
import {
  getObservabilityOverview, getObservabilityTrends, getObservabilityMetrics,
  getObservabilityTraces, getObservabilityTrace, getObservabilityHealth,
  type Period, type DataStatus, type MetricGroup, type Trends, type TraceDetail,
  type SpanView,
} from "../services/observability";
import { useTelemetry, type Resource } from "./observability/useTelemetry";
import { chartSegments, date, label, metricText, number, spanBounds, spanRows, statusLabel, timestampMs } from "./observability/model";
import "./observability.css";

const PERIODS: { value: Period; text: string }[] = [
  { value: "15m", text: "Last 15 minutes" }, { value: "1h", text: "Last hour" },
  { value: "6h", text: "Last 6 hours" }, { value: "24h", text: "Last 24 hours" },
  { value: "7d", text: "Last 7 days" },
];
const GROUPS: { value: MetricGroup; text: string }[] = [
  { value: "workflows", text: "Workflows" }, { value: "agents", text: "Agents" },
  { value: "tools", text: "Tools" }, { value: "llm", text: "LLMs" },
  { value: "guardrails", text: "Guardrails" }, { value: "evaluations", text: "Evaluations" }, { value: "cost", text: "Cost telemetry" },
];
const TABS = ["Overview", "Traces", "Metrics", "Health"] as const;
type Tab = typeof TABS[number];
interface PanelProps { period: Period; refresh: number; pollMs: number }

const METRICS: {key: string; title: string; suffix?: string; description: string}[] = [
  {key:"workflow_executions", title:"Workflow executions", description:"Estimated executions in period"},
  {key:"workflow_success_rate_pct", title:"Workflow success rate", suffix:"%", description:"Successes / executions"},
  {key:"workflow_p95_duration_ms", title:"P95 workflow latency", suffix:" ms", description:"95th percentile duration"},
  {key:"agent_executions", title:"Agent executions", description:"Recorded agent activity"},
  {key:"tool_executions", title:"Tool executions", description:"Recorded tool activity"},
  {key:"llm_calls", title:"LLM calls", description:"Recorded model requests"},
  {key:"workflow_successes", title:"Workflow successes", description:"Successful executions"},
  {key:"workflow_failures", title:"Workflow failures", description:"Failed executions"},
  {key:"workflow_avg_duration_ms", title:"Average workflow latency", suffix:" ms", description:"Mean recorded duration"},
  {key:"tool_p95_duration_ms", title:"P95 tool latency", suffix:" ms", description:"95th percentile duration"},
  {key:"guardrail_checks", title:"Guardrail checks", description:"Recorded validations"},
  {key:"guardrail_blocks", title:"Guardrail blocks", description:"Blocked operations"},
  {key:"guardrail_escalations", title:"Guardrail escalations", description:"Escalated decisions"},
  {key:"evaluation_executions", title:"Evaluations", description:"Recorded evaluation runs"},
  {key:"cost_usd", title:"Recorded cost", suffix:" USD", description:"Telemetry estimate, not billing ledger"},
  {key:"cost_events", title:"Cost events", description:"Recorded cost events"},
];

function Status({ status }: { status: DataStatus | "reachable" | "degraded" | "error" | "ok" | "unset" }) {
  return <span className={`obs-status obs-status-${status}`}>{status in statusLabel ? statusLabel[status as DataStatus] : label(status)}</span>;
}
function Empty({ title, text }: { title: string; text: string }) {
  return <div className="obs-empty"><strong>{title}</strong><p>{text}</p></div>;
}
function ResourceState<T>({ resource, children }: { resource: Resource<T>; children: (data: T) => React.ReactNode }) {
  if (resource.loading) return <div className="obs-empty" role="status">Loading telemetry…</div>;
  if (resource.error) return <div className="obs-error" role="alert">{resource.error}</div>;
  if (!resource.data) return <Empty title="No response" text="Refresh to try again." />;
  return <div aria-busy={resource.refreshing}>{resource.refreshing && <div className="obs-updating" role="status">Refreshing previous results…</div>}{children(resource.data)}</div>;
}
function SectionHeading({ title, description, children }: { title: string; description?: string; children?: React.ReactNode }) {
  return <div className="obs-section-heading"><div><h2>{title}</h2>{description && <p>{description}</p>}</div>{children}</div>;
}
function TrendChart({ data }: { data: Trends }) {
  const series = Object.entries(data.series).map(([key, points]) => ({ key, status: data.series_status[key] ?? "no_data", segments: chartSegments(points, data.window, data.step_seconds) }));
  const visible = series.filter(s => s.status !== "unavailable" && s.status !== "no_data" && s.segments.length);
  const values = visible.flatMap(s => s.segments.flatMap(seg => seg.map(p => p.value)));
  if (!values.length) return <><Empty title="No usable time-series data" text="Metric samples will appear after instrumented operations are exported and scraped."/><div className="obs-legend">{series.map(s => <span key={s.key}>{label(s.key)} <Status status={s.status}/></span>)}</div></>;
  const width=760, height=252, left=58, right=20, top=18, bottom=40;
  const min=Math.min(0,...values), max=Math.max(1,...values), start=Date.parse(data.window.start), end=Date.parse(data.window.end);
  const x=(t:number)=>left+(t-start)/Math.max(1,end-start)*(width-left-right);
  const y=(v:number)=>top+(max-v)/(max-min)*(height-top-bottom);
  const colors=["#3263ef","#16896b","#c45353","#8b5bb7"];
  return <>
    <div className="obs-chart-scroll"><svg className="obs-chart" viewBox={`0 0 ${width} ${height}`} role="img" aria-label="Execution estimates by time interval">
      {[0,1,2,3,4].map(i=>{const v=min+(max-min)*i/4; return <g key={i}><line x1={left} x2={width-right} y1={y(v)} y2={y(v)} stroke="#e1e9f5"/><text x={left-9} y={y(v)+4} textAnchor="end">{number(v)}</text></g>})}
      {[0,1,2,3,4].map(i=>{const t=start+(end-start)*i/4; return <text key={i} x={x(t)} y={height-12} textAnchor={i===0?"start":i===4?"end":"middle"}>{new Date(t).toLocaleString(undefined,{month:"short",day:"numeric",hour:"2-digit",minute:"2-digit"})}</text>})}
      {visible.map(s=>{const color=colors[series.indexOf(s)%colors.length];return <g key={s.key}>{s.segments.map((seg,i)=><g key={i}><polyline points={seg.map(p=>`${x(p.t)},${y(p.value)}`).join(" ")} fill="none" stroke={color} strokeWidth="2.5"/>{seg.map((p,j)=><circle key={j} cx={x(p.t)} cy={y(p.value)} r="2.7" fill={color}><title>{`${label(s.key)}: ${number(p.value)} · ${date(new Date(p.t).toISOString())}`}</title></circle>)}</g>)}</g>})}
    </svg></div>
    <div className="obs-legend">{series.map((s,i)=><span key={s.key}><i style={{background:colors[i%colors.length]}}/>{label(s.key)} <Status status={s.status}/></span>)}</div>
    <details className="obs-data-details"><summary>View chart data</summary><div className="obs-table-wrap"><table className="obs-table"><thead><tr><th>Series</th><th>Time (local)</th><th>Value</th></tr></thead><tbody>{visible.flatMap(s=>s.segments.flatMap((seg,i)=>seg.map((p,j)=><tr key={`${s.key}-${i}-${j}`}><td>{label(s.key)}</td><td>{date(new Date(p.t).toISOString())}</td><td>{number(p.value)}</td></tr>)))}</tbody></table></div></details>
  </>;
}
function OverviewPanel({ period, refresh, pollMs }: PanelProps) {
  const fetchOverview=useCallback((signal:AbortSignal)=>getObservabilityOverview(period,signal),[period]);
  const fetchTrends=useCallback((signal:AbortSignal)=>getObservabilityTrends(period,signal),[period]);
  const overview=useTelemetry(`overview:${period}`,fetchOverview,refresh,pollMs);
  // Trends are expensive: refresh on explicit action/range change, not every poll.
  const trends=useTelemetry(`trends:${period}`,fetchTrends,refresh);
  return <>
    <section className="obs-card"><SectionHeading title="Execution overview" description="Deployment-wide telemetry for the selected period."/>
      <ResourceState resource={overview}>{data=><>
        <div className="obs-meta"><Status status={data.status}/><span>Window ends {date(data.window.end)}</span></div>
        {data.status!=="available" && <p className="obs-notice">Some telemetry is missing or unavailable. A dash means no usable value, not zero.</p>}
        <div className="obs-stats">{METRICS.map(m=>{const v=data.metrics[m.key];const status=v?.status??"no_data";return <article className="obs-stat" key={m.key}><span>{m.title}</span><strong>{metricText(v?.value,status,m.suffix)}</strong><div className="obs-stat-foot"><small>{m.description}</small><Status status={status}/></div></article>})}</div>
        <p className="obs-note">Counter increases are monitoring estimates, not exact business transaction totals.</p>
      </>}</ResourceState>
    </section>
    <section className="obs-card"><SectionHeading title="Workflow and model trends" description="Counter increases per returned sampling interval."/>
      <ResourceState resource={trends}>{data=><><div className="obs-meta"><Status status={data.status}/><span>{number(data.step_seconds/60)} min interval · ends {date(data.window.end)}</span></div><TrendChart data={data}/></>}</ResourceState>
    </section>
  </>;
}
function MetricsPanel({ period, refresh }: PanelProps) {
  const [group,setGroup]=useState<MetricGroup>("workflows");
  const fetcher=useCallback((signal:AbortSignal)=>getObservabilityMetrics(group,period,signal),[group,period]);
  const resource=useTelemetry(`${group}:${period}`,fetcher,refresh);
  return <section className="obs-card"><SectionHeading title="Metric breakdowns" description="Top observed series by group; not a complete resource inventory."/>
    <div className="obs-tabs obs-subtabs">{GROUPS.map(g=><button type="button" key={g.value} aria-pressed={group===g.value} className={group===g.value?"active":""} onClick={()=>setGroup(g.value)}>{g.text}</button>)}</div>
    <ResourceState resource={resource}>{data=><><div className="obs-meta"><Status status={data.status}/><span>Window ends {date(data.window.end)}</span></div>
      {Object.entries(data.series).length===0 && <Empty title="No metric series" text="No breakdown was returned for this selection."/>}
      {Object.entries(data.series).map(([name,rows])=>{const status=data.series_status[name]??"no_data";return <div className="obs-breakdown" key={name}><SectionHeading title={label(name)}><Status status={status}/></SectionHeading>{rows.length===0 || status==="unavailable" || status==="no_data"?<Empty title={statusLabel[status]} text="No usable samples for this series and time range."/>:<div className="obs-table-wrap"><table className="obs-table"><thead><tr><th>Dimensions</th><th>{name==="amount_usd"?"Amount (USD)":"Estimated count"}</th></tr></thead><tbody>{[...rows].sort((a,b)=>b.value-a.value).map((r,i)=><tr key={i}><td>{Object.entries(r.labels).length?Object.entries(r.labels).map(([k,v])=><div className="obs-dimension" key={k}><span>{label(k)}:</span> {v}</div>):"All dimensions"}</td><td>{number(r.value)}</td></tr>)}</tbody></table></div>}</div>})}
    </>}</ResourceState></section>;
}
function Waterfall({ detail }: { detail: TraceDetail }) {
  const [collapsed,setCollapsed]=useState<Set<string>>(()=>new Set());
  const [selected,setSelected]=useState<string|null>(null);
  const [visibleCount,setVisibleCount]=useState(100);
  const rows=useMemo(()=>spanRows(detail.spans,collapsed),[detail.spans,collapsed]);
  const bounds=useMemo(()=>spanBounds(detail.spans),[detail.spans]);
  const selectedSpan=detail.spans.find(s=>s.span_id===selected);
  const toggle=(id:string)=>setCollapsed(old=>{const next=new Set(old);if(next.has(id))next.delete(id);else next.add(id);return next});
  function geometry(s:SpanView) { const total=Math.max(bounds.duration,0.001);const offset=timestampMs(s.start_time)-bounds.start;const start=Math.max(0,Math.min(100,offset/total*100));const width=Math.max(0,Math.min(100-start,s.duration_ms/total*100));return Number.isFinite(start)&&Number.isFinite(width)?{left:`${start}%`,width:`${width}%`}:null; }
  return <>
    <div className="obs-meta"><span className={`obs-status obs-status-${detail.has_error?"error":"ok"}`}>{detail.has_error?"Error":"No reported error"}</span><span>{number(detail.duration_ms)} ms · {detail.span_count} spans</span></div>
    <p className="obs-trace-id">Trace ID: <code>{detail.trace_id}</code></p>
    <p className="obs-note">Timeline uses actual span timestamps, with sub-millisecond precision subject to JavaScript numeric limits. Very short spans have a minimum visible mark.</p>
    {rows.length===0?<Empty title="No span details" text="This trace contains no returned spans."/>:<div className="obs-table-wrap"><div className="obs-waterfall">
      <div className="obs-span-header"><span>Operation / service</span><div className="obs-axis">{[0,1,2,3,4].map(i=><span key={i}>{number(bounds.duration*i/4)} ms</span>)}</div><span>Duration</span></div>
      {rows.slice(0,visibleCount).map(({span,depth,hasChildren,detached})=>{const style=geometry(span);return <div className={`obs-span-row ${selected===span.span_id?"selected":""}`} key={span.span_id}>
        <div className="obs-span-name" style={{paddingLeft:Math.min(depth,10)*13+8}}>{hasChildren?<button type="button" className="obs-expand" aria-expanded={!collapsed.has(span.span_id)} aria-label={`${collapsed.has(span.span_id)?"Expand":"Collapse"} ${span.operation}`} onClick={()=>toggle(span.span_id)}>{collapsed.has(span.span_id)?"+":"−"}</button>:<span className="obs-expand-placeholder"/>}<button type="button" className="obs-span-select" onClick={()=>setSelected(span.span_id)}><strong title={span.operation}>{span.operation}</strong><small>{span.service}{detached?" · detached hierarchy":""}</small></button></div>
        <div className="obs-span-track">{style&&<button type="button" style={style} className={`obs-span-bar obs-span-${span.status}`} aria-label={`${span.operation}, ${number(span.duration_ms)} milliseconds`} title={`${span.operation} · ${number(span.duration_ms)} ms`} onClick={()=>setSelected(span.span_id)}/>}</div><span>{number(span.duration_ms)} ms</span>
      </div>})}
    </div></div>}
    {rows.length>visibleCount&&<button type="button" className="obs-button" onClick={()=>setVisibleCount(n=>n+100)}>Show more spans ({rows.length-visibleCount} remaining)</button>}
    {selectedSpan&&<div className="obs-span-detail"><SectionHeading title="Selected span"><button type="button" className="obs-button" onClick={()=>setSelected(null)}>Close</button></SectionHeading><dl>{[["Operation",selectedSpan.operation],["Service",selectedSpan.service],["Span ID",selectedSpan.span_id],["Parent span",selectedSpan.parent_span_id??"Root"],["Started",date(selectedSpan.start_time)],["Duration",`${number(selectedSpan.duration_ms)} ms`],["Status",selectedSpan.status==="unset"?"Unset (no explicit status)":label(selectedSpan.status)]].map(([k,v])=><div key={k}><dt>{k}</dt><dd>{v}</dd></div>)}</dl></div>}
  </>;
}
function TraceDetails({ traceId, refresh }: { traceId: string; refresh: number }) {
  const fetcher=useCallback((signal:AbortSignal)=>getObservabilityTrace(traceId,signal),[traceId]);
  const resource=useTelemetry(traceId,fetcher,refresh);
  return <ResourceState resource={resource}>{detail=><Waterfall key={detail.trace_id} detail={detail}/>}</ResourceState>;
}
function TracesPanel({period,refresh}:PanelProps) {
  const [limit,setLimit]=useState(25);
  const [draft,setDraft]=useState("");
  const [operation,setOperation]=useState("");
  const [search,setSearch]=useState("");
  const [hideMonitoring,setHideMonitoring]=useState(false);
  const [selected,setSelected]=useState<string|null>(null);
  const fetcher=useCallback((signal:AbortSignal)=>getObservabilityTraces(period,limit,operation,signal),[period,limit,operation]);
  const resource=useTelemetry(`${period}:${limit}:${operation}`,fetcher,refresh);
  const filtered=useMemo(()=>{const q=search.trim().toLowerCase();return (resource.data?.traces??[]).filter(t=>(!hideMonitoring||!t.operation.includes("/observability/"))&&(!q||[t.operation,t.service,t.trace_id].some(v=>v.toLowerCase().includes(q))))},[resource.data,search,hideMonitoring]);
  return <><section className="obs-card"><SectionHeading title="Distributed Trace Explorer" description="Search stored traces from the deployment backend."/>
    <form className="obs-controls" onSubmit={e=>{e.preventDefault();setSelected(null);setOperation(draft.trim());}}><label>Exact operation (server filter)<input value={draft} maxLength={200} onChange={e=>setDraft(e.target.value)} placeholder="e.g. POST /api/v1/auth/login"/></label><button className="obs-button" type="submit">Apply filter</button><button className="obs-button" type="button" onClick={()=>{setDraft("");setOperation("");setSelected(null);}}>Clear</button><label>Result limit<select value={limit} onChange={e=>{setLimit(Number(e.target.value));setSelected(null);}}>{[25,50,100].map(n=><option key={n}>{n}</option>)}</select></label></form>
    <div className="obs-controls"><label>Search loaded results<input type="search" value={search} onChange={e=>setSearch(e.target.value)} placeholder="Operation, service or trace ID"/></label><label className="obs-check"><input type="checkbox" checked={hideMonitoring} onChange={e=>setHideMonitoring(e.target.checked)}/> Hide observability API requests</label></div>
    <ResourceState resource={resource}>{data=><><div className="obs-meta"><span>{filtered.length} displayed / {data.traces.length} returned · {data.window.period}</span>{data.limit_reached&&<span>Search limit reached; narrow your time range or operation.</span>}</div>{filtered.length===0?<Empty title="No matching traces" text="Try a wider time range or clear the filters."/>:<div className="obs-table-wrap"><table className="obs-table"><thead><tr><th>Operation / service</th><th>Started (local)</th><th>Duration</th><th>Spans</th><th>Status</th><th>Details</th></tr></thead><tbody>{filtered.map(t=><tr key={t.trace_id}><td><strong>{t.operation}</strong><small>{t.service}</small><small className="obs-mono">{t.trace_id}</small></td><td>{date(t.start_time)}</td><td>{number(t.duration_ms)} ms</td><td>{t.span_count}</td><td><span className={`obs-status obs-status-${t.has_error?"error":"ok"}`}>{t.has_error?"Error":"No reported error"}</span></td><td><button type="button" className="obs-button" aria-pressed={selected===t.trace_id} onClick={()=>setSelected(t.trace_id)}>Inspect</button></td></tr>)}</tbody></table></div>}</>}</ResourceState>
  </section>{selected&&<section className="obs-card"><SectionHeading title="Trace details"><button type="button" className="obs-button" onClick={()=>setSelected(null)}>Close trace</button></SectionHeading><TraceDetails key={selected} traceId={selected} refresh={refresh}/></section>}</>;
}
function HealthPanel({refresh,pollMs}:{refresh:number;pollMs:number}) {
  const fetcher=useCallback((signal:AbortSignal)=>getObservabilityHealth(signal),[]);
  const resource=useTelemetry("health",fetcher,refresh,pollMs);
  const descriptions:Record<string,string>={prometheus:"Metric query and storage endpoint",jaeger:"Distributed trace query endpoint",collector:"OpenTelemetry health endpoint"};
  return <section className="obs-card"><SectionHeading title="Infrastructure reachability" description="Connectivity checks, not a guarantee of telemetry completeness."/>
    <ResourceState resource={resource}>{data=><><div className="obs-meta"><Status status={data.status}/><span>Checked {date(data.checked_at)}</span></div><div className="obs-health-grid">{Object.entries(data.components).map(([key,component])=><article className="obs-stat" key={key}><span>{key==="collector"?"OpenTelemetry Collector":label(key)}</span><strong className="obs-health-value">{label(component.status)}</strong><small>{descriptions[key]??"Telemetry component"}</small><Status status={component.status}/></article>)}</div></>}</ResourceState>
  </section>;
}
export default function ObservabilityPage() {
  const [tab,setTab]=useState<Tab>("Overview");
  const [period,setPeriod]=useState<Period>("24h");
  const [refresh,setRefresh]=useState(0);
  const [auto,setAuto]=useState(false);
  const props={period,refresh,pollMs:auto?30000:0};
  return <main className="obs-page">
    <header className="obs-heading"><div><span className="obs-eyebrow">SYSTEM INTELLIGENCE &amp; MONITORING</span><h1>Observability</h1><p>Monitor workflow telemetry, distributed traces and infrastructure performance.</p></div><div className="obs-heading-actions"><label>Time range<select value={period} onChange={e=>setPeriod(e.target.value as Period)} disabled={tab==="Health"}>{PERIODS.map(p=><option key={p.value} value={p.value}>{p.text}</option>)}</select></label><button type="button" className="obs-button obs-refresh" onClick={()=>setRefresh(n=>n+1)}>↻ Refresh</button></div></header>
    <div className="obs-toolbar"><span className="obs-scope">Deployment-wide · Read only</span><label className="obs-check"><input type="checkbox" checked={auto} onChange={e=>setAuto(e.target.checked)}/> Auto-refresh overview &amp; health (30s)</label></div>
    <nav className="obs-tabs" aria-label="Observability sections">{TABS.map(t=><button type="button" key={t} aria-pressed={tab===t} className={tab===t?"active":""} onClick={()=>setTab(t)}>{t}</button>)}</nav>
    {tab==="Overview"&&<><OverviewPanel {...props}/><HealthPanel refresh={refresh} pollMs={props.pollMs}/></>}
    {tab==="Metrics"&&<MetricsPanel {...props}/>}
    {tab==="Traces"&&<TracesPanel key={period} {...props}/>}
    {tab==="Health"&&<HealthPanel refresh={refresh} pollMs={props.pollMs}/>}
  </main>;
}
