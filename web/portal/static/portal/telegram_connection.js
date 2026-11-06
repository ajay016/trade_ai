(() => {
  const panel = document.querySelector('[data-telegram-login]');
  if (!panel) return;
  const pending = {
    send: 'Requesting code…', code: 'Verifying code…', password: 'Verifying password…',
    check: 'Checking Telegram…', reset: 'Resetting sign-in…',
  };
  panel.addEventListener('submit', async event => {
    event.preventDefault();
    if (panel.getAttribute('aria-busy') === 'true') return;
    const form = event.target;
    const button = event.submitter || form.querySelector('button');
    const action = button.value;
    const body = new FormData(form);
    body.set('action', action);
    const label = button.textContent;
    const controls = panel.querySelectorAll('button');
    const fields = panel.querySelector('[data-telegram-fields]');
    const input = fields.querySelector('input[name="value"]');
    panel.setAttribute('aria-busy', 'true');
    controls.forEach(control => { control.disabled = true; });
    button.textContent = pending[action];
    const notice = fields.querySelector('[role="status"]');
    notice.textContent = pending[action];
    try {
      const response = await fetch(location.pathname, {
        method: 'POST', body, credentials: 'same-origin',
        headers: {'X-Requested-With': 'XMLHttpRequest'}, cache: 'no-store',
      });
      if (response.redirected && new URL(response.url).pathname === '/login/') {
        notice.textContent = 'Your owner session expired. ';
        const link = document.createElement('a');
        link.href = '/login/';
        link.textContent = 'Sign in again';
        notice.append(link);
        return;
      }
      if (!response.ok) {
        notice.textContent = response.status === 403
          ? 'Access could not be verified. Reopen this page from your owner dashboard.'
          : 'This sign-in step could not be completed. Check connection before trying again.';
        return;
      }
      const html = new DOMParser().parseFromString(await response.text(), 'text/html');
      const next = html.querySelector('[data-telegram-fields]');
      if (!next) throw new Error('Unexpected response');
      const nextInput = next.querySelector('input[name="value"]');
      if (input && nextInput && next.dataset.stage === fields.dataset.stage &&
          (action === 'check' || (action === 'send' && next.dataset.stage === 'phone'))) {
        nextInput.value = input.value;
      }
      fields.replaceWith(next);
      if (action !== 'check' && nextInput && next.dataset.stage !== 'phone') {
        nextInput.focus();
      } else {
        const result = next.querySelector('[role="status"]');
        result.tabIndex = -1;
        result.focus();
      }
    } catch {
      notice.textContent = 'The website could not confirm the result. Check connection before requesting another code.';
    } finally {
      panel.removeAttribute('aria-busy');
      controls.forEach(control => { control.disabled = false; });
      button.textContent = label;
    }
  });
})();
