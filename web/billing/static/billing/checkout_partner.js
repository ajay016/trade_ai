(() => {
  const dialog = document.getElementById('checkout-partner');
  if (!dialog?.showModal) return;

  const storageKey = 'tradehum.partnerNotice.invoice';
  let acknowledged = '';
  try { acknowledged = sessionStorage.getItem(storageKey); } catch {}
  let resume;
  let invoice;

  function prompt(event, control, proceed) {
    if (!control || event.defaultPrevented || acknowledged === control.dataset.partnerPayment) return;
    event.preventDefault();
    invoice = control.dataset.partnerPayment;
    resume = proceed;
    dialog.showModal();
  }

  document.addEventListener('submit', event => {
    const form = event.target.closest('form[data-partner-payment]');
    const button = event.submitter;
    prompt(event, form, () => form.requestSubmit(button || undefined));
  });
  document.addEventListener('click', event => {
    const link = event.target.closest('a[data-partner-payment]');
    prompt(event, link, () => link.click());
  });
  dialog.querySelector('[data-continue-payment]').addEventListener('click', () => {
    acknowledged = invoice;
    try { sessionStorage.setItem(storageKey, invoice); } catch {}
    dialog.close();
    resume();
  });
})();
