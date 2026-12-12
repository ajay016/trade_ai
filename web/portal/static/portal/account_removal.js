(() => {
  const form = document.querySelector('[data-delete-form]');
  if (!form) return;
  const name = document.getElementById('delete-name').textContent;
  const field = form.elements.confirmation;
  const button = form.querySelector('button[type=submit]');
  const error = document.getElementById('delete-error');
  function validate() {
    const value = field.value;
    button.disabled = value !== name;
    error.hidden = name.startsWith(value) && document.activeElement === field || !value || !button.disabled;
    field.setAttribute('aria-invalid', String(!error.hidden));
  }
  field.addEventListener('input', validate);
  field.addEventListener('blur', validate);
  form.addEventListener('submit', event => {
    if (field.value !== name || form.hidden) {
      event.preventDefault();
      validate();
      return;
    }
    button.disabled = true;
    field.readOnly = true;
    form.hidden = true;
    document.querySelector('[data-delete-status]').hidden = false;
    document.querySelectorAll('.remove-account [role="alert"]').forEach(node => node.hidden = true);
  });
  window.addEventListener('pageshow', event => {
    if (event.persisted) location.replace('/accounts/');
  });
  validate();
})();
