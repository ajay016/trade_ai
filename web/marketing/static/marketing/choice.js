(() => {
  const {frame, enabled, public: isPublic} = document.currentScript.dataset;
  const form = document.querySelector('[data-ad-choice]');
  if (navigator.globalPrivacyControl || navigator.doNotTrack === '1') {
    form?.closest('.th-choice')?.remove();
    return;
  }
  function measure() {
    const url = new URL(frame, location.origin);
    const click = new URLSearchParams(location.search).get('fbclid');
    if (isPublic === 'yes' && click && /^[a-zA-Z0-9_-]{8,512}$/.test(click)) {
      url.searchParams.set('fbclid', click);
    }
    const child = document.createElement('iframe');
    child.hidden = true;
    child.title = 'Ad measurement';
    child.referrerPolicy = 'no-referrer';
    child.src = url.href;
    child.onload = () => setTimeout(() => child.remove(), 5000);
    document.body.append(child);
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
