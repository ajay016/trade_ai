(() => {
  const dialog = document.querySelector('#trial-review');
  const form = dialog.querySelector('form');
  const servers = form.elements.server;
  const approve = form.querySelector('[value=approve]');
  const result = dialog.querySelector('[data-result]');
  const $ = window.jQuery;
  const options = form.querySelector('[data-options]');
  const more = form.querySelector('[data-more]');
  const distribution = form.querySelector('[data-distribution]');
  const single = form.querySelector('[data-single]');
  const splitAction = distribution.querySelector('[value=split]');
  const automatic = 'Automatic · first available';
  let review = 0, lookup = 0, nextPage = null, serverUrl, pickerVersion = 0;
  const choices = new Map();
  function resetPicker() {
    ++pickerVersion;
    if (servers.classList.contains('select2-hidden-accessible')) $(servers).select2('destroy');
    dialog.style.removeProperty('--picker-top');
    choices.clear();
    servers.replaceChildren(new Option(automatic, ''));
    servers.disabled = approve.disabled = true;
    single.querySelector('[data-assignment]').textContent = 'Windows server';
    single.querySelector('[data-host-code]').textContent = 'Checking availability…';
    single.querySelector('[data-free]').textContent = '';
    approve.textContent = 'Approve & auto-assign';
  }
  function showAssignment() {
    const host = choices.get(servers.value);
    single.querySelector('[data-assignment]').textContent = servers.value ? 'Selected Windows server' : 'Automatic assignment';
    single.querySelector('[data-host-code]').textContent = host ? host.code : 'No server available';
    single.querySelector('[data-free]').textContent = host ? freeLabel(host) : '';
    approve.disabled = !host;
    approve.textContent = servers.value ? 'Approve on selected server' : 'Approve & auto-assign';
  }
  const freeLabel = host => host.free + (host.free === 1 ? ' slot free' : ' slots free');
  function optionFor(host) {
    choices.set(host.id, host);
    return {id:host.id, text:host.code + ' · ' + freeLabel(host)};
  }
  function setupPicker(data) {
    if (data.servers.length) choices.set('', data.servers[0]);
    for (const host of data.servers) {
      const item = optionFor(host);
      servers.add(new Option(item.text, item.id));
    }
    servers.disabled = !data.servers.length;
    showAssignment();
    if (servers.disabled || !($?.fn.select2)) return;
    const config = {
      width:'100%', dropdownParent:$(options),
      minimumResultsForSearch:data.servers.length > 6 || data.next ? 0 : Infinity,
      matcher(params, item) {
        const term = (params.term || '').trim().toLowerCase();
        const host = choices.get(item.id);
        if (!term) return item;
        return item.id && host && (host.code + ' ' + host.name).toLowerCase().includes(term) ? item : null;
      }
    };
    if (data.next) {
      // Let Select2 page through the full eligible fleet instead of filtering page one.
      const current = pickerVersion;
      config.ajax = {
        url:serverUrl, dataType:'json', delay:200,
        data:params => ({q:params.term || '', page:params.page || 1}),
        processResults(payload, params) {
          if (current !== pickerVersion) return {results:[]};
          const results = payload.servers.map(optionFor);
          if (!params.term && !(params.page > 1)) results.unshift({id:'', text:automatic});
          return {results, pagination:{more:Boolean(payload.next)}};
        }
      };
      more.hidden = true;
    }
    $(servers).select2(config);
  }
  async function loadServers(page = 1) {
    const sequence = ++lookup;
    const url = new URL(serverUrl, location.origin);
    url.searchParams.set('page', page);
    if (page === 1) {
      resetPicker();
      distribution.hidden = true;
      single.hidden = false;
      approve.hidden = false;
    }
    more.hidden = true;
    try {
      const response = await fetch(url);
      if (!response.ok) throw Error();
      const data = await response.json();
      if (sequence !== lookup) return;
      if (page > 1 && (Boolean(data.split) !== !distribution.hidden ||
          (data.split && data.split.token !== distribution.dataset.approval))) {
        return loadServers();
      }
      nextPage = data.next;
      more.hidden = !nextPage;
      if (data.split) {
        distribution.dataset.approval = data.split.token;
        nextPage = data.split.next;
        more.hidden = !nextPage;
        const list = distribution.querySelector('[data-layout]');
        if (page === 1) list.replaceChildren();
        list.append(...data.split.servers.map(host => {
          const li = document.createElement('li');
          li.textContent = host.label + ' (' + host.name + ') · ' + host.slots + (host.slots === 1 ? ' slot' : ' slots');
          return li;
        }));
        splitAction.hidden = Boolean(nextPage);
        distribution.querySelector('[data-progress]').textContent = list.childElementCount + ' of ' + data.split.count + ' servers shown';
        distribution.hidden = false;
        single.hidden = true;
        approve.hidden = true;
      } else if (page === 1) {
        setupPicker(data);
      } else {
        for (const host of data.servers) {
          const item = optionFor(host);
          servers.add(new Option(item.text, item.id));
        }
      }
      const unavailable = !data.servers.length && !data.split;
      feedback(unavailable ? 'No Windows server has enough free slots. This request is still pending.' : '', unavailable);
    } catch {
      if (sequence !== lookup) return;
      single.querySelector('[data-host-code]').textContent = 'Availability unknown';
      feedback('Available servers could not be loaded. Reopen this review to retry.', true);
    }
  }
  more.onclick = () => loadServers(nextPage);
  dialog.onclose = () => { ++review; ++lookup; resetPicker(); };
  if ($?.fn.select2) {
    $(servers).on('change', showAssignment).on('select2:opening', () => {
      // Select2 opens on pointer down. Keep the field still so releasing the
      // pointer cannot pick a result as the centered dialog grows.
      dialog.style.setProperty('--picker-top', dialog.offsetTop + 'px');
    }).on('select2:close', () => dialog.style.removeProperty('--picker-top')).on('select2:open', () => {
      const search = options.querySelector('input');
      if (search) {
        search.setAttribute('aria-label', 'Search Windows servers');
        search.placeholder = 'Search by server ID or label';
      }
    });
  } else servers.onchange = showAssignment;
  function feedback(text, failed = false) {
    result.textContent = text;
    result.setAttribute('role', failed ? 'alert' : 'status');
    result.className = failed ? 'form-error' : 'form-success';
  }
  dialog.querySelector('[data-close]').onclick = () => dialog.close();
  document.addEventListener('click', async event => {
    const button = event.target.closest('button[data-review]');
    if (!button) return;
    ++review;
    form.querySelectorAll('button').forEach(button => button.disabled = false);
    form.querySelector('[data-plan-summary]').textContent = button.dataset.plan;
    serverUrl = button.dataset.servers;
    dialog.querySelector('[data-customer]').textContent = button.dataset.review;
    form.setAttribute('action', button.dataset.decision);
    form.hidden = false;
    feedback('');
    dialog.showModal();
    loadServers();
  });
  form.onsubmit = async event => {
    event.preventDefault();
    if (!event.submitter || event.submitter.disabled) return;
    const sequence = ++review;
    ++lookup;
    const body = new FormData(form);
    body.set('action', event.submitter.value);
    if (event.submitter.value === 'split') {
      if (distribution.hidden || splitAction.hidden) return;
      body.set('action', 'approve');
      body.set('split_token', distribution.dataset.approval);
    }
    const buttons = [...form.querySelectorAll('button:enabled,select:enabled')];
    buttons.forEach(button => button.disabled = true);
    try {
      const response = await fetch(form.getAttribute('action'), {method:'POST', body});
      if (!response.headers.get('content-type')?.includes('application/json')) throw Error('The request could not be confirmed. Check that you are signed in and reopen the review.');
      const data = await response.json();
      if (!response.ok) throw Error(data.error || 'The request could not be updated.');
      document.dispatchEvent(new CustomEvent('trial-queue-updated', {detail: data.pending}));
      if (sequence === review) { form.hidden = true; feedback(data.message); }
      const updated = await fetch(location.href);
      if (!updated.ok) throw Error(data.message + ' Refresh the list to see the latest requests.');
      const section = new DOMParser().parseFromString(await updated.text(), 'text/html').querySelector('#trial-results');
      if (section) document.querySelector('#trial-results').replaceWith(section);
    } catch (error) {
      if (sequence === review) feedback(error.message || 'Connection interrupted. Reopen the request to check its status.', true);
    } finally {
      if (sequence === review) buttons.forEach(button => button.disabled = false);
    }
  };
})();
