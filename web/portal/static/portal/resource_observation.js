(() => {
  const root = document.getElementById('resource-observation');
  if (!root) return;
  const form = document.getElementById('resource-observation-form');
  const start = document.getElementById('observation-start');
  const stop = document.getElementById('observation-stop');
  const message = document.getElementById('observation-status');
  const results = document.getElementById('observation-results');
  let run = root.dataset.run, timer, busy = false, active = false, pendingStop = false, endsAt = 0;
  const endpoint = '/controllers/resources/observation/';
  const memory = value => value === null ? 'Not sampled' : `${(value / 1048576).toFixed(1)} MiB`;
  function render(data) {
    run = data.id; active = data.state === 'ACTIVE'; endsAt = Date.parse(data.ends_at);
    start.disabled = active; stop.hidden = !active;
    message.textContent = `${data.state === 'ACTIVE' ? 'Observing' : data.state === 'STOPPED' ? 'Observation stopped' : 'Observation window ended'} · ${data.captured_samples} of ${data.expected_samples} planned samples. ${data.missing_due_samples} due samples missing. Trading unchanged.`;
    document.getElementById('observation-progress').value = data.elapsed_seconds / data.duration_seconds * 100;
    results.replaceChildren();
    const pairs = [
      ['Machine', data.machine], ['Observed terminal count', `${data.min_terminals}–${data.max_terminals}`],
      ['Peak terminal memory', memory(data.peak_rss_bytes)], ['Lowest free machine memory', memory(data.min_available_bytes)],
      ['Peak / p95 sampled CPU', data.cpu_samples ? `${data.peak_cpu_percent}% / ${data.p95_cpu_percent}% (${data.cpu_samples} valid samples)` : 'No valid terminal CPU samples'],
      ['Sampling coverage', `${data.sampled_seconds} sampled seconds across ${data.duration_seconds} planned seconds`],
      ['Empty samples / process-set changes', `${data.empty_samples} / ${data.process_set_changes}`],
      ['Failed probes', `${data.failures}${data.last_error ? ' · next scheduled sample will retry' : ''}`],
      ['Capacity acceptance', 'Not approved by this observation']
    ];
    for (const [label,value] of pairs) {
      const dt=document.createElement('dt'), dd=document.createElement('dd');
      dt.textContent=label; dd.textContent=value; results.append(dt,dd);
    }
  }
  async function request(action) {
    if (busy) {
      if(action === 'stop') { pendingStop=true; message.textContent='Stopping observation after the current read-only sample finishes…'; }
      return;
    }
    busy=true; clearTimeout(timer); start.disabled=true;
    const controller=new AbortController(), timeout=setTimeout(()=>controller.abort(),45000);
    try {
      let response;
      if (action === 'status') response=await fetch(`${endpoint}?run=${encodeURIComponent(run)}`, {credentials:'same-origin',signal:controller.signal});
      else {
        const body=new FormData(form); body.set('action',action); if(run) body.set('run',run);
        response=await fetch(endpoint,{method:'POST',body,credentials:'same-origin',signal:controller.signal});
      }
      if (!(response.headers.get('content-type') || '').includes('application/json')) throw new Error('Please sign in again, then reopen this page.');
      const data=await response.json(); if (!response.ok) throw new Error(data.error || 'Observation unavailable.');
      render(data);
      if (action === 'start') form.elements.request_id.value=crypto.randomUUID();
    } catch(error) {
      message.textContent=`${error.message} No trading action was requested.`;
    } finally {
      clearTimeout(timeout);
      busy=false; start.disabled=active;
      if(pendingStop) { pendingStop=false; request('stop'); }
      else if(active && Date.now() <= endsAt+45000) timer=setTimeout(()=>request('tick'),3000);
      else if(active) { active=false;start.disabled=false;stop.hidden=true;message.textContent='The observation window ended while the server was unavailable. Refresh to inspect the saved samples and gaps.'; }
    }
  }
  form.addEventListener('submit',event=>{event.preventDefault();request('start');});
  stop.addEventListener('click',()=>request('stop'));
  if(run) request('status');
})();
