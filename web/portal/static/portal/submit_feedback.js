// Listen after native form validation. Keep named submitters in the POST body.
(() => {
  const selector = 'button:not([type]),button[type="submit"]';
  let restore;
  window.addEventListener('pageshow', () => restore?.());
  const failure = document.querySelector('[data-delivery-error]');
  if (failure) {
    for (const delay of [10000, 30000, 60000]) {
      setTimeout(async () => {
        if (!failure.hidden || restore) return;
        try {
          const response = await fetch('?delivery=1', {cache: 'no-store', redirect: 'error'});
          if (response.ok && (await response.json()).failed) failure.hidden = false;
        } catch { /* The page always includes a manual resend action. */ }
      }, delay);
    }
  }
  window.addEventListener('submit', event => {
    const form = event.target;
    const panel = form.closest('[data-submit-feedback]');
    if (!panel || event.defaultPrevented || form.method !== 'post') return;
    if (restore) {
      event.preventDefault();
      return;
    }
    const button = event.submitter || form.querySelector(selector);
    if (!button) return;
    show(event, panel, button);
  });
  window.addEventListener('click', event => {
    const link = event.target.closest?.('.auth-form-panel a.btn[href]');
    if (!link || event.defaultPrevented || event.button !== 0 || link.target ||
        event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
    if (restore) return event.preventDefault();
    show(event, link.closest('.auth-form-panel'), link);
  });
  function show(event, panel, button) {
    const buttons = [...panel.querySelectorAll(selector + ', a.btn[href]')].filter(b => !b.disabled && !b.hasAttribute('aria-disabled'));
    const original = [...button.childNodes];
    const status = document.createElement('span');
    status.className = 'submit-progress';
    status.setAttribute('role', 'status');
    status.textContent = button.dataset.busy || 'Please wait…';
    button.replaceChildren(status);
    button.setAttribute('aria-busy', 'true');
    buttons.forEach(b => b.setAttribute('aria-disabled', 'true'));
    const reset = () => {
      if (restore !== reset) return;
      button.replaceChildren(...original);
      button.removeAttribute('aria-busy');
      buttons.forEach(b => b.removeAttribute('aria-disabled'));
      restore = undefined;
    };
    restore = reset;
    // A later validation handler can cancel the submit. Also recover if a
    // user stops the browser navigation or comes back via the page cache.
    setTimeout(() => { if (event.defaultPrevented) reset(); }, 0);
    setTimeout(reset, 45000);
  }
})();
