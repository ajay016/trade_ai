const partnerForm = document.getElementById('exness-access-check');
partnerForm?.addEventListener('submit', async event => {
  event.preventDefault();
  const button = partnerForm.querySelector('button');
  if (button.disabled) return;
  button.disabled = true;
  const result = partnerForm.querySelector('[role="status"]');
  result.hidden = false;
  result.className = 'notice';
  result.textContent = 'Contacting Exness…';
  try {
    const response = await fetch(partnerForm.action, {method: 'POST', body: new FormData(partnerForm),
      headers: {'X-Requested-With': 'XMLHttpRequest'}, credentials: 'same-origin'});
    const data = await response.json();
    if (typeof data.detail !== 'string' || typeof data.ok !== 'boolean') throw new Error();
    result.className = response.ok && data.ok ? 'notice' : 'error';
    result.textContent = data.detail;
  } catch {
    result.className = 'error';
    result.textContent = 'The result could not be retrieved. Check your session and retry.';
  } finally {
    button.disabled = false;
  }
});
