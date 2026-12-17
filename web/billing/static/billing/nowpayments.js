(() => {
  const form = document.querySelector('[data-np-check]');
  if (!form) return;
  const button = form.querySelector('button');
  const progress = document.querySelector('[data-np-progress]');
  const result = document.querySelector('[data-np-result]');
  async function check() {
    if (button.disabled) return;
    button.disabled = true;
    button.textContent = 'Checking…';
    result.setAttribute('aria-busy', 'true');
    result.replaceChildren();
    progress.hidden = false;
    progress.textContent = 'Checking merchant settings and minimum amounts…';
    const controller = new AbortController();
    const timeout = setTimeout(() => controller.abort(), 26000);
    try {
      const response = await fetch('?check=1', {
        headers: {'X-Requested-With': 'XMLHttpRequest'}, signal: controller.signal,
        cache: 'no-store', redirect: 'error'
      });
      if (!response.ok) throw new Error();
      const doc = new DOMParser().parseFromString(await response.text(), 'text/html');
      if (!doc.querySelector('[data-np-report]')) throw new Error();
      result.replaceChildren(...doc.body.children);
      progress.hidden = true;
    } catch {
      progress.textContent = 'Could not complete the check. Try again or sign in again if your session expired.';
    } finally {
      clearTimeout(timeout);
      button.disabled = false;
      button.textContent = 'Check connection';
      result.removeAttribute('aria-busy');
    }
  }
  form.addEventListener('submit', event => {
    event.preventDefault();
    check();
  });
  if (!result.querySelector('[data-np-report]')) check();
})();
