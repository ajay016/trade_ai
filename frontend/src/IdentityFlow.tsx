import {useState,type FormEvent} from 'react';
import {useSearchParams} from 'react-router-dom';
import {ShieldCheck} from 'lucide-react';
import {api} from './api';
const modes:Record<string,{title:string;endpoint:string;confirm?:boolean;signup?:boolean}>={
 'register':{title:'Create your account',endpoint:'register/',signup:true},
 'forgot-password':{title:'Reset your password',endpoint:'password-reset/request/'},
 'resend-verification':{title:'Resend verification',endpoint:'verify-email/request/'},
 'verify-email':{title:'Verify your email',endpoint:'verify-email/confirm/',confirm:true},
 'reset-password':{title:'Choose a new password',endpoint:'password-reset/confirm/',confirm:true},
};
export default function IdentityFlow({mode}:{mode:string}){
 const current=modes[mode], [params]=useSearchParams();
 const [busy,setBusy]=useState(false),[message,setMessage]=useState(''),[error,setError]=useState('');
 async function submit(event:FormEvent<HTMLFormElement>){
  event.preventDefault();const form=event.currentTarget;const values=new FormData(form);setBusy(true);setError('');setMessage('');
  const body:Record<string,string>={};
  if(current.confirm){body.uid=params.get('uid')||'';body.token=params.get('token')||'';body.password=String(values.get('password')||'')}
  else{body.email=String(values.get('email')||'');if(current.signup){body.username=String(values.get('username')||'');body.password=String(values.get('password')||'')}}
  try{await api('session/');const response=await api<{status:string}>(current.endpoint,body);setMessage(response.status);form.reset()}
  catch(e){setError((e as Error).message)}finally{setBusy(false)}
 }
 return <div className="login-layout"><section className="login-brand"><div className="brand"><ShieldCheck/> SignalDesk</div><h1>Your account.<br/>Your access.</h1><p>Verify your email and keep your sign-in details private.</p></section><main className="login-form"><h1>{current.title}</h1><p>{mode==='verify-email'?'Enter the password you chose when registering. The link is valid for 30 minutes.':current.confirm?'Choose a strong password. Owners will still need their authenticator code.':'We send identity links only to your email address. Creating an account does not activate a subscription or trading.'}</p><form onSubmit={submit}>{current.signup&&<label>Username<input name="username" autoComplete="username" maxLength={150} required/></label>}{!current.confirm&&<label>Email<input name="email" type="email" autoComplete="email" maxLength={254} required/></label>}{(current.confirm||current.signup)&&<label>{mode==='verify-email'?'Registration password':'New password'}<input name="password" type="password" autoComplete={mode==='verify-email'?'current-password':'new-password'} required/></label>}{error&&<p className="error" role="alert">{error}</p>}{message&&<p className="notice" role="status">{message}</p>}<button className="primary" disabled={busy}>{busy?'Working…':current.confirm?'Confirm':current.signup?'Create account':'Send link'}</button></form><a className="text-link" href="/">Back to sign in</a><p className="muted">Email delivery must be configured by the owner. No payment or broker access is granted by these steps.</p></main></div>
}
