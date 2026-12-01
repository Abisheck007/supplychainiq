import type { EvaluationStats, EvaluationWorkspace } from "../../services/evaluations";
import { scoreText, typeLabel } from "./model";

function Breakdown({ rows, agents = false }: {rows: Array<EvaluationStats & {name:string}>; agents?:boolean}) {
  return rows.length ? <div className="sci-eval-breakdown">{rows.map(row => <div key={row.name}>
    <div className="sci-eval-between"><strong>{agents ? row.name : typeLabel(row.name)}</strong><span>{scoreText(row.average_score)}</span></div>
    <div className="sci-eval-track" aria-hidden="true"><span style={{width:`${(row.average_score ?? 0)*100}%`}} /></div>
    <small>{row.count} evaluation{row.count === 1 ? "" : "s"} · {row.scored} scored · {scoreText(row.pass_rate)} gate pass rate</small>
  </div>)}</div> : <p className="sci-eval-empty">No matching evaluations.</p>;
}
function Trend({points}: {points: EvaluationWorkspace["trends"]}) {
  const width=720, height=190, left=48, right=14, top=12, bottom=26;
  const x=(index:number)=>left+(points.length===1 ? (width-left-right)/2 : index*(width-left-right)/Math.max(1,points.length-1));
  const y=(value:number)=>top+(1-value)*(height-top-bottom);
  const segments: string[][]=[];
  let segment:string[]=[];
  points.forEach((point,index)=>{
    if (point.average_score===null) {if(segment.length)segments.push(segment);segment=[];}
    else segment.push(`${x(index)},${y(point.average_score)}`);
  });
  if(segment.length)segments.push(segment);
  if (!segments.length) return <p className="sci-eval-empty">No scored evaluations in this period.</p>;
  return <>
    <svg viewBox={`0 0 ${width} ${height}`} className="sci-eval-chart" role="img" aria-label="Daily average evaluation scores in UTC. Missing scores are gaps.">
      {[0,.25,.5,.75,1].map(value=><g key={value}><line x1={left} x2={width-right} y1={y(value)} y2={y(value)} stroke="#e3e9f2"/><text x={left-7} y={y(value)+4} textAnchor="end">{value*100}%</text></g>)}
      {segments.map((coords,index)=><polyline key={index} points={coords.join(" ")} fill="none" stroke="#3263b7" strokeWidth={2.5}/>)}
      {points.map((point,index)=>point.average_score===null?null:<circle key={point.date} cx={x(index)} cy={y(point.average_score)} r={points.length>90?2:3.5} fill="#3263b7"><title>{point.date}: {scoreText(point.average_score)} ({point.scored} scored)</title></circle>)}
      <text x={left} y={height-5}>{points[0]?.date}</text><text x={width-right} y={height-5} textAnchor="end">{points.length>1?points[points.length-1]?.date:""}</text>
    </svg>
    <details><summary>View daily values</summary><div className="sci-eval-table-wrap"><table><thead><tr><th>Date (UTC)</th><th>Evaluations</th><th>Average score</th><th>Gate pass rate</th></tr></thead><tbody>{points.map(p=><tr key={p.date}><td>{p.date}</td><td>{p.count}</td><td>{scoreText(p.average_score)}</td><td>{scoreText(p.pass_rate)}</td></tr>)}</tbody></table></div></details>
  </>;
}
export default function EvaluationOverview({data}:{data:EvaluationWorkspace}) {
  const s=data.summary;
  return <>
    <div className="sci-eval-kpis">
      {[
        ["Total evaluations",String(s.count),"Persisted records in selected filters"],
        ["Average score",scoreText(s.average_score),`${s.scored} scored records`],
        ["Quality gate pass rate",scoreText(s.pass_rate),`${s.passed+s.failed} graded records`],
        ["Gate failures",String(s.failed),`${s.unknown} unknown gate outcomes`],
      ].map(([label,value,note])=><article key={label}><span>{label}</span><strong>{value}</strong><small>{note}</small></article>)}
    </div>
    <div className="sci-eval-visuals">
      <section className="sci-eval-panel"><h2>Daily quality trend</h2><p>Average stored score by UTC day. Days without scores are gaps, not zero scores.</p><Trend points={data.trends}/></section>
      <section className="sci-eval-panel"><h2>By evaluation type</h2><p>Scores from the existing deterministic evaluators.</p><Breakdown rows={data.by_type}/></section>
    </div>
    <section className="sci-eval-panel"><h2>Reported agent quality</h2><p>Top 12 agent labels by evaluation count, from submitted agent evidence only. Not independently measured agent accuracy.</p><Breakdown rows={data.by_agent} agents/></section>
  </>;
}
