(() => {
  const {frame, registration, enabled, public: isPublic} = document.currentScript.dataset;
  const form = document.querySelector('[data-ad-choice]');
  let registrationReady = false;
  if (navigator.globalPrivacyControl || navigator.doNotTrack === '1') {
    form?.closest('.th-choice')?.remove();
    return;
  }
  function measure() {
    const url = new URL(registration || frame, location.origin);
    const click = new URLSearchParams(location.search).get('fbclid');
    if (isPublic === 'yes' && click && /^[a-zA-Z0-9_-]{8,512}$/.test(click)) {
      url.searchParams.set('fbclid', click);
    }
    const child = document.createElement('iframe');
    child.hidden = true;
    child.title = 'Ad measurement';
    child.referrerPolicy = 'no-referrer';
    child.src = url.href;
    // A pending check returns 204, which may never fire a frame load event.
    const cleanup = setTimeout(() => child.remove(), 30000);
    child.onload = () => {
      clearTimeout(cleanup);
      setTimeout(() => child.remove(), 5000);
      if (registration && child.contentDocument?.getElementById('events')) registrationReady = true;
    };
    document.body.append(child);
  }
  if (registration) {
    // In-app browsers often stay on the inbox while email opens elsewhere.
    // Check on return and a few times while waiting. The server rechecks
    // permission and proof on every request before returning any event.
    let attempts = 0, lastCheck = 0;
    const check = () => {
      if (registrationReady || attempts >= 10 || Date.now() - lastCheck < 3000) return;
      lastCheck = Date.now();
      attempts++;
      measure();
    };
    window.addEventListener('focus', check);
    window.addEventListener('pageshow', event => { if (event.persisted) check(); });
    document.addEventListener('visibilitychange', () => { if (!document.hidden) check(); });
    for (const seconds of [10, 30, 60, 120, 300, 600]) setTimeout(check, seconds * 1000);
    return;
  }
  if (enabled === 'yes') {
    measure();
    document.addEventListener('tradehum:payment-confirmed', measure, {once: true});
  }
  form?.addEventListener('submit', async event => {
    event.preventDefault();
    if (!event.submitter || form.ariaBusy === 'true') return;
    const body = new FormData(form);
    body.set('choice', event.submitter.value);
    form.ariaBusy = 'true';
    try {
      const result = await fetch(form.action, {method: 'POST', body, headers: {'X-Requested-With': 'XMLHttpRequest'}});
      if (!result.ok) throw new Error();
      const {allowed} = await result.json();
      form.closest('.th-choice').remove();
      if (allowed) measure();
    } catch {
      form.ariaBusy = 'false';
      form.nextElementSibling.textContent = 'Could not save your choice. You can continue without tracking.';
    }
  });
})();
