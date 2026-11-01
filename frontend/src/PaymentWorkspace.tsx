import {useEffect,useState,type FormEvent} from 'react';
import {api} from './api';

type Route={id:string;label:string;method:string;network:string;network_label:string;destination:string;active:boolean;has_qr:boolean};
type Quote={id:string;invoice_id:string;invoice_amount:string;invoice_currency:string;amount_usdt:string;expires_at:string;created_at:string;route:Route;can_pay:boolean;invoice_paid:boolean};
type Claim={id:string;quote:Quote;reference:string;status:string;reason:string;username:string;received_at:string|null;received_amount_usdt:string|null};
type Workspace={quotes:Quote[];claims:Claim[];can_review:boolean;routes?:Route[];networks?:Record<string,string>;invoices?:{id:string;username:string;amount:string;currency:string}[]};
type Customer={id:string;username:string};
const when=(value:string)=>new Date(value).toLocaleString();

function ReceiptReview({claim,onSave,busy}:{claim:Claim;onSave:(path:string,body:unknown,message:string)=>Promise<void>;busy:boolean}){
  const [approve,setApprove]=useState(false);
  async function submit(event:FormEvent<HTMLFormElement>){
    event.preventDefault();const d=new FormData(event.currentTarget);
    await onSave(`root/payments/claims/${claim.id}/review/`,{
      approve,reason:d.get('reason'),verified_reference:approve?d.get('verified_reference'):'',
      received_amount_usdt:approve?d.get('received_amount_usdt'):null,
      received_at:approve?new Date(String(d.get('received_at'))).toISOString():null,
      credited_confirmed:d.get('credited_confirmed')==='on'
    },approve?'Verified receipt applied once to the subscription.':'Claim rejected; subscription access was not changed.');
  }
  return <form onSubmit={submit} className="billing-form">
    <label>Receipt decision<select aria-label="Receipt decision" value={approve?'approve':'reject'} onChange={e=>setApprove(e.target.value==='approve')}><option value="reject">Reject claim</option><option value="approve">Approve verified receipt</option></select></label>
    {approve&&<><label>Verified Binance transaction reference<input name="verified_reference" maxLength={160} defaultValue={claim.reference} required/></label>
      <label>Actually credited USDT<input name="received_amount_usdt" type="number" min="0.00000001" step="0.00000001" defaultValue={claim.quote.amount_usdt} required/></label>
      <label>Receipt time (your device timezone)<input name="received_at" type="datetime-local" step="1" required/></label>
      <label><input name="credited_confirmed" type="checkbox" required/> I checked the credited receipt in Binance, including USDT, network, receiving account/address, amount and time. The customer reference alone is not proof.</label></>}
    <label>Review reason<textarea name="reason" maxLength={300} required/></label>
    <button className="primary" disabled={busy}>Save receipt decision</button>
  </form>;
}

export default function PaymentWorkspace(){
  const [data,setData]=useState<Workspace|null>(null),[customers,setCustomers]=useState<Customer[]>([]),[packages,setPackages]=useState<{id:string;name:string}[]>([]);
  const [error,setError]=useState(''),[message,setMessage]=useState(''),[busy,setBusy]=useState(false),[method,setMethod]=useState('wallet');
  const [receivingVerified,setReceivingVerified]=useState(false);
  async function load(){
    const result=await api<Workspace>('payments/');setData(result);
    if(result.can_review){const [c,p]=await Promise.all([api<{customers:Customer[]}>('root/customers/'),api<{packages:{id:string;name:string}[]}>('packages/')]);setCustomers(c.customers);setPackages(p.packages);}
  }
  useEffect(()=>{load().catch(e=>setError((e as Error).message));},[]);
  async function save(path:string,body:unknown,success:string){
    setBusy(true);setError('');setMessage('');
    let applied=false;
    try{await api(path,body);applied=true;await load();setMessage(success);}catch(e){setError((applied?'Action saved, but refresh failed. Refresh payments before trying again. ':'')+(e as Error).message);}finally{setBusy(false);}
  }
  async function route(event:FormEvent<HTMLFormElement>){
    event.preventDefault();const d=new FormData(event.currentTarget);
    const confirmed=receivingVerified;setReceivingVerified(false);
    await save('root/payments/routes/',{label:d.get('label'),method,network:method==='wallet'?d.get('network'):'',destination:d.get('destination'),qr_payload:method==='wallet'?'':d.get('qr_payload')||'',receiving_verified:confirmed},'Receiving instructions saved. Publish a USDT quote for an invoice to show them to its customer.');
  }
  function invoice(event:FormEvent<HTMLFormElement>){event.preventDefault();const d=new FormData(event.currentTarget);void save('root/payments/invoices/',{owner:d.get('owner'),package:d.get('package'),slots:Number(d.get('slots'))},'Invoice created. Access is unchanged until payment is verified.');}
  function quote(event:FormEvent<HTMLFormElement>){event.preventDefault();const d=new FormData(event.currentTarget);void save('root/payments/quotes/',{invoice:d.get('invoice'),route:d.get('route'),amount_usdt:d.get('amount_usdt'),expires_at:new Date(String(d.get('expires_at'))).toISOString()},'USDT quote published. It does not change the invoice currency or activate access.');}
  function claim(event:FormEvent<HTMLFormElement>,id:string){event.preventDefault();const d=new FormData(event.currentTarget);void save('payments/claims/',{quote:id,reference:d.get('reference')},'Reference submitted for owner verification. Subscription access has not changed.');}
  if(!data&&!error)return <section className="panel" role="status">Loading payment instructions…</section>;
  return <section className="payment-workspace">
    <h2>{data?.can_review?'USDT payments and receipt review':'Pay with USDT'}</h2>
    <p>Binance Pay and wallet transfers are verified by the owner. A submitted reference does not activate access.</p>
    {error&&<div role="alert" className="error">{error}<button onClick={()=>load().catch(e=>setError((e as Error).message))}>Refresh payments</button></div>}
    {message&&<div role="status" className="notice">{message}</div>}
    {data?.can_review&&<div className="dashboard-grid">
      <section className="panel"><h3>Create receiving instructions</h3>
        <p>Presets do not confirm Binance availability. Check USDT deposits for this network in your own account first. Publish a new route to change an address.</p>
        <form className="billing-form" onSubmit={route} onChange={event=>{if(event.target.getAttribute('name')!=='receiving_verified')setReceivingVerified(false);}}>
          <label>Route name<input name="label" maxLength={80} required/></label>
          <label>Payment method<select aria-label="Payment method" value={method} onChange={e=>setMethod(e.target.value)}><option value="wallet">USDT wallet transfer</option><option value="binance_pay">Binance Pay</option></select></label>
          {method==='wallet'&&<label>Receiving network<select aria-label="Receiving network" name="network">{Object.entries(data.networks||{}).map(([key,label])=><option value={key} key={key}>{label}</option>)}</select></label>}
          <label>{method==='wallet'?'Receiving wallet address':'Binance receiving UID / Pay ID'}<input name="destination" maxLength={256} required/></label>
          {method==='binance_pay'&&<label>Original Binance Pay receive/share link (optional QR)<input name="qr_payload" type="url" maxLength={2048}/></label>}
          <label><input type="checkbox" name="receiving_verified" checked={receivingVerified} onChange={event=>setReceivingVerified(event.target.checked)} required/> I verified these receiving details in my Binance account.</label>
          <button disabled={busy} className="primary">Save receiving instructions</button>
        </form>
        {data.routes?.map(r=><article className="package-row" key={r.id}><strong>{r.label}</strong><p>{r.network_label} · {r.active?'Available for quotes':'Retired'}</p><code>{r.destination}</code>{r.active&&<button disabled={busy} onClick={()=>void save(`root/payments/routes/${r.id}/retire/`,{reason:'Owner retired receiving instructions from payment workspace'},'Route retired. Historical quotes and receipts are preserved.')}>Retire {r.label}</button>}</article>)}
      </section>
      <section className="panel"><h3>Create customer invoice</h3><p>For an existing subscription, use its current package and account slots.</p>
        <form className="billing-form" onSubmit={invoice}>
          <label>Invoice customer<select aria-label="Invoice customer" name="owner" required>{customers.map(c=><option key={c.id} value={c.id}>{c.username}</option>)}</select></label>
          <label>Invoice package<select aria-label="Invoice package" name="package" required>{packages.map(p=><option key={p.id} value={p.id}>{p.name}</option>)}</select></label>
          <label>Invoice account slots<input type="number" name="slots" min="1" max="1000" defaultValue="1" required/></label>
          <button disabled={busy||!customers.length||!packages.length}>Create invoice</button>
        </form>
        <h3>Quote USDT for an invoice</h3><p>Enter the USDT amount explicitly; USD and USDT are not silently converted. Each route can have a separate quote.</p>
        <form className="billing-form" onSubmit={quote}>
          <label>Unpaid invoice<select aria-label="Unpaid invoice" name="invoice" required>{data.invoices?.map(i=><option key={i.id} value={i.id}>{i.username} · {i.currency} {i.amount} · {i.id.slice(0,8)}</option>)}</select></label>
          <label>Quote receiving route<select aria-label="Quote receiving route" name="route" required>{data.routes?.filter(r=>r.active).map(r=><option key={r.id} value={r.id}>{r.label} · {r.network_label}</option>)}</select></label>
          <label>Quoted USDT amount<input name="amount_usdt" type="number" min="0.00000001" step="0.00000001" required/></label>
          <label>Quote expires (your device timezone)<input name="expires_at" type="datetime-local" step="1" required/></label>
          <button className="primary" disabled={busy||!data.invoices?.length||!data.routes?.some(r=>r.active)}>Publish USDT quote</button>
        </form>
      </section>
    </div>}
    <div className="dashboard-grid">{data?.quotes.map(q=><article className="panel" key={q.id}>
      <h3>{q.route.label} · {q.amount_usdt} USDT</h3><p>Invoice {q.invoice_id.slice(0,8)} · {q.invoice_currency} {q.invoice_amount}</p>
      <strong>{q.route.network_label}</strong><p>Valid until {when(q.expires_at)}</p>
      {q.can_pay?<><p>{q.route.method==='wallet'?'Send USDT only on the displayed network. The address QR does not choose a network or fill in the amount.':'Use Binance Pay, not a blockchain withdrawal.'}</p>
        <code>{q.route.destination}</code>
        {q.route.has_qr&&<img className="payment-qr" src={`/api/v1/payments/quotes/${q.id}/qr/`} alt={`Payment QR for ${q.route.label}`}/>}
        <p>Ensure the quoted USDT amount is credited; sender/network fees are separate.</p></>:<p className="notice">{q.invoice_paid?'Invoice settled. No further payment is required.':'Not available for a new payment. Previous transfers can still be submitted for review.'}</p>}
      {!data.can_review&&!q.invoice_paid&&<form className="billing-form" onSubmit={e=>claim(e,q.id)}><label>Transaction reference / Binance payment ID<input name="reference" maxLength={160} required/></label><button disabled={busy}>Submit payment reference</button></form>}
    </article>)}</div>
    {data?.quotes.length===0&&<p>No USDT payment instructions are configured for your invoices yet.</p>}
    <section className="panel"><h3>{data?.can_review?'Receipt reviews':'Your payment submissions'}</h3>
      {data?.claims.map(c=><article className="package-row" key={c.id}><h4>{data.can_review?c.username+' · ':''}{c.status}</h4><p>Reference: <code>{c.reference}</code></p><p>{c.quote.route.label} · {c.quote.route.network_label} · {c.quote.amount_usdt} USDT</p><code>{c.quote.route.destination}</code>
        <p>Quote window: {when(c.quote.created_at)} → {when(c.quote.expires_at)}</p>{c.reason&&<p>{c.reason}</p>}
        {data.can_review&&c.status==='pending'&&<ReceiptReview claim={c} onSave={save} busy={busy}/>}
      </article>)}{data?.claims.length===0&&<p>No payment references submitted.</p>}
    </section>
  </section>;
}
