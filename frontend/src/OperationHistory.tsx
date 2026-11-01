import {useEffect,useState} from 'react';
import {api} from './api';
type Command={id:string;account_label:string;action:string;state:string;result_code:string;simulated:boolean;created_at:string;transitions:{state:string;code:string;at:string}[]};
export default function OperationHistory(){
 const [rows,setRows]=useState<Command[]|null>(null),[error,setError]=useState('');
 useEffect(()=>{let active=true;api<{commands:Command[]}>('root/commands/').then(v=>{if(active)setRows(v.commands)}).catch(e=>{if(active)setError(e.message)});return()=>{active=false}},[]);
 return <section className="panel"><h2>Operation history</h2><p>Commands are simulation-only. No execution worker or broker is connected.</p>{error?<p role="alert" className="error">{error}</p>:!rows?<p role="status">Loading operations…</p>:rows.length?rows.map(c=><details className="incident" key={c.id}><summary>{c.account_label} · {c.action} · {c.state}</summary><p>{c.simulated?'SIMULATION':'Unverified record'} · {c.result_code||'Awaiting result'}</p><ol>{c.transitions.map((t,i)=><li key={i}>{t.state} · {t.code} · {t.at}</li>)}</ol></details>):<div className="empty"><h3>No operation records</h3><p>Starting, restarting and closing trades from this dashboard are disabled.</p></div>}</section>
}
