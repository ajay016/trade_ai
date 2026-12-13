(() => {
  const dialog=document.querySelector('#host-reload-dialog');
  if(!dialog)return;
  const form=dialog.querySelector('form');
  const feedback=form.querySelector('[data-reload-feedback]');
  let busy=false;
  document.querySelectorAll('[data-open-host-reload]').forEach(button=>button.addEventListener('click',()=>{
    form.reset();form.elements.host.value=button.dataset.openHostReload;
    dialog.querySelector('[data-reload-scope]').textContent='Machine: '+button.dataset.hostLabel;
    feedback.textContent='';feedback.className='';feedback.setAttribute('role','status');dialog.showModal();
  }));
  dialog.querySelector('[data-cancel-host-reload]').addEventListener('click',()=>{if(!busy)dialog.close();});
  dialog.addEventListener('cancel',event=>{if(busy)event.preventDefault();});
  form.addEventListener('submit',async event=>{
    event.preventDefault();if(busy)return;
    busy=true;form.querySelectorAll('button').forEach(button=>button.disabled=true);
    feedback.className='notice';feedback.setAttribute('role','status');
    feedback.textContent='Reloading services… Please wait. Account recovery is checked separately.';
    try{
      const response=await fetch(location.pathname,{method:'POST',body:new FormData(form),credentials:'same-origin',headers:{'X-Requested-With':'XMLHttpRequest'}});
      if(response.redirected || !response.headers.get('content-type')?.includes('application/json'))throw new Error('Your session may have expired. Sign in again and check account status before retrying.');
      const result=await response.json();
      if(!response.ok)throw new Error(result.error || 'Reload could not be confirmed. Check account status.');
      const resultPanel=document.querySelector('[data-host-reload-result]');
      resultPanel.className='notice';resultPanel.textContent=result.message;
      dialog.close();
    }catch(error){feedback.className='error';feedback.setAttribute('role','alert');feedback.textContent=error.message || 'Reload could not be confirmed. Check Accounts before retrying.';}
    finally{busy=false;form.querySelectorAll('button').forEach(button=>button.disabled=false);}
  });
})();
(() => {
const machines = Array.from(document.querySelectorAll('tr[data-machine]'));
if (!machines.length) return;
let editVersion = 0;
let timer;
let refreshing = false;
function updateCounts(row, counts) {
  row.querySelector('.slot-meter').value = counts.in_use;
  for (const total of row.querySelectorAll('[data-slot-count]')) {
    total.textContent = counts[total.dataset.slotCount];
  }
  row.querySelector('[data-bookings-unavailable]').hidden = counts.accepts_bookings;
  row.querySelector('[data-cleanup-zero]').hidden = Boolean(counts.cleaning);
  row.querySelector('[data-cleanup-hold]').hidden = !counts.cleaning;
  row.querySelector('[data-cleanup-overdue]').hidden = !counts.cleanup_overdue;
  row.querySelector('input[name=capacity][min]').min = counts.minimum;
}
function scheduleRefresh() {
  clearTimeout(timer);
  const pending = machines.filter(row => !row.querySelector('[data-cleanup-hold]').hidden);
  if (!pending.length || document.hidden) return;
  const stalled = pending.every(row => !row.querySelector('[data-cleanup-overdue]').hidden);
  timer = setTimeout(refresh, stalled ? 30000 : 5000);
}
async function refresh() {
  if (refreshing || document.hidden) return;
  refreshing = true;
  const version = editVersion;
  try {
    const response = await fetch(location.href, {cache:'no-store', credentials:'same-origin',
      headers:{'X-TradeHum-Slots':'status'}});
    if (response.redirected || !response.ok || !response.headers.get('content-type')?.includes('application/json')) return;
    const data = await response.json();
    // Never replace an open editor, its optimistic lock or a more recent save.
    if (version !== editVersion) return;
    const latest = new Map(data.machines.map(item => [item.name, item]));
    for (const row of machines) {
      const item = latest.get(row.dataset.machine);
      if (!item || row.querySelector('[aria-busy="true"]') ||
          item.capacity !== Number(row.querySelector('[data-machine-limit]').textContent)) continue;
      row.querySelector('[data-machine-heartbeat]').textContent = item.heartbeat;
      updateCounts(row, item.counts);
    }
  } catch {
    // Keep the last confirmed count through a temporary network outage.
  } finally {
    refreshing = false;
    scheduleRefresh();
  }
}
document.addEventListener('visibilitychange', () => {
  clearTimeout(timer);
  if (!document.hidden) refresh();
});
scheduleRefresh();
document.addEventListener('submit', async event => {
  const form = event.target;
  if (!form.matches('[data-machine-edit]') || !form.closest('dialog')) return;
  event.preventDefault();
  if (form.getAttribute('aria-busy') === 'true') return;
  editVersion++;
  const row = form.closest('[data-machine]');
  const dialog = form.closest('dialog');
  const feedback = dialog.querySelector('[data-edit-feedback]');
  const button = form.querySelector('button');
  button.disabled = true;
  form.setAttribute('aria-busy','true');
  feedback.textContent = 'Saving…';
  try {
    const response = await fetch(location.pathname, {method:'POST', credentials:'same-origin',
      headers:{'X-Requested-With':'XMLHttpRequest'},body:new FormData(form)});
    if (response.redirected || !response.headers.get('content-type')?.includes('application/json'))
      throw new Error('Could not confirm the change. Check your session and refresh this page.');
    const data = await response.json();
    if (!response.ok) throw new Error(data.error || 'Could not save the change.');
    row.querySelector('[data-machine-label]').textContent = data.label;
    for (const limit of row.querySelectorAll('[data-machine-limit], [data-usage-limit]')) {
      limit.textContent = data.capacity;
    }
    row.querySelector('.slot-meter').max = data.capacity;
    updateCounts(row, data.counts);
    scheduleRefresh();
    for (const field of row.querySelectorAll('input[name=previous],input[name=capacity],input[name=label]')) {
      field.defaultValue = field.value = field.name === 'label' ? data.label : data.capacity;
    }
    for (const subject of row.querySelectorAll('.edit-subject')) subject.textContent = data.label;
    for (const label of document.querySelectorAll('[data-machine-display]')) {
      if (label.dataset.machineDisplay === row.dataset.machine) label.textContent = data.label;
    }
    for (const reload of document.querySelectorAll('[data-machine-key]')) {
      if (reload.dataset.machineKey === row.dataset.machine) {
        reload.dataset.hostLabel = data.label;
        reload.textContent = 'Reload trading services · ' + data.label;
      }
    }
    dialog.close();
    const notice = document.querySelector('[data-machine-feedback]');
    notice.className = 'notice';
    notice.hidden = false;
    notice.textContent = data.message;
  } catch (error) {
    feedback.setAttribute('role','alert');
    feedback.textContent = error.message;
  } finally {
    button.disabled = false;
    form.removeAttribute('aria-busy');
  }
});
})();
