(() => {
  const root = document.querySelector('.legacy-console');
  const state = root.querySelector('[data-session-state]');
  if (!state) return;
  let previous, advancing = false, currentPoll;
  const text = (name, value) => { root.querySelector('[data-field="'+name+'"]').textContent=value ?? 'None recorded'; };
  function poll() {
    if (!currentPoll) currentPoll = readStatus().finally(() => { currentPoll = null; });
    return currentPoll;
  }
  async function readStatus() {
    try {
      const response = await fetch('?poll=1', {cache:'no-store'});
      if (!response.ok) throw new Error();
      const s = await response.json();
      if (!s.state) throw new Error();
      if (!s.exclusive_lock || !s.started || previous?.started !== s.started) advancing = false;
      else if (Date.parse(s.heartbeat) > Date.parse(previous.heartbeat)) advancing = true;
      previous = s;
      const connected = ['CONNECTED_IDLE','RECORDING'].includes(s.state);
      const listening = connected && advancing && s.telegram_seen && s.exclusive_lock && s.age >= 0 && s.age <= 60;
      state.textContent = s.halt ? 'Halted' : s.stop_requested && s.exclusive_lock ? 'Stop requested — waiting for exit' :
        listening ? 'Listening for signals' : connected ? 'Checking heartbeat' :
        s.state === 'STOPPED' && s.exclusive_lock ? 'Waiting for controller exit' : s.state.replaceAll('_',' ');
      text('heartbeat',s.heartbeat); text('mode',s.mode); text('halt',s.halt?'Yes':'No');
      text('request',s.last_request?.result); text('error',s.error); text('recovery',s.recovery);
      text('decision',[s.decision?.message_id,s.decision?.outcome,s.decision?.parse_reason].filter(Boolean).join(' · ') || null);
      return true;
    } catch {
      advancing=false; previous=null; state.textContent='Status unavailable — refresh to check';
      return false;
    }
  }
  root.querySelector('[data-refresh]').addEventListener('click', async event => {
    event.preventDefault();
    const link = event.currentTarget;
    if (link.getAttribute('aria-busy') === 'true') return;
    link.setAttribute('aria-busy', 'true');
    TradeHumCheckFeedback.show(link, 'Checking controller status…', 'pending', false);
    const ok = await poll();
    link.removeAttribute('aria-busy');
    TradeHumCheckFeedback.show(link, state.textContent, ok ? 'success' : 'error');
  });
  root.addEventListener('submit', async e=>{
    const form=e.target.closest('.session-actions form');
    if (!form) return;
    e.preventDefault();
    const button=form.querySelector('button');
    if (button.disabled) return;
    const output=root.querySelector('[data-controller-result]');
    button.disabled=true;
    output.textContent='Checking request…';
    try {
      const response=await fetch(location.pathname,{method:'POST',body:new FormData(form),cache:'no-store'});
      const html=new DOMParser().parseFromString(await response.text(),'text/html');
      const message=html.querySelector('.legacy-console .error, [data-controller-result] p');
      if (!response.ok || !message) throw new Error();
      output.replaceChildren(message);
      const actions=html.querySelector('.session-actions');
      if (actions) root.querySelector('.session-actions').replaceWith(actions);
    } catch { output.textContent='Request result unknown. Check status before retrying.'; }
    finally { button.disabled=false; await poll(); }
  });
  poll();
  setInterval(()=>{if(!document.hidden)poll();},5000);
})();
