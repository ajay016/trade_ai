(() => {
  const selection = 'form[data-network-selection]';
  function syncSelection() {
    const form = document.querySelector(selection);
    if (form) form.querySelector('.continue').disabled = !form.querySelector('input[name="network"]:checked');
  }
  // The browser can restore the radio group on back navigation.
  window.addEventListener('pageshow', syncSelection);
  document.addEventListener('change', (event) => {
    if (event.target.matches(selection + ' input[name="network"]')) syncSelection();
  });
  document.addEventListener('reset', () => requestAnimationFrame(syncSelection));
  syncSelection();

  document.documentElement.classList.add('invoice-interactive');
  document.addEventListener('click', (event) => {
    const toggle = event.target.closest('[data-invoice-toggle]');
    if (toggle) toggle.setAttribute('aria-expanded', String(toggle.getAttribute('aria-expanded') !== 'true'));
  });
})();
