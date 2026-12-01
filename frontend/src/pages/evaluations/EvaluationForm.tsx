import { useRef, useState } from "react";
import { EVALUATION_TYPES, runEvaluation, type EvaluationType } from "../../services/evaluations";
import { buildEvaluationRequest, errorMessage, TYPE_DESCRIPTION, TYPE_LABELS, type EvidenceFields } from "./model";

type Field = { key: string; label: string; hint?: string; short?: boolean };
const FIELDS: Record<EvaluationType, Field[]> = {
  answer: [{key:"expected_answer",label:"Expected answer"},{key:"actual_answer",label:"Actual answer",hint:"Leave empty to evaluate a missing answer."}],
  rag: [{key:"query",label:"Query"},{key:"answer",label:"Actual answer"},{key:"contexts",label:"Retrieved contexts",hint:"One context per line. Empty contexts are allowed and may fail the evaluation."}],
  agent: [{key:"expected_agent",label:"Expected agent",short:true},{key:"actual_agent",label:"Reported actual agent",short:true},{key:"expected_tools",label:"Expected tools",hint:"One tool per line. Empty means no tool-set expectation."},{key:"actual_tools",label:"Reported actual tools",hint:"One tool per line."}],
  workflow: [{key:"expected_steps",label:"Expected steps",hint:"One step per line; at least one required."},{key:"completed_steps",label:"Completed steps",hint:"One step per line."},{key:"failed_steps",label:"Failed steps",hint:"One step per line."}],
  business: [{key:"expected_conditions",label:"Expected conditions (JSON object)",hint:'Example: {"quantity": 250}'},{key:"result",label:"Actual result (JSON object)",hint:'Example: {"quantity": 240}'}],
};
export default function EvaluationForm({ onCreated }: { onCreated: (id: string) => void }) {
  const [kind, setKind] = useState<EvaluationType>("answer");
  const [fields, setFields] = useState<EvidenceFields>({});
  const [pending, setPending] = useState(false);
  const [error, setError] = useState("");
  const lock = useRef(false);
  async function submit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (lock.current) return;
    setError("");
    let payload;
    try { payload = buildEvaluationRequest(kind, fields); }
    catch (err) { setError(errorMessage(err)); return; }
    lock.current = true; setPending(true);
    try {
      const result = await runEvaluation(payload);
      if (!result.success || !result.evaluation_id) throw new Error("The server did not return an evaluation ID.");
      onCreated(result.evaluation_id);
    } catch (err) {
      setError(`${errorMessage(err)} Check history before retrying if the request may have reached the server.`);
    } finally { lock.current = false; setPending(false); }
  }
  return <section className="sci-eval-panel">
    <h2>Run an evaluation</h2>
    <p>Supply expected and actual evidence. This evaluates the submitted data; it does not run agents, models, tools or purchase orders.</p>
    <form onSubmit={submit} className="sci-eval-form">
      <fieldset disabled={pending}>
        <legend>Evaluation evidence</legend>
        <label>Evaluator<select value={kind} onChange={e => {setKind(e.target.value as EvaluationType);setFields({});setError("");}}>
          {EVALUATION_TYPES.map(type => <option key={type} value={type}>{TYPE_LABELS[type]}</option>)}
        </select></label>
        <p className="sci-eval-muted">{TYPE_DESCRIPTION[kind]}</p>
        {FIELDS[kind].map(field => <label key={field.key}>{field.label}
          {field.short ? <input value={fields[field.key] ?? ""} maxLength={128} onChange={e => setFields(old => ({...old,[field.key]:e.target.value}))} /> :
            <textarea rows={4} maxLength={20000} value={fields[field.key] ?? ""} onChange={e => setFields(old => ({...old,[field.key]:e.target.value}))} />}
          {field.hint && <small>{field.hint}</small>}
        </label>)}
        {kind === "agent" && <label>Reported execution outcome<select value={fields.success ?? ""} onChange={e => setFields(old => ({...old,success:e.target.value}))}>
          <option value="">Select outcome</option><option value="true">Succeeded</option><option value="false">Failed</option>
        </select></label>}
        <p className="sci-eval-muted">Avoid credentials or confidential information that other users in this tenant should not see. Evidence is persisted.</p>
        <button className="sci-eval-primary" type="submit">{pending ? "Evaluating…" : "Run evaluation"}</button>
      </fieldset>
      {error && <p role="alert" className="sci-eval-error">{error}</p>}
    </form>
  </section>;
}
