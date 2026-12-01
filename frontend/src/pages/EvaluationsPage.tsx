import { useEffect, useState } from "react";
import { EVALUATION_TYPES, getEvaluationWorkspace, type EvaluationFilters, type EvaluationWorkspace } from "../services/evaluations";
import EvaluationOverview from "./evaluations/EvaluationOverview";
import EvaluationForm from "./evaluations/EvaluationForm";
import EvaluationDetail from "./evaluations/EvaluationDetail";
import { dateTime, errorMessage, gateLabel, scoreText, typeLabel } from "./evaluations/model";
import "./evaluations.css";

type Tab = "overview" | "run" | "history";
const DEFAULT_FILTERS:EvaluationFilters={days:30,evaluation_type:"",gate:"",page:1,page_size:10};
const TABS: Array<{value:Tab;label:string}>=[{value:"overview",label:"Overview"},{value:"run",label:"Run evaluation"},{value:"history",label:"History & feedback"}];
export default function EvaluationsPage(){
  const [tab,setTab]=useState<Tab>("overview");
  const [filters,setFilters]=useState<EvaluationFilters>(DEFAULT_FILTERS);
  const [version,setVersion]=useState(0);
  const [snapshot,setSnapshot]=useState<{key:string;data?:EvaluationWorkspace;error?:string}|null>(null);
  const [selected,setSelected]=useState<string|null>(null);
  const [notice,setNotice]=useState("");
  const key=JSON.stringify([filters,version]);
  const current=snapshot?.key===key?snapshot:null;
  const data=current?.data;
  useEffect(()=>{
    const controller=new AbortController();
    getEvaluationWorkspace(filters,controller.signal).then(value=>{
      if(!controller.signal.aborted)setSnapshot({key,data:value});
    }).catch(err=>{if(!controller.signal.aborted)setSnapshot({key,error:errorMessage(err)});});
    return ()=>controller.abort();
  },[filters,key]);
  const updateFilters=(patch:Partial<EvaluationFilters>)=>setFilters(old=>({...old,...patch,page:1}));
  function created(id:string){
    setSelected(id);setNotice("Evaluation saved. Its detail is shown below, even if current filters exclude it.");
    setFilters(old=>({...old,page:1}));setVersion(v=>v+1);setTab("history");
  }
  return <main className="sci-eval-page">
    <header className="sci-eval-header"><div><p className="sci-eval-eyebrow">AGENT INTELLIGENCE & QUALITY</p><h1>Evaluations</h1><p>Evaluate submitted evidence, review quality gates and collect human feedback.</p></div><button onClick={()=>setVersion(v=>v+1)} disabled={!current}>Refresh data</button></header>
    <p className="sci-eval-notice">Scores are deterministic evaluations of submitted evidence, not independently measured model or agent accuracy. Records are scoped to your authenticated tenant.</p>
    <nav aria-label="Evaluation sections" className="sci-eval-tabs">{TABS.map(item=><button key={item.value} aria-current={tab===item.value?"page":undefined} onClick={()=>setTab(item.value)}>{item.label}</button>)}</nav>
    {tab!=="run" && <section className="sci-eval-toolbar" aria-label="Evaluation filters">
      <label>Period (UTC)<select value={filters.days} onChange={e=>updateFilters({days:Number(e.target.value)})}>{[7,30,90,365].map(days=><option key={days} value={days}>Last {days} days</option>)}</select></label>
      <label>Evaluation type<select value={filters.evaluation_type} onChange={e=>updateFilters({evaluation_type:e.target.value as EvaluationFilters["evaluation_type"]})}><option value="">All types</option>{EVALUATION_TYPES.map(type=><option key={type} value={type}>{typeLabel(type)}</option>)}</select></label>
      <label>Quality gate<select value={filters.gate} onChange={e=>updateFilters({gate:e.target.value as EvaluationFilters["gate"]})}><option value="">All outcomes</option><option value="passed">Pass</option><option value="failed">Fail</option><option value="unknown">Unknown</option></select></label>
      <button onClick={()=>setFilters({...DEFAULT_FILTERS})}>Reset filters</button>
    </section>}
    {tab!=="run" && !current && <p role="status" className="sci-eval-panel">Loading evaluation records…</p>}
    {tab!=="run" && current?.error && <p role="alert" className="sci-eval-error">{current.error} <button onClick={()=>setVersion(v=>v+1)}>Retry</button></p>}
    {tab==="overview" && data && <EvaluationOverview data={data}/>}
    {/* Keep the form mounted across tab changes so an in-flight write cannot be duplicated by navigating. */}
    <div hidden={tab!=="run"}><EvaluationForm onCreated={created}/></div>
    {tab==="history" && <>
      {notice && <p role="status" className="sci-eval-success">{notice}</p>}
      {data && <section className="sci-eval-panel"><div className="sci-eval-between"><h2>Evaluation history</h2><span>{data.pagination.total} matching records</span></div>
        {!data.history.length ? <p className="sci-eval-empty">No records on this page. Try a different filter or page.</p>:<div className="sci-eval-table-wrap"><table><thead><tr><th>Created</th><th>Type</th><th>Reported agent</th><th>Score</th><th>Quality gate</th><th>Evidence</th><th>Details</th></tr></thead><tbody>{data.history.map(item=><tr key={item.evaluation_id}><td>{dateTime(item.created_at)}</td><td>{typeLabel(item.evaluation_type)}</td><td>{item.agent || "—"}</td><td>{scoreText(item.score)}</td><td><span className={`sci-eval-gate sci-eval-gate-${item.gate}`}>{gateLabel(item.gate)}</span></td><td>{item.evidence_source==="client_submitted"?"Submitted":"Legacy"}</td><td><button aria-label={`View evaluation ${item.evaluation_id}`} onClick={()=>{setSelected(item.evaluation_id);setNotice("");}}>View</button></td></tr>)}</tbody></table></div>}
        <div className="sci-eval-between sci-eval-pagination"><span>Page {filters.page} of {Math.max(1,data.pagination.total_pages)}{data.pagination.total_pages>data.pagination.max_page?` (first ${data.pagination.max_page} pages available; narrow filters for more)`:""}</span><div><button disabled={filters.page<=1} onClick={()=>setFilters(old=>({...old,page:old.page-1}))}>Previous</button> <button disabled={filters.page>=data.pagination.max_page} onClick={()=>setFilters(old=>({...old,page:old.page+1}))}>Next</button></div></div>
      </section>}
    </>}
    {/* Preserve the selected detail and in-flight feedback when switching tabs. */}
    {selected && <div hidden={tab!=="history"}><EvaluationDetail key={selected} id={selected} onClose={()=>setSelected(null)}/></div>}
  </main>;
}
