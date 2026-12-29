// Only observe the enabled control. Never read or transmit the rest of the form.
(() => {
  const form = document.querySelector('form[data-journey]');
  if (!form) return;
  const button = form.querySelector('button');
  const send = event => {
    const body = new URLSearchParams({
      event, token: form.dataset.token,
      csrfmiddlewaretoken: form.elements.csrfmiddlewaretoken.value
    });
    fetch(form.dataset.journey, {
      method: 'POST', body, mode: 'same-origin', keepalive: true, redirect: 'error'
    }).catch(() => {});
  };
  // Normal form submission remains the fallback if the browser drops this hit.
  form.addEventListener('submit', () => send('clicked'), {once: true});
  if (!('IntersectionObserver' in window)) return;
  const observer = new IntersectionObserver(entries => {
    if (!document.hidden && entries.some(entry => entry.intersectionRatio >= 0.5)) {
      observer.disconnect();
      document.removeEventListener('visibilitychange', watch);
      send('visible');
    }
  }, {threshold: 0.5});
  function watch() {
    observer.disconnect();
    if (!document.hidden) observer.observe(button);
  }
  document.addEventListener('visibilitychange', watch);
  watch();
})();
