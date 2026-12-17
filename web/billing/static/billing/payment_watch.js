// Read TradeHum's recorded invoice state. Only a changed state needs fresh markup.
(() => {
  const watch = () => document.querySelector('[data-bill-watch]');
  let busy = false;
  let timer;
  const started = Date.now();
  function schedule(immediate = false) {
    clearTimeout(timer);
    if (document.hidden || busy || !watch()) return;
    const interval = Date.now() - started < 900000 ? 12000 : 60000;
    timer = setTimeout(refresh, immediate ? 0 : interval);
  }

  async function refresh() {
    const marker = watch();
    if (busy || !marker || document.hidden) return;
    busy = true;
    const options = {credentials: 'same-origin', cache: 'no-store', redirect: 'error'};
    try {
      const response = await fetch(marker.dataset.billWatch, options);
      if (!response.ok) return;
      const {status} = await response.json();
      if (!status || status === marker.dataset.status || !marker.isConnected) return;
      const checkout = marker.closest('#crypto-checkout');
      if (checkout && status === 'Paid') {
        location.replace(marker.dataset.result);
        return;
      }
      const section = checkout || marker.closest('[data-billing-workspace]');
      const editing = () => section.querySelector('[aria-busy="true"], dialog[open], form :is(input,select,textarea):focus');
      if (!section || editing()) return;
      const fresh = await fetch(location.href, {...options, headers: {'X-Billing-Refresh': '1'}});
      if (!fresh.ok) return;
      const page = new DOMParser().parseFromString(await fresh.text(), 'text/html');
      const next = page.getElementById(section.id);
      if (!next || !marker.isConnected || editing()) return;
      if (checkout?.querySelector('[data-invoice-toggle][aria-expanded="true"]')) {
        next.querySelector('[data-invoice-toggle]')?.setAttribute('aria-expanded', 'true');
      }
      section.replaceWith(next);
      if (!checkout) {
        const oldAction = document.querySelector('.site-header-actions .header-pay');
        const newAction = page.querySelector('.site-header-actions .header-pay, .site-header-actions a[href="/billing/#invoices"]');
        if (oldAction) {
          const wrapper = oldAction.closest('form') || oldAction;
          if (newAction) wrapper.replaceWith(newAction.closest('form') || newAction);
          else wrapper.remove();
        }
        window.initializePanelSelects?.(next);
        next.dispatchEvent(new Event('billing-workspace-updated', {bubbles:true}));
      }
    } catch {
      // Keep the last known state if offline or if authentication has expired.
    } finally {
      busy = false;
      schedule();
    }
  }
  document.addEventListener('visibilitychange', () => schedule(true));
  window.addEventListener('pageshow', event => schedule(event.persisted));
  schedule();
})();
