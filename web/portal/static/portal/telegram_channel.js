(() => {
  const form = document.querySelector('[data-repost]');
  if (!form) return;
  const button = form.querySelector('button');
  const reset = () => {
    form.elements.namedItem('confirm').value = '';
    button.disabled = false;
    button.textContent = 'Repost welcome message';
    form.removeAttribute('aria-busy');
  };
  window.addEventListener('pageshow', reset);
  form.addEventListener('submit', async event => {
    event.preventDefault();
    if (button.disabled) return;
    button.disabled = true;
    const confirmed = await window.tradeHumFeedback({
      title: 'Publish to @TradeHumOfficial?',
      reason: 'Anyone can read this welcome message.',
      detail: 'Telegram will add one new post without sound. Your pinned message stays in place.',
      confirm: 'Publish now'
    });
    if (!confirmed) {
      reset();
      button.focus();
      return;
    }
    form.elements.namedItem('confirm').value = 'publish';
    form.setAttribute('aria-busy', 'true');
    button.textContent = 'Publishing…';
    form.submit();
  });
})();
