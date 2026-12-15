(() => {
  const form = document.querySelector('[data-delete-form]');
  const status = document.querySelector('[data-delete-status]');
  const heading = document.querySelector('[data-delete-heading]');
  const messages = {
    removing: 'Account actions are locked while TradeHum removes the saved data. You can leave this page.',
    retrying: 'TradeHum could not finish removing the account. It will retry automatically. Account actions remain locked.',
    cleaning: 'Trading has stopped for this account. We’re finishing its removal from TradeHum.',
    files: 'We couldn’t finish removing this account yet. We’ll retry automatically.',
    ownership: 'Deletion paused. Please contact support to finish removing this account.',
    unavailable: 'Could not check progress. Open Accounts to check the latest status.'
  };
  let timer;
  let busy = false;
  let delay = 1000;

  function update(node, state) {
    const done = state === 'removed';
    node.dataset.state = state;
    const title = done ? 'Account deleted.' : state === 'ownership' ? 'Cleanup needs attention' :
      state === 'unavailable' ? 'Status unavailable' : 'Deletion in progress';
    if (node === status) {
      heading.textContent = title;
      node.querySelector('strong').textContent = done ? 'Cleanup complete' :
        state === 'unavailable' ? 'Deletion status could not be confirmed' : 'Account actions are disabled';
      node.querySelector('p').textContent = done ?
        'TradeHum removed this account. Trades and orders at your broker are unchanged.' : messages[state];
    } else {
      let detail = node.querySelector('[data-progress-text]');
      if (!detail) {
        const name = node.querySelector('strong, h2');
        detail = document.createElement('p');
        detail.dataset.progressText = '';
        node.replaceChildren(...[node.closest('.broker-card') ? null : name, detail, node.querySelector('a')].filter(Boolean));
      }
      detail.textContent = done ? 'Account deleted.' : messages[state];
    }
    if (done) delete node.dataset.terminalCleanup;
  }

  function schedule() {
    clearTimeout(timer);
    if (!busy && !document.hidden && document.querySelector('[data-terminal-cleanup]')) {
      timer = setTimeout(poll, delay);
    }
  }

  async function request(url, options = {}) {
    const controller = new AbortController();
    const timeout = setTimeout(() => controller.abort(), 10000);
    try {
      const response = await fetch(url, {
        credentials: 'same-origin', cache: 'no-store', signal: controller.signal, ...options
      });
      if (response.redirected || !response.headers.get('content-type')?.includes('application/json')) throw Error();
      const data = await response.json();
      if (!response.ok && !data.error) throw Error();
      return data;
    } finally {
      clearTimeout(timeout);
    }
  }

  function restore(message) {
    delete status.dataset.terminalCleanup;
    status.hidden = true;
    const alert = document.querySelector('[data-delete-alert]');
    alert.querySelector('p').textContent = message;
    alert.hidden = false;
    heading.textContent = 'Confirm account deletion';
    document.querySelector('[data-delete-info]').hidden = false;
    form.hidden = false;
    form.elements.confirmation.readOnly = false;
    form.elements.confirmation.dispatchEvent(new Event('input'));
  }

  async function poll() {
    if (busy || document.hidden) return;
    const nodes = Array.from(document.querySelectorAll('[data-terminal-cleanup]'));
    if (!nodes.length) return;
    busy = true;
    const ids = [...new Set(nodes.map(node => node.dataset.terminalCleanup))];
    let refreshCards = false;
    try {
      for (let i = 0; i < ids.length; i += 100) {
        const batch = ids.slice(i, i + 100);
        const query = new URLSearchParams(batch.map(id => ['account', id]));
        const states = await request('/accounts/removals/?' + query);
        for (const node of nodes) {
          const id = node.dataset.terminalCleanup;
          if (!batch.includes(id)) continue;
          const state = states[id] || 'removed';
          if (state === 'removed' && node.closest('.broker-card')) refreshCards = true;
          if (state === 'active' && node === status && form) {
            restore('The deletion request was not confirmed. Check the name and try again.');
          } else {
            update(node, state === 'active' ? 'unavailable' : state);
          }
        }
      }
    } catch {
      nodes.filter(n => n.dataset.terminalCleanup).forEach(n => update(n, 'unavailable'));
    } finally {
      busy = false;
      if (refreshCards) document.dispatchEvent(new Event('tradehum:removed'));
      delay = Math.min(delay * 2, 30000);
      schedule();
    }
  }

  document.addEventListener('visibilitychange', schedule);
  document.addEventListener('tradehum:removal', schedule);
  window.addEventListener('pageshow', schedule);
  if (status && !status.hidden) status.dataset.terminalCleanup = status.dataset.id;
  schedule();
  if (!form) return;
  const name = document.getElementById('delete-name').textContent;
  const field = form.elements.confirmation;
  const button = form.querySelector('button[type=submit]');
  const error = document.getElementById('delete-error');
  function validate() {
    const value = field.value;
    button.disabled = form.hidden || value !== name;
    error.hidden = name.startsWith(value) && document.activeElement === field || !value || !button.disabled;
    const hint = document.querySelector('[data-name-match]');
    if (hint) hint.textContent = !button.disabled ? 'Name matches. You can now delete this account.' :
      value && error.hidden ? 'Keep typing the full account name.' : '';
    field.setAttribute('aria-invalid', String(!error.hidden));
  }
  field.addEventListener('input', validate);
  field.addEventListener('blur', validate);
  form.addEventListener('submit', async event => {
    event.preventDefault();
    if (field.value !== name || form.hidden) return;
    button.disabled = true;
    field.readOnly = true;
    form.hidden = true;
    document.querySelector('[data-delete-info]').hidden = true;
    document.querySelector('[data-delete-alert]').hidden = true;
    heading.textContent = 'Deleting ' + name;
    status.hidden = false;
    try {
      const data = await request(form.action, {
        method: 'POST', body: new FormData(form), headers: {'X-Requested-With': 'XMLHttpRequest'}
      });
      if (data.error) return restore(data.error);
    } catch {
      // The server may have committed even if the response was lost. Read status
      // before enabling another submission. Never automatically repeat the POST.
      update(status, 'unavailable');
    }
    status.dataset.terminalCleanup = status.dataset.id;
    delay = 1000;
    schedule();
  });
  validate();
})();
