(() => {
  const form = document.querySelector('[data-monthly-plan]');
  if (!form) return;
  const {mode, bundle_size: size} = form.elements;
  const label = form.querySelector('[data-size-label]');
  let previousSize = size.value;
  const labels = {fixed: 'Maximum accounts on this plan', bundle: 'Accounts per bundle', per_account: 'Accounts per pricing unit'};
  const sync = () => {
    label.textContent = labels[mode.value];
    if (mode.value === 'per_account') {
      if (!size.readOnly) previousSize = size.value;
      size.value = '1';
      size.readOnly = true;
    } else if (size.readOnly) {
      size.value = previousSize;
      size.readOnly = false;
    }
  };
  if (window.jQuery) window.jQuery(mode).on('change', sync);
  else mode.addEventListener('change', sync);
  sync();

  const dialog = form.closest('[data-package-edit-dialog]');
  if (dialog) {
    dialog.close();
    dialog.showModal();
    dialog.addEventListener('cancel', () => location.assign(dialog.querySelector('[data-dismiss]').href));
  }
})();
