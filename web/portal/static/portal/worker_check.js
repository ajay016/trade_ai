(() => {
  const form = document.querySelector('[data-check-worker]');
  if (!form) return;
  const button = form.querySelector('button');
  const area = form.querySelector('[role="status"]');
  const original = button.textContent;
  function refreshDetails(fragment) {
    for (const selector of ['[data-release-status]', '[data-last-heartbeat]']) {
      const updated = fragment.querySelector(selector);
      if (updated) document.querySelector(selector)?.replaceWith(updated);
    }
  }
  function message(text, state) {
    const box = document.createElement('div');
    box.className = 'worker-check';
    box.dataset.state = state;
    const heading = document.createElement('strong');
    heading.textContent = text;
    box.append(heading);
    area.replaceChildren(box);
  }
  async function check(id) {
    if (button.disabled) return;
    button.disabled = true;
    button.textContent = 'Checking…';
    message('Checking worker connection…', 'pending');
    try {
      if (!id) {
        const data = new FormData(form);
        data.set(button.name, button.value);
        const response = await fetch(location.pathname, {method: 'POST', body: data,
          headers: {Accept: 'application/json'}, signal: AbortSignal.timeout(12000)});
        if (!response.ok || response.redirected) throw new Error();
        id = (await response.json()).check;
        if (!id) throw new Error();
      }
      const deadline = Date.now() + 130000;
      while (Date.now() < deadline) {
        const response = await fetch(location.pathname + '?check=' + encodeURIComponent(id),
          {cache:'no-store', signal: AbortSignal.timeout(10000)});
        if (response.status === 409) return message('This check was replaced. Start a new check.', 'warning');
        if (!response.ok || response.redirected) throw new Error();
        const fragment = new DOMParser().parseFromString(await response.text(), 'text/html');
        const result = fragment.querySelector('[data-worker-check]');
        if (!result || result.dataset.workerCheck !== id) throw new Error();
        if (result.dataset.state !== 'pending') {
          refreshDetails(fragment);
          area.replaceChildren(result);
          return;
        }
        if (!area.querySelector('[data-worker-check]')) area.replaceChildren(result);
        await new Promise(resolve => setTimeout(resolve, 2000));
      }
      message('The check timed out. Check the worker connection and try again.', 'expired');
    } catch {
      message('Could not confirm the result. Check your connection and sign-in, then try again.', 'warning');
    } finally {
      button.disabled = false;
      button.textContent = original;
      document.dispatchEvent(new Event('worker-check-finished'));
    }
  }
  form.addEventListener('submit', event => { event.preventDefault(); check(); });
  let watcher = 0;
  document.addEventListener('worker-update-issued', async event => {
    const serial = ++watcher;
    const deadline = Date.now() + 600000;
    const notice = event.target.querySelector('[role="status"]');
    const previousReport = document.querySelector('[data-release-status]')?.dataset.reportId;
    while (serial === watcher && Date.now() < deadline) {
      await new Promise(resolve => setTimeout(resolve, 5000));
      if (serial !== watcher || document.hidden) continue;
      try {
        const response = await fetch(location.pathname + '?release=1', {
          cache: 'no-store', signal: AbortSignal.timeout(8000)
        });
        if (!response.ok || response.redirected) break;
        const fragment = new DOMParser().parseFromString(await response.text(), 'text/html');
        if (serial !== watcher) return;
        const report = fragment.querySelector('[data-release-status]')?.dataset;
        refreshDetails(fragment);
        if (report?.releaseStatus === 'rollback' && report.reportId !== previousReport) {
          notice.className = 'worker-check';
          notice.dataset.state = 'warning';
          notice.textContent = 'The worker rolled back to its previous release. Keep assignments paused and check the worker connection.';
          return;
        }
        if (report?.releaseStatus === 'ready') {
          event.target.replaceWith(notice);
          notice.className = 'worker-check';
          notice.dataset.state = 'success';
          notice.textContent = 'Update confirmed. Checking the worker connection…';
          await check();
          notice.textContent = 'Update confirmed. Review the connection result above before resuming assignments.';
          return;
        }
      } catch { /* A short outage during restart can recover on the next poll. */ }
    }
    if (serial === watcher) {
      notice.className = 'worker-check';
      notice.dataset.state = 'warning';
      notice.textContent = 'Update not confirmed. Check the worker connection before requesting another command.';
    }
  });
  const pending = area.querySelector('[data-worker-check][data-state="pending"]');
  if (pending) check(pending.dataset.workerCheck);
})();
