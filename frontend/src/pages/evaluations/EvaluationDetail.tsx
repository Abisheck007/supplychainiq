import { useEffect, useRef, useState } from "react";
import { getEvaluation, getEvaluationFeedback, submitEvaluationFeedback, type EvaluationDocument, type FeedbackSummary } from "../../services/evaluations";
import { dateTime, errorMessage, gateFrom, gateLabel, scoreText, typeLabel } from "./model";

function JsonDetails({label,value}:{label:string;value:unknown}) {
  if (value == null) return null;
  return <details><summary>{label}</summary><pre>{JSON.stringify(value,null,2)}</pre></details>;
}
function Feedback({id}:{id:string}) {
  const [summary,setSummary]=useState<FeedbackSummary|null>(null);
  const [loadError,setLoadError]=useState("");
  const [version,setVersion]=useState(0);
  const [rating,setRating]=useState("");
  const [comment,setComment]=useState("");
  const [pending,setPending]=useState(false);
  const [message,setMessage]=useState("");
  const [error,setError]=useState("");
  const lock=useRef(false);
  useEffect(()=>{
    const controller=new AbortController();
    getEvaluationFeedback(id,controller.signal).then(value=>{if(!controller.signal.aborted){setSummary(value);setLoadError("");}}).catch(err=>{if(!controller.signal.aborted){setSummary(null);setLoadError(errorMessage(err));}});
    return ()=>controller.abort();
  },[id,version]);
  async function submit(event:React.FormEvent<HTMLFormElement>){
    event.preventDefault();
    if(lock.current || !["1","2","3","4","5"].includes(rating))return;
    lock.current=true;setPending(true);setError("");setMessage("");
    try{
      const result=await submitEvaluationFeedback(id,Number(rating),comment);
      if(!result.success || !result.feedback_id)throw new Error("The server did not confirm feedback persistence.");
      setRating("");setComment("");setMessage("Feedback saved.");setSummary(null);setLoadError("");setVersion(v=>v+1);
    }catch(err){setError(`${errorMessage(err)} Feedback was not confirmed; do not repeatedly retry an uncertain submission.`);}
    finally{lock.current=false;setPending(false);}
  }
  return <div className="sci-eval-feedback">
    <h3>Human feedback</h3>
    <p>Ratings for this evaluation only, across your tenant. Each submission is a separate feedback record.</p>
    {summary ? <p><strong>{summary.count}</strong> submissions · Average: <strong>{summary.average_rating===null?"—":`${summary.average_rating.toFixed(1)} / 5`}</strong> ({summary.rated} valid ratings)</p> : loadError ? <p role="alert" className="sci-eval-error">{loadError} <button type="button" onClick={()=>{setLoadError("");setVersion(v=>v+1);}}>Retry summary</button></p> : <p role="status">Loading feedback…</p>}
    <form className="sci-eval-form" onSubmit={submit}>
      <fieldset disabled={pending}><legend>Submit feedback</legend>
        <label>Rating<select required value={rating} onChange={e=>setRating(e.target.value)}><option value="">Choose a rating</option>{[1,2,3,4,5].map(n=><option key={n} value={n}>{n} / 5</option>)}</select></label>
        <label>Comment (optional)<textarea rows={3} maxLength={1000} value={comment} onChange={e=>setComment(e.target.value)} /></label>
        <button className="sci-eval-primary" type="submit" disabled={!rating}>{pending?"Saving…":"Submit feedback"}</button>
      </fieldset>
      {message && <p role="status" className="sci-eval-success">{message}</p>}
      {error && <p role="alert" className="sci-eval-error">{error}</p>}
    </form>
  </div>;
}
export default function EvaluationDetail({id,onClose}:{id:string;onClose:()=>void}){
  const [document,setDocument]=useState<EvaluationDocument|null>(null);
  const [error,setError]=useState("");
  const [version,setVersion]=useState(0);
  useEffect(()=>{
    const controller=new AbortController();
    getEvaluation(id,controller.signal).then(response=>{if(!controller.signal.aborted){setDocument(response.evaluation);setError("");}}).catch(err=>{if(!controller.signal.aborted)setError(errorMessage(err));});
    return ()=>controller.abort();
  },[id,version]);
  const result=document?.result;
  const gate=gateFrom(result?.quality_gate?.passed);
  return <section className="sci-eval-panel" aria-label="Evaluation detail">
    <div className="sci-eval-between"><h2>Evaluation details</h2><button onClick={onClose}>Close</button></div>
    {error ? <p role="alert" className="sci-eval-error">{error} <button onClick={()=>{setError("");setVersion(v=>v+1);}}>Retry</button></p> : !document ? <p role="status">Loading evaluation…</p> : <>
      <dl className="sci-eval-details">
        <div><dt>Evaluation ID</dt><dd className="sci-eval-id">{document._id}</dd></div>
        <div><dt>Type</dt><dd>{typeLabel(document.evaluation_type)}</dd></div>
        <div><dt>Created</dt><dd>{dateTime(document.created_at)}</dd></div>
        <div><dt>Evidence</dt><dd>{document.evidence_source==="client_submitted"?"Client-submitted":"Legacy / unverified"}</dd></div>
        <div><dt>Stored score</dt><dd>{scoreText(result?.score)}</dd></div>
        <div><dt>Quality gate</dt><dd><span className={`sci-eval-gate sci-eval-gate-${gate}`}>{gateLabel(gate)}</span></dd></div>
        <div><dt>Stored threshold</dt><dd>{scoreText(result?.quality_gate?.threshold)}</dd></div>
        <div><dt>Evaluator outcome</dt><dd>{gateLabel(gateFrom(result?.passed))}</dd></div>
        <div><dt>Server execution trace</dt><dd className="sci-eval-id">{document.execution_trace_id || "—"}</dd></div>
        <div><dt>Submitted trace reference (unverified)</dt><dd className="sci-eval-id">{document.trace_id || "—"}</dd></div>
      </dl>
      <p className="sci-eval-muted">Trace access remains restricted to authorized deployment operators. A server trace identifies evaluation processing, not the underlying agent execution.</p>
      <h3>Evaluator metrics</h3>
      {result?.metrics && Object.keys(result.metrics).length ? <dl className="sci-eval-details">{Object.entries(result.metrics).map(([name,value])=><div key={name}><dt>{name.replace(/_/g," ")}</dt><dd>{typeof value==="boolean"?(value?"Yes":"No"):typeof value==="number"?String(value):typeof value==="string"?value:JSON.stringify(value)}</dd></div>)}</dl>:<p className="sci-eval-empty">No stored metrics.</p>}
      <JsonDetails label="View submitted evidence" value={document.input}/>
      <JsonDetails label="View evaluator details" value={result?.details}/>
      <Feedback id={id}/>
    </>}
  </section>;
}
