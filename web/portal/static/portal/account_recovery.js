document.querySelectorAll('[data-recovery-check]').forEach(form => {
  form.addEventListener('submit', async event => {
    event.preventDefault();
    if (form.dataset.busy === 'true') return;
    form.dataset.busy = 'true';
    document.querySelector('#recovery-result')?.replaceChildren();
    const button = form.querySelector('button[type="submit"]');
    const result = form.querySelector('[data-recovery-result]');
    const original = button.textContent;
    button.disabled = true;
    button.textContent = 'Checking account…';
    result.hidden = false;
    result.className = 'notice';
    result.setAttribute('role', 'status');
    result.textContent = 'Checking the account with MT5. This may take up to a minute. No orders are being sent.';
    TradeHumCheckFeedback.show(button, result, 'pending', false);
    result.focus({preventScroll: true});
    const controller = new AbortController();
    const timeout = setTimeout(() => controller.abort(), 100000);
    try {
      const response = await fetch(form.getAttribute('action') || window.location.pathname, {method: 'POST', body: new FormData(form), credentials: 'same-origin',
        headers: {'X-Requested-With': 'XMLHttpRequest'}, signal: controller.signal});
      if (response.redirected || !response.headers.get('Content-Type')?.includes('application/json'))
        throw new Error('Your session may have expired. Sign in again, then reopen this account. No recovery result was confirmed.');
      const data = await response.json();
      if ((data.ok && !response.ok) || typeof data.ok !== 'boolean' || typeof data.message !== 'string' || typeof data.hint !== 'string')
        throw new Error('No recovery result was confirmed. Refresh this page to inspect the latest recorded result.');
      result.className = data.ok ? 'notice' : 'error';
      result.setAttribute('role', data.ok ? 'status' : 'alert');
      result.replaceChildren();
      const heading = document.createElement('strong'); heading.textContent = data.message;
      const explanation = document.createElement('p'); explanation.textContent = data.hint;
      result.append(heading, explanation);
      if (!data.ok && data.diagnostic) {
        const details = document.createElement('details'); const summary = document.createElement('summary');
        summary.textContent = 'Owner diagnostic details'; const code = document.createElement('code');
        code.textContent = data.diagnostic; details.append(summary, code); result.append(details);
      }
    } catch (error) {
      result.className = 'error'; result.setAttribute('role', 'alert');
      result.textContent = error.name === 'AbortError' ? 'The response timed out. The check may still be finishing; refresh this page before retrying. No result was confirmed.' :
        error instanceof TypeError ? 'The connection was interrupted. The check may have finished; refresh this page before retrying. No result was confirmed.' : error.message;
    } finally {
      clearTimeout(timeout); button.disabled = false; button.textContent = original; form.dataset.busy = 'false';
      TradeHumCheckFeedback.show(button, result, result.getAttribute('role') === 'alert' ? 'error' : 'success');
      result.focus({preventScroll: true});
    }
  });
});
