(() => {
  const region = document.querySelector('#payment-result');
  let timer;
  let busy = false;
  function schedule() {
    clearTimeout(timer);
    if (!document.hidden && region.querySelector('[data-watch="yes"]')) timer = setTimeout(refresh, 10000);
  }
  async function refresh() {
    if (busy || document.hidden) return;
    busy = true;
    try {
      const response = await fetch(location.href, {credentials: 'same-origin', cache: 'no-store',
        headers: {'X-Requested-With': 'XMLHttpRequest'}});
      if (response.redirected) {
        location.assign(response.url);
        return;
      }
      if (!response.ok) return;
      const page = new DOMParser().parseFromString(await response.text(), 'text/html');
      const card = page.querySelector('[data-payment-result]');
      const current = region.querySelector('[data-payment-result]');
      if (card && !current.isEqualNode(card)) {
        current.replaceWith(card);
        document.title = card.querySelector('h1').textContent + ' · TradeHum';
        if (card.dataset.tone === 'success') document.dispatchEvent(new Event('tradehum:payment-confirmed'));
      }
    } catch {
      // A temporary network failure leaves the last verified result visible.
    } finally {
      busy = false;
      schedule();
    }
  }
  document.addEventListener('visibilitychange', () => {
    if (!document.hidden && region.querySelector('[data-watch="yes"], [data-tone="error"]')) refresh();
    else schedule();
  });
  schedule();
})();
