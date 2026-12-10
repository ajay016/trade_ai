function tradeFeedback(form) {
  const notice = form.querySelector('.trade-notice');
  const output = notice.querySelector('output');
  const dismiss = notice.querySelector('button');
  dismiss.addEventListener('click', async () => {
    form.querySelector('button[type="submit"]').focus();
    notice.classList.add('is-closing');
    await Promise.allSettled(notice.getAnimations().map(animation => animation.finished));
    if (notice.classList.contains('is-closing')) notice.hidden = true;
  });
  return (tone, text) => {
    if (!notice.hidden && notice.dataset.tone === tone && output.textContent === text) return;
    notice.classList.remove('is-closing');
    notice.dataset.tone = tone;
    notice.hidden = false;
    dismiss.hidden = tone === 'pending';
    output.textContent = text;
  };
}

const permissionForm = document.querySelector('[data-entry-permission]');
if (permissionForm) {
  const button = permissionForm.querySelector('button[type="submit"]');
  const status = document.querySelector('[data-entry-status]');
  const feedback = tradeFeedback(permissionForm);
  button.disabled = false;
  permissionForm.addEventListener('submit', async event => {
    event.preventDefault();
    if (button.disabled) return;
    button.disabled = true;
    feedback('pending', 'Updating entry permissions…');
    try {
      const response = await fetch(location.pathname, { method: 'POST', body: new FormData(permissionForm) });
      const data = await response.json();
      if (typeof data.entries_blocked === 'boolean') {
        status.textContent = data.entries_blocked ? 'Stopped' : 'Allowed';
        status.dataset.stopped = String(data.entries_blocked);
        permissionForm.elements.stop_epoch.value = data.stop_epoch;
        permissionForm.elements.target.value = data.entries_blocked ? 'resume_entries' : 'stop_entries';
        button.textContent = data.entries_blocked ? 'Resume new entries' : 'Stop all new entries';
        button.classList.toggle('danger', !data.entries_blocked);
        permissionForm.elements.confirmed.checked = false;
      }
      if (!response.ok) feedback('error', data.error || 'Could not change entry permissions.');
      else if (typeof data.entries_blocked === 'boolean') {
        feedback('success', data.entries_blocked ? 'New entries stopped.' : 'New entries resumed for eligible accounts.');
      } else throw Error();
    } catch {
      feedback('error', 'Could not confirm the change. Retry to check the same request.');
    } finally {
      button.disabled = false;
    }
  });
}

for (const form of document.querySelectorAll('[data-trade-control]')) {
  const message = tradeFeedback(form);
  const button = form.querySelector('button[type=submit]');
  let batch = form.dataset.batch;
  let timer;
  let generation = 0;
  const details = form.parentElement.querySelector('[data-command-details]');
  let detailPage = 1;
  async function loadDetails(page) {
    if (!batch || details.hidden) return;
    const url = new URL(location.href);
    url.search = new URLSearchParams({batch, details: '1', page});
    const note = details.querySelector('span');
    try {
      const response = await fetch(url);
      if (!response.ok) throw Error();
      const data = await response.json();
      if (batch !== url.searchParams.get('batch')) return;
      details.querySelector('ul').replaceChildren(...data.items.map(item => {
        const li = document.createElement('li');
        const labels = {queued: 'Waiting for worker', dispatching: 'In progress',
          failed: 'Could not complete', uncertain: 'Waiting for broker evidence',
          acknowledged: 'Some targets had already left the market'};
        li.textContent = item.account + ' · ' + (labels[item.state] || item.state);
        return li;
      }));
      detailPage = data.page;
      details.querySelector('[data-previous]').disabled = detailPage <= 1;
      details.querySelector('[data-next]').disabled = detailPage >= data.pages;
      note.textContent = 'Page ' + detailPage + ' of ' + data.pages;
    } catch { note.textContent = 'Account details could not be loaded.'; }
  }
  details.addEventListener('toggle', () => { if (details.open) loadDetails(1); });
  details.querySelector('[data-previous]').onclick = () => loadDetails(detailPage - 1);
  details.querySelector('[data-next]').onclick = () => loadDetails(detailPage + 1);

  function show(result) {
    batch = result.batch;
    const c = result.counts;
    details.hidden = !(c.pending || c.failed || c.partial || c.already_gone);
    if (details.open && !details.hidden) loadDetails(detailPage);
    const results = form.parentElement.querySelector('.trade-results');
    results.hidden = false;
    results.querySelector('[data-effects]').textContent = result.effects;
    for (const stat of results.querySelectorAll('[data-count]')) stat.textContent = c[stat.dataset.count];
    if (c.pending) message('pending', 'Request recorded. Waiting for account results.');
    else if (c.failed || c.partial) message('error', 'Some accounts need attention. Review the account results below.');
    else if (result.effects) {
      const action = form.elements.target.value === 'positions' ? 'Trades closed' : 'Limit orders canceled';
      message('success', action + ': ' + result.effects + '.');
    } else message('info', 'No matching trades or orders remained to process.');
    button.disabled = c.pending > 0;
    if (c.pending) timer = setTimeout(poll, 2500);
  }

  async function poll() {
    const current = generation;
    try {
      const url = new URL(location.href);
      url.searchParams.set('batch', batch);
      const response = await fetch(url, {headers: {Accept: 'application/json'}});
      if (!response.ok) throw Error();
      const data = await response.json();
      if (current === generation) show(data);
    } catch {
      if (current !== generation) return;
      message('pending', 'Status unavailable. Checking again automatically…');
      timer = setTimeout(poll, 5000);
    }
  }

  form.addEventListener('submit', async event => {
    event.preventDefault();
    if (button.disabled) return;
    ++generation;
    clearTimeout(timer);
    button.disabled = true;
    message('pending', 'Submitting request…');
    try {
      const response = await fetch(location.pathname, {method: 'POST', body: new FormData(form)});
      const data = await response.json();
      if (!response.ok) {
        message('error', data.error || 'Request could not be submitted.');
        button.disabled = false;
        return;
      }
      form.reset();
      form.elements.request_id.value = crypto.randomUUID();
      show(data);
    } catch {
      message('error', 'Could not confirm the request. Retry to check the same request.');
      button.disabled = false;
    }
  });
  if (batch) { button.disabled = true; poll(); }
  else button.disabled = false;
}

const groupForm = document.querySelector('[data-group-size]');
if (groupForm) {
  const feedback = tradeFeedback(groupForm);
  const save = groupForm.querySelector('[type=submit]');
  groupForm.addEventListener('submit', async event => {
    event.preventDefault();
    if (save.disabled) return;
    save.disabled = true;
    try {
      const response = await fetch(location.pathname, {method: 'POST', body: new FormData(groupForm)});
      const result = await response.json();
      if ([2, 3].includes(result.size)) {
        groupForm.elements.namedItem('size').value = result.size;
        groupForm.elements.previous.value = result.size;
      }
      if (!response.ok) throw new Error(result.error);
      feedback('success', 'Saved. New groups will use the ' + result.size + '-trade rule.');
    } catch (error) {
      feedback('error', error.message || 'Could not confirm the group size.');
    } finally {
      save.disabled = false;
    }
  });
}
