(() => {
  function update(output) {
    const fields = output.closest('form').elements;
    const rate = Math.round(Number(fields.discount_percent.value) * 100);
    const base = Math.round(Number(fields.price.value) * 100);
    output.hidden = !(rate > 0 && rate <= 10000 && base > 0);
    if (output.hidden) return;
    // All supported base prices fit within integer precision at basis-point scale.
    const cents = Math.floor((base * (10000 - rate) + 5000) / 10000);
    const unit = fields.currency.value;
    output.querySelector('strong').textContent = unit + ' ' + (cents / 100).toFixed(2);
    output.querySelector('del').textContent = unit + ' ' + (base / 100).toFixed(2);
  }
  function initialize(root) {
    root.querySelectorAll('[data-discount-preview]').forEach(update);
  }
  document.addEventListener('input', event => {
    const output = event.target.form?.querySelector('[data-discount-preview]');
    if (output) update(output);
  });
  initialize(document);
  document.addEventListener('billing-workspace-updated', event => initialize(event.target));
})();
