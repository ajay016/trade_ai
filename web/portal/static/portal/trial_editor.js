(() => {
  const dialog = document.getElementById('trial-editor');
  if (!dialog) return;
  const get = selector => dialog.querySelector(selector);
  const form = get('form'), submit = get('[type=submit]'), grid = get('.te-days');
  const time = form.elements.time, reason = form.elements.reason;
  const error = get('.te-error'), summary = get('.te-summary');
  const day = 86400000;
  const format = options => new Intl.DateTimeFormat('en-GB', {...options, timeZone:'UTC'});
  const stamp = format({dateStyle:'medium', timeStyle:'short'});
  const month = format({month:'long',year:'numeric'});
  const dateLabel = format({weekday:'short', day:'numeric', month:'short', year:'numeric'});
  const iso = value => new Date(value).toISOString().slice(0, 10);
  const midnight = value => Math.floor(value / day) * day;
  let trigger, selected, shown, original, anchor, ending, saving = false;

  function update() {
    get('[data-selected]').textContent = dateLabel.format(selected) + (time.value ? ' · ' + time.value : '');
    const date = iso(selected) + 'T' + time.value;
    const newEnd = Date.parse(date + 'Z');
    const delta = (newEnd - original) / 60000;
    const action = ending ? 'end' : delta > 0 ? 'extend' : 'shorten';
    const valid = ending || (newEnd > Date.now() && delta !== 0 && newEnd <= anchor + 366 * day);
    submit.disabled = saving || !valid;
    submit.textContent = ending ? 'Confirm end now' : !valid ? 'Save change' :
      action === 'extend' ? 'Extend trial' : 'Shorten trial';
    submit.classList.toggle('te-danger', ending);
    const minutes = Math.abs(delta);
    const duration = [Math.floor(minutes / 1440) + 'd', Math.floor(minutes % 1440 / 60) + 'h',
      minutes % 60 + 'm'].filter(part => !part.startsWith('0')).join(' ');
    summary.textContent = !time.value ? 'Set an end time.' : newEnd <= Date.now() ? 'Choose a future date and time.' :
      newEnd > anchor + 366 * day ? 'Extend by up to 366 days.' : !delta ? 'Select a new date or time.' :
      (delta > 0 ? 'Extend by ' : 'Shorten by ') + duration;
    return ending ? {action, confirmed:true} : {action, end_at:date};
  }

  function draw() {
    const start = new Date(shown);
    const year = start.getUTCFullYear(), m = start.getUTCMonth();
    const from = Date.UTC(year,m,1), to = Date.UTC(year,m+1,1);
    const today = midnight(Date.now()), last = midnight(anchor + 366 * day);
    get('#te-month').textContent = month.format(from);
    get('[data-step="-1"]').disabled = from <= today;
    get('[data-step="1"]').disabled = to > last;
    grid.replaceChildren();
    for (const label of ['Mo','Tu','We','Th','Fr','Sa','Su']) {
      const cell = document.createElement('span');
      cell.textContent = label;
      grid.append(cell);
    }
    for (let date = from; date < to; date += day) {
      const button = document.createElement('button');
      button.type = 'button';
      button.textContent = new Date(date).getUTCDate();
      button.dataset.date = iso(date);
      if (date === from) button.style.gridColumnStart = (new Date(date).getUTCDay() + 6) % 7 + 1;
      button.setAttribute('aria-label', iso(date));
      button.setAttribute('aria-pressed', String(date === selected));
      if (date === today) button.setAttribute('aria-current','date');
      button.disabled = date < today || date > last;
      button.tabIndex = -1;
      grid.append(button);
    }
    const focusable = grid.querySelector('[aria-pressed=true]:enabled') || grid.querySelector('button:enabled');
    if (focusable) focusable.tabIndex = 0;
    update();
  }

  function select(date, focus) {
    if (date < midnight(Date.now()) || date > midnight(anchor + 366 * day)) return;
    selected = shown = date;
    draw();
    if (focus) grid.querySelector('[aria-pressed=true]').focus({preventScroll:true});
  }
  grid.addEventListener('keydown', event => {
    const offset = {ArrowLeft:-1,ArrowRight:1,ArrowUp:-7,ArrowDown:7}[event.key];
    if (!offset) return;
    event.preventDefault();
    select(Date.parse(event.target.dataset.date) + offset * day, true);
  });
  function mode(end) {
    ending = end;
    get('[data-schedule]').hidden = end;
    get('.te-warning').hidden = !end;
    get('[data-end-now]').hidden = end || trigger.dataset.active !== 'true' || original <= Date.now();
    get('[data-current]').textContent = trigger.dataset.active === 'true' ? 'Current end · UTC' : 'Ended · UTC';
    time.disabled = end;
    error.textContent = '';
    update();
  }

  function open(button) {
    trigger = button;
    const info = button.dataset;
    form.reset();
    reason.setCustomValidity('');
    get('#te-person').textContent = info.customer + ' · ' + info.plan;
    get('[data-start]').textContent = stamp.format(Date.parse(info.start));
    get('[data-end]').textContent = stamp.format(Date.parse(info.end));
    original = Math.floor(Date.parse(info.end) / 60000) * 60000;
    anchor = Math.max(original, Math.floor(Date.now() / 60000) * 60000);
    selected = shown = midnight(anchor);
    time.value = new Date(anchor).toISOString().slice(11,16);
    mode(false);
    draw();
    dialog.showModal();
    dialog.scrollTop = 0;
    grid.querySelector('[tabindex="0"]')?.focus({preventScroll:true});
  }

  document.addEventListener('click', event => {
    const button = event.target.closest('[data-trial-edit]');
    if (button && !dialog.open) open(button);
  });
  dialog.addEventListener('cancel', event => { if (saving) event.preventDefault(); });
  dialog.addEventListener('close', () => trigger?.focus({preventScroll:true}));
  dialog.addEventListener('click', event => {
    if (saving) return;
    const button = event.target.closest('button');
    if (!button) {
      const box = dialog.getBoundingClientRect();
      if (event.target === dialog && (event.clientX < box.left || event.clientX > box.right ||
          event.clientY < box.top || event.clientY > box.bottom)) dialog.close();
      return;
    }
    const data = button.dataset;
    if ('dismiss' in data) dialog.close();
    if ('endNow' in data) { mode(true); reason.focus(); }
    if ('back' in data) { mode(false); grid.querySelector('[tabindex="0"]')?.focus(); }
    if (data.date) select(Date.parse(data.date),true);
    if (data.days) select(midnight(anchor) + Number(data.days) * day);
    if (data.step) {
      const date = new Date(shown);
      shown = Date.UTC(date.getUTCFullYear(),date.getUTCMonth()+Number(data.step),1);
      draw();
    }
  });
  time.addEventListener('input',update);
  reason.addEventListener('input', () => reason.setCustomValidity(''));

  async function saved(data) {
    const message = 'Trial ' + data.action.slice(6) + ' · ' + stamp.format(Date.parse(data.deadline)) +
      ' UTC. Customer email queued.';
    if (trigger.id === 'trial-extension') {
      const url = new URL(location.href);
      url.searchParams.delete('extend');
      url.hash = '';
      history.replaceState(null, '', url);
      const page = await fetch(url, {signal:AbortSignal.timeout(15000)});
      const area = new DOMParser().parseFromString(await page.text(),'text/html').querySelector('[data-billing-workspace]');
      if (!page.ok || page.redirected || !area) throw Error();
      document.querySelector('[data-billing-workspace]').replaceWith(area);
      window.initializePanelSelects?.(area);
      area.dispatchEvent(new Event('billing-workspace-updated',{bubbles:true}));
      area.querySelector('[data-billing-feedback]').textContent = message;
      trigger = area.querySelector('[data-trial-edit]');
    } else if (ending || trigger.dataset.active !== 'true') {
      // Reapply all server-side filters and pagination when a row changes lists.
      sessionStorage.setItem('trial-result',message);
      location.reload();
      return;
    } else {
      trigger.dataset.revision = data.revision;
      trigger.dataset.end = data.deadline;
      const row = trigger.closest('tr');
      const until = row.querySelector('[data-access-until]');
      if (until) until.textContent = 'Ends ' + stamp.format(Date.parse(data.deadline)) + ' UTC';
      const delivery = row.querySelector('[data-change-mail]');
      if (delivery) {
        delivery.hidden = false;
        delivery.textContent = 'Latest change email · Queued';
      }
      row.querySelector('[data-trial-result]').textContent = message;
    }
    dialog.close();
  }

  form.addEventListener('submit',async event => {
    event.preventDefault();
    if (saving) return;
    const change = update();
    if (submit.disabled) return;
    if (!reason.value.trim()) {
      reason.setCustomValidity('Enter a reason for this change.');
      reason.reportValidity();
      return;
    }
    saving = true;
    form.inert = true;
    submit.disabled = true;
    submit.textContent = 'Saving…';
    error.textContent = '';
    let committed = false;
    try {
      const response = await fetch(trigger.dataset.url, {method:'POST',credentials:'same-origin',
        signal:AbortSignal.timeout(20000),headers:{'Content-Type':'application/json',
          'X-CSRFToken':form.elements.csrfmiddlewaretoken.value},
        body:JSON.stringify({...change, reason:reason.value.trim(), expected_revision:trigger.dataset.revision})});
      if (response.redirected || !response.headers.get('content-type')?.includes('application/json')) throw Error();
      const data = await response.json();
      if (!response.ok) {
        error.textContent = data.detail || 'Check your owner access and refresh the page.';
        return;
      }
      committed = true;
      await saved(data);
    } catch {
      error.textContent = committed ? 'Trial saved and email queued. Refresh to see the new deadline.' :
        'Could not confirm this change. Refresh and check the current trial before retrying.';
    } finally {
      saving = false;
      form.inert = false;
      update();
      if (committed) submit.disabled = true;
    }
  });

  const direct = document.getElementById('trial-extension');
  if (direct && new URLSearchParams(location.search).get('extend') === 'trial') open(direct);
  const notice = sessionStorage.getItem('trial-result');
  if (notice) {
    sessionStorage.removeItem('trial-result');
    const feedback = document.createElement('p');
    feedback.className = 'notice';
    feedback.setAttribute('role','status');
    feedback.textContent = notice;
    document.querySelector('.customer-directory, #trial-results')?.before(feedback);
  }
})();
