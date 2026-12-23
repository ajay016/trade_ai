// Only this measurement frame loads the Meta library. Use fixed standard events.
(() => {
  if (self === top || navigator.globalPrivacyControl || navigator.doNotTrack === '1') return;
  const pixel = document.currentScript.dataset.pixel;
  const prefix = 'th-ad-' + pixel + '-';
  const events = JSON.parse(document.querySelector('#events').textContent);
  // A receipt can be shown in several tabs and polled while settlement is pending.
  // Use an opaque event ID with Meta as well as a browser-local replay guard.
  function prune() {
    const cutoff = Date.now() - 8 * 86400000;
    for (const key of Object.keys(localStorage)) {
      if (key.startsWith(prefix) && Number(localStorage.getItem(key)) < cutoff) localStorage.removeItem(key);
    }
  }
  function unseen(event) {
    return !event.id || !localStorage.getItem(prefix + event.id);
  }
  try {
    prune();
    if (!events.some(unseen)) return;
  } catch { return; }

  const fbq = window.fbq = window._fbq = function () {
    if (fbq.callMethod) fbq.callMethod.apply(fbq, arguments);
    else fbq.queue.push(arguments);
  };
  fbq.push = fbq;
  fbq.loaded = true;
  fbq.version = '2.0';
  fbq.queue = [];
  fbq('set', 'autoConfig', false, pixel);
  fbq('init', pixel);
  const sdk = document.createElement('script');
  sdk.async = true;
  sdk.src = 'https://connect.facebook.net/en_US/fbevents.js';
  sdk.onload = () => {
    for (const event of events.filter(unseen)) {
      if (event.name === 'PageView') {
        fbq('track', 'PageView');
        continue;
      }
      const data = event.name === 'Purchase' ? {currency: 'USD', value: Number(event.data.value)} : {};
      fbq('track', event.name, data, {eventID: event.id});
      localStorage.setItem(prefix + event.id, String(Date.now()));
    }
  };
  document.head.append(sdk);
})();
