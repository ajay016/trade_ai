(() => {
  function show(control, message, tone, dismissible = true) {
    let box = control.previousElementSibling;
    if (!box?.matches('.check-feedback')) {
      box = document.createElement('div');
      box.className = 'check-feedback';
      box.innerHTML = '<div><div class="check-feedback-body"><div data-check-message aria-live="polite" aria-atomic="true"></div><button type="button" aria-label="Dismiss check result">×</button></div></div>';
      control.before(box);
      box.querySelector('.check-feedback-body > button').addEventListener('click', () => {
        box.classList.remove('is-open');
        box.inert = true;
        if (!control.disabled) control.focus({preventScroll: true});
        else box.closest('form')?.parentElement?.querySelector('button:not(:disabled), a[href]')?.focus({preventScroll: true});
      });
      box.getBoundingClientRect(); // Establish the collapsed size before revealing the result.
    }
    box.inert = false;
    box.dataset.tone = tone;
    const content = box.querySelector('[data-check-message]');
    // Some checks return a live region containing detailed, accessible diagnostics.
    const ownsAnnouncement = message instanceof Element &&
      (message.matches('[aria-live], [role=alert], [role=status]') || message.querySelector('[aria-live], [role=alert], [role=status]'));
    if (ownsAnnouncement) {
      content.removeAttribute('role');
      content.removeAttribute('aria-live');
    } else {
      content.setAttribute('role', tone === 'error' ? 'alert' : 'status');
      content.setAttribute('aria-live', tone === 'error' ? 'assertive' : 'polite');
    }
    if (message instanceof Element) {
      if (content.firstChild !== message) content.replaceChildren(message);
    } else content.textContent = message;
    box.querySelector('.check-feedback-body > button').hidden = !dismissible;
    box.classList.add('is-open');
  }
  window.TradeHumCheckFeedback = {show};

  async function run(control, form) {
    const owner = form || control;
    if (owner.getAttribute('aria-busy') === 'true') return;
    const body = form ? new FormData(form) : null;
    if (body && control.name) body.set(control.name, control.value);
    owner.setAttribute('aria-busy', 'true');
    control.disabled = true;
    show(control, 'Checking…', 'pending', false);
    try {
      const response = await fetch(form ? form.getAttribute('action') || location.href : control.href, {
        method: form ? 'POST' : 'GET', body, credentials: 'same-origin', cache: 'no-store',
        headers: {'X-Requested-With':'XMLHttpRequest'}
      });
      if (response.redirected) throw new Error('Check your sign-in and access to this page, then try again.');
      const json = response.headers.get('Content-Type')?.includes('application/json');
      const data = json ? await response.json() : {};
      const fragment = control.dataset.checkFragment || form?.dataset.checkFragment;
      if (!response.ok) {
        const error = data.html && new DOMParser().parseFromString(data.html, 'text/html').querySelector('.error')?.textContent;
        throw new Error(data.error || data.detail || data.message || error || (response.status === 403 ? 'Check your sign-in and access to this page, then try again.' : 'The check could not be completed. Try again.'));
      }
      if (fragment) {
        let html = data.html;
        if (!html && json) {
          const fresh = await fetch(location.href, {cache:'no-store', credentials:'same-origin'});
          if (!fresh.ok || fresh.redirected) throw new Error('The check finished, but the updated status could not be displayed.');
          html = await fresh.text();
        }
        const doc = new DOMParser().parseFromString(html || await response.text(), 'text/html');
        const source = doc.querySelector(fragment);
        const current = document.querySelector(fragment);
        if (!source || !current) throw new Error('The updated status could not be displayed. Try again.');
        current.replaceWith(source);
        const byAction = control.name && control.value && source.querySelector('button[name="'+CSS.escape(control.name)+'"][value="'+CSS.escape(control.value)+'"]');
        control = byAction || source.querySelector('[data-inline-check], [data-check-refresh]') || source.querySelector('.button,button') || source.lastElementChild;
        if (control?.tagName === 'FORM') control = control.querySelector('button[type=submit],button');
      } else if (!json) throw new Error('The server could not confirm this check. Try again.');
      const text = [data.message || data.detail || 'Status refreshed.', data.hint].filter(Boolean).join(' ');
      const failedTone = data.tone === 'warning' ? 'warning' : 'error';
      show(control, text, data.ok === false ? failedTone : 'success');
      if (form?.hasAttribute('data-partner-recheck')) await refreshAutomationCards();
    } catch (error) {
      show(control, error instanceof TypeError ? 'Could not reach the server. Try again.' : error.message, 'error');
    } finally {
      owner.removeAttribute('aria-busy');
      control.disabled = form?.dataset.eligible === 'false';
    }
  }
  document.addEventListener('submit', event => {
    const form = event.target;
    const control = event.submitter || form.querySelector('button[type=submit],button');
    if (!control || !(form.hasAttribute('data-inline-check') || control.hasAttribute('data-inline-check'))) return;
    event.preventDefault();
    run(control, form);
  });
  document.addEventListener('click', event => {
    const link = event.target.closest('a[data-check-refresh]');
    if (!link || event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
    event.preventDefault();
    run(link);
  });
})();
