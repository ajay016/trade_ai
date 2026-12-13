(() => {
  const dialog = document.querySelector('#trial-review');
  const form = dialog.querySelector('form');
  const servers = form.elements.server;
  const approve = form.querySelector('[value=approve]');
  const result = dialog.querySelector('[data-result]');
  const search = form.querySelector('[data-host-search]');
  const more = form.querySelector('[data-more]');
  const distribution = form.querySelector('[data-distribution]');
  const single = form.querySelector('[data-single]');
  const splitAction = distribution.querySelector('[value=split]');
  let review = 0, lookup = 0, nextPage = null, serverUrl, timer;
  async function loadServers(page = 1) {
    const sequence = ++lookup;
    const url = new URL(serverUrl, location.origin);
    url.searchParams.set('q', search.value.trim());
    url.searchParams.set('page', page);
    if (page === 1) {
      servers.replaceChildren(new Option('Automatic · earliest eligible server', ''));
      distribution.hidden = true;
      single.hidden = false;
      approve.hidden = false;
      servers.onchange();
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
      for (const host of data.servers) servers.add(new Option(host.name + ' · ' + host.free + ' free', host.id));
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
      }
      feedback(!data.servers.length && !data.split ? 'No eligible servers match this search.' : '');
    } catch {
      if (sequence === lookup) feedback('Available servers could not be loaded. Reopen this review to retry.', true);
    }
  }
  search.oninput = () => { ++lookup; clearTimeout(timer); timer = setTimeout(() => loadServers(), 200); };
  more.onclick = () => loadServers(nextPage);
  dialog.onclose = () => { ++review; ++lookup; clearTimeout(timer); };
  function feedback(text, failed = false) {
    result.textContent = text;
    result.setAttribute('role', failed ? 'alert' : 'status');
    result.className = failed ? 'form-error' : 'form-success';
  }
  dialog.querySelector('[data-close]').onclick = () => dialog.close();
  servers.onchange = () => { approve.textContent = servers.value ? 'Approve on selected server' : 'Approve & auto-assign'; };
  document.addEventListener('click', async event => {
    const button = event.target.closest('button[data-review]');
    if (!button) return;
    ++review;
    clearTimeout(timer);
    search.value = '';
    serverUrl = button.dataset.servers;
    dialog.querySelector('[data-customer]').textContent = button.dataset.review;
    form.setAttribute('action', button.dataset.decision);
    servers.replaceChildren(new Option('Automatic · earliest eligible server', ''));
    servers.onchange();
    form.hidden = false;
    feedback('');
    dialog.showModal();
    loadServers();
  });
  form.onsubmit = async event => {
    event.preventDefault();
    if (!event.submitter) return;
    const sequence = ++review;
    ++lookup;
    clearTimeout(timer);
    const body = new FormData(form);
    body.set('action', event.submitter.value);
    if (event.submitter.value === 'split') {
      if (distribution.hidden || splitAction.hidden) return;
      body.set('action', 'approve');
      body.set('split_token', distribution.dataset.approval);
    }
    const buttons = [...form.querySelectorAll('button')];
    buttons.forEach(button => button.disabled = true);
    try {
      const response = await fetch(form.getAttribute('action'), {method:'POST', body});
      if (!response.headers.get('content-type')?.includes('application/json')) throw Error('The request could not be confirmed. Check that you are signed in and reopen the review.');
      const data = await response.json();
      if (!response.ok) throw Error(data.error || 'The request could not be updated.');
      document.querySelectorAll('[data-trial-count]').forEach(el => el.textContent = data.pending);
      if (sequence === review) { form.hidden = true; feedback(data.message); }
      const updated = await fetch(location.href);
      if (!updated.ok) throw Error(data.message + ' Refresh the list to see the latest requests.');
      const section = new DOMParser().parseFromString(await updated.text(), 'text/html').querySelector('#trial-results');
      if (section) document.querySelector('#trial-results').replaceWith(section);
    } catch (error) {
      if (sequence === review) feedback(error.message || 'Connection interrupted. Reopen the request to check its status.', true);
    } finally { buttons.forEach(button => button.disabled = false); }
  };
})();
