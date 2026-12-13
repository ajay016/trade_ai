(() => {
  const dialog = document.getElementById('checkout-partner');

  const storageKey = 'tradehum.partnerNotice.invoice';
  let acknowledged = '';
  try { acknowledged = sessionStorage.getItem(storageKey); } catch {}
  let resume;
  let invoice;

  let pending;
  let timer;

  function reset() {
    if (!pending) return;
    clearTimeout(timer);
    const {button, label} = pending;
    button.textContent = label;
    button.removeAttribute('aria-disabled');
    button.removeAttribute('aria-busy');
    button.classList.remove('checkout-pending');
    pending = null;
  }

  function start(button, message, newTab = false) {
    if (!button) return;
    pending = {button, label: button.textContent};
    // Keep the submitter successful so Django receives action=pay or the selected package.
    button.setAttribute('aria-disabled', 'true');
    button.setAttribute('aria-busy', 'true');
    button.classList.add('checkout-pending');
    button.textContent = message;
    // A new tab leaves this page open. Also recover from a stopped navigation.
    timer = setTimeout(reset, newTab ? 2500 : 45000);
  }

  window.addEventListener('pageshow', reset);
  window.addEventListener('pagehide', reset);

  function prompt(event, control, proceed) {
    if (!dialog?.showModal || !control.dataset.partnerPayment || acknowledged === control.dataset.partnerPayment) return;
    event.preventDefault();
    invoice = control.dataset.partnerPayment;
    resume = proceed;
    dialog.showModal();
  }

  document.addEventListener('submit', event => {
    const form = event.target.closest('form[data-partner-payment], form[data-package-submit], form[data-payment-submit]');
    if (!form || event.defaultPrevented) return;
    if (pending) return event.preventDefault();
    const button = event.submitter || form.querySelector('button');
    prompt(event, form, () => form.requestSubmit(button));
    if (!event.defaultPrevented) {
      start(button, form.hasAttribute('data-package-submit') ? 'Preparing package…' : 'Initiating payment…');
    }
  });
  document.addEventListener('click', event => {
    const link = event.target.closest('a[data-partner-payment]');
    if (!link || event.defaultPrevented) return;
    if (pending) return event.preventDefault();
    prompt(event, link, () => link.click());
    if (!event.defaultPrevented) start(link, 'Opening checkout…', link.target === '_blank');
  });
  dialog?.querySelector('[data-continue-payment]')?.addEventListener('click', () => {
    acknowledged = invoice;
    try { sessionStorage.setItem(storageKey, invoice); } catch {}
    dialog.close();
    resume();
  });
})();
