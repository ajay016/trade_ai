(() => {
  const url = document.currentScript.dataset.countsUrl;
  const badges = document.querySelectorAll('[data-queue-count]');
  let request;

  function show(counts) {
    badges.forEach(badge => {
      const count = counts[badge.dataset.queueCount];
      if (!Number.isSafeInteger(count) || count < 0) return;
      badge.hidden = count === 0;
      badge.textContent = count;
      badge.setAttribute('aria-label', count + ' ' + badge.title);
    });
  }

  async function refresh() {
    if (document.hidden || request) return;
    request = new AbortController();
    const timeout = setTimeout(() => request?.abort(), 10000);
    try {
      const response = await fetch(url, {signal: request.signal, cache: 'no-store', redirect: 'error'});
      if (response.ok) show(await response.json());
    } catch {
      // A missed refresh must not clear counts or interrupt an owner action.
    } finally {
      clearTimeout(timeout);
      request = null;
    }
  }

  document.addEventListener('trial-queue-updated', event => {
    request?.abort();
    show({trials: event.detail});
  });
  document.addEventListener('visibilitychange', refresh);
  window.addEventListener('pageshow', event => { if (event.persisted) refresh(); });
  setInterval(refresh, 30000);
})();
