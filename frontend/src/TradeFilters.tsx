import {useRef} from 'react';
import {SlidersHorizontal,X} from 'lucide-react';
import type {Account} from './domain';
type Props={accounts:Account[];account:string;setAccount:(s:string)=>void;side:string;setSide:(s:string)=>void};
export default function TradeFilters(p:Props){
 const dialog=useRef<HTMLDialogElement>(null);
 return <div className="phone-filters"><button onClick={()=>dialog.current?.showModal()}><SlidersHorizontal size={16}/> Filter trades</button><dialog ref={dialog} className="filter-sheet" aria-label="Trade filters"><div className="spread"><h2>Trade filters</h2><button aria-label="Close filters" className="icon-button" onClick={()=>dialog.current?.close()}><X size={18}/></button></div><label>Account<select aria-label="Filter account" value={p.account} onChange={e=>p.setAccount(e.target.value)}><option value="all">All accounts</option>{p.accounts.map(a=><option key={a.id} value={a.id}>{a.label}</option>)}</select></label><label>Direction<select aria-label="Filter direction" value={p.side} onChange={e=>p.setSide(e.target.value)}><option value="ALL">All directions</option><option>BUY</option><option>SELL</option></select></label><div className="sheet-actions"><button onClick={()=>{p.setAccount('all');p.setSide('ALL')}}>Reset</button><button className="primary" onClick={()=>dialog.current?.close()}>Show results</button></div></dialog></div>
}
