import {useEffect,useState} from 'react';
import {api} from './api';
type Readiness={release_ready:boolean;checked_at:string;checks:{name:string;status:string;detail:string}[]};
export default function ReleaseReadiness(){
 const [data,setData]=useState<Readiness|null>(null),[error,setError]=useState(''),[revision,setRevision]=useState(0);
 useEffect(()=>{let active=true;setError('');setData(null);api<Readiness>('root/readiness/').then(v=>{if(active)setData(v)}).catch(e=>{if(active)setError(e.message)});return()=>{active=false}},[revision]);
 return <section className="panel"><div className="section-heading"><h2>Release readiness</h2><button onClick={()=>setRevision(v=>v+1)}>Check readiness</button></div>{error?<p role="alert" className="error">{error}</p>:!data?<p role="status">Checking product services…</p>:<><div className="notice"><div><strong>{data.release_ready?'Acceptance recorded':'Not ready for customer launch'}</strong><p>Product tests do not certify the existing trading controller. Checked {data.checked_at}.</p></div></div>{data.checks.map(c=><article className="package-row" key={c.name}><div><h3>{c.name}</h3><p>{c.detail}</p></div><span className="badge">{c.status}</span></article>)}</>}</section>
}
