document.addEventListener('submit', async event => {
  const form = event.target.closest('[data-verification-send]');
  if (!form) return;
  event.preventDefault();
  const cell = form.closest('[data-verification-cell]');
  if (cell.dataset.busy === 'true') return;
  const button = form.querySelector('button');
  const label = button.textContent;
  cell.dataset.busy = 'true'; button.disabled = true; button.textContent = 'Sending…';
  const report = (text, failed) => {
    cell.querySelector('[data-send-result]')?.remove();
    const message = document.createElement('p'); message.dataset.sendResult = '';
    message.setAttribute('role', failed ? 'alert' : 'status');
    message.className = failed ? 'error' : 'notice'; message.textContent = text;
    cell.append(message);
  };
  try {
    const response = await fetch(form.action, {method:'POST', body:new FormData(form),
      headers:{'X-Requested-With':'XMLHttpRequest'}, credentials:'same-origin'});
    const data = await response.json();
    if (data.html) cell.innerHTML = data.html;
    report(data.detail || 'The request could not be completed. Please try again.', !response.ok);
  } catch (_) {
    report('The send result could not be confirmed. Refresh this page to check its status before resending.', true);
  } finally {
    cell.dataset.busy = 'false'; button.disabled = false; button.textContent = label;
  }
});
