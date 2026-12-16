(() => {
  const notice = document.querySelector('[data-process-monitor]');
  const table = document.querySelector('[data-process-table]');
  if (!notice || !table) return;
  const normal = notice.textContent;
  const manual = document.querySelector('[data-check-worker] button');
  let timer, active;

  function replace(fragment, selector) {
    const current = document.querySelector(selector);
    const next = fragment.querySelector(selector);
    if (current && next && !current.isEqualNode(next)) current.replaceWith(next);
  }

  function update(fragment) {
    const next = fragment.querySelector('[data-process-table]');
    if (!next) throw new Error('Missing terminal inventory');
    if (!table.isEqualNode(next)) {
      const scroll = table.querySelector('.table-scroll');
      const focused = table.contains(document.activeElement) && document.activeElement.getAttribute('href');
      table.replaceChildren(...next.childNodes);
      if (scroll) table.querySelector('.table-scroll').scrollLeft = scroll.scrollLeft;
      if (focused) {
        [...table.querySelectorAll('a')].find(link => link.getAttribute('href') === focused)
          ?.focus({preventScroll: true});
      }
    }
    for (const selector of ['[data-admission]', '[data-last-heartbeat]', '[data-worker-check]']) {
      replace(fragment, selector);
    }
    const summary = fragment.querySelector('.capacity-summary');
    if (summary) {
      const oldCleanup = document.getElementById('terminal-cleanup');
      const cleanup = fragment.querySelector('#terminal-cleanup');
      if (cleanup && !oldCleanup) document.querySelector('.capacity-summary').after(cleanup);
      else if (!cleanup) oldCleanup?.remove();
      else replace(fragment, '#terminal-cleanup');
      replace(fragment, '.capacity-summary');
    }
    const waiting = !!table.querySelector('[data-process-pending]');
    const text = waiting ? 'Checking Windows processes…' : normal;
    if (notice.textContent !== text) notice.textContent = text;
    return waiting ? 2500 : 10000;
  }

  async function refresh() {
    if (document.hidden || active || manual?.disabled) return;
    const controller = new AbortController();
    active = controller;
    let delay = 15000;
    try {
      const response = await fetch(location.pathname + location.search, {
        method: 'POST', cache: 'no-store', redirect: 'error',
        body: new URLSearchParams({action: 'refresh-processes', csrfmiddlewaretoken: notice.dataset.processMonitor}),
        signal: AbortSignal.any([controller.signal, AbortSignal.timeout(12000)])
      });
      if (!response.ok) throw new Error('Process update unavailable');
      const fragment = new DOMParser().parseFromString(await response.text(), 'text/html');
      if (!controller.signal.aborted && !manual?.disabled) delay = update(fragment);
    } catch {
      if (!controller.signal.aborted) {
        table.querySelectorAll('[data-process-cell]').forEach(cell => { cell.textContent = 'Unknown'; });
        notice.textContent = 'Windows process status is unavailable. Retrying automatically…';
      }
    } finally {
      if (active === controller) {
        active = null;
        if (!document.hidden) timer = setTimeout(refresh, delay);
      }
    }
  }

  function restart() {
    clearTimeout(timer);
    active?.abort();
    active = null;
    refresh();
  }
  document.addEventListener('visibilitychange', restart);
  document.addEventListener('worker-check-finished', restart);
  window.addEventListener('online', restart);
  restart();
})();
