(() => {
  const desk = document.querySelector('.billing-desk');
  const open = dialog => {
    if (dialog.open) dialog.close();
    dialog.showModal();
  };
  const initial = desk.querySelector('dialog[open]');
  if (initial) open(initial);
  const planForm = desk.querySelector('#editor-plan form');
  if (planForm) {
    const mode = planForm.elements.mode;
    const size = planForm.elements.bundle_size;
    let bundleSize = size.value;
    const sync = () => {
      if (mode.value === 'per_account') {
        if (!size.readOnly) bundleSize = size.value;
        size.value = '1';
        size.readOnly = true;
      } else if (size.readOnly) {
        size.value = bundleSize;
        size.readOnly = false;
      }
    };
    window.jQuery ? window.jQuery(mode).on('change', sync) : mode.addEventListener('change', sync);
    sync();
  }
  desk.addEventListener('click', event => {
    const link = event.target.closest('a[data-editor], a[data-dismiss]');
    if (!link || event.ctrlKey || event.metaKey || event.shiftKey) return;
    event.preventDefault();
    if (link.dataset.editor) open(document.getElementById('editor-' + link.dataset.editor));
    else link.closest('dialog').close();
  });
  desk.addEventListener('submit', async event => {
    const form = event.target;
    const editor = form.closest('dialog');
    if (!editor) return;
    event.preventDefault();
    if (form.dataset.pending) return;
    form.dataset.pending = 'true';
    const button = form.querySelector('button[type=submit]');
    button.disabled = true;
    const notice = editor.querySelector('[data-editor-feedback]');
    notice.textContent = 'Saving…';
    try {
      const response = await fetch(form.action, {method:'POST', body:new FormData(form),
        headers:{'X-Requested-With':'XMLHttpRequest'}, credentials:'same-origin'});
      const result = await response.json();
      if (!response.ok || !result.url) throw new Error(result.error || 'Save could not be confirmed.');
      location.assign(result.url);
    } catch (error) {
      notice.setAttribute('role','alert');
      notice.textContent = error instanceof TypeError || error instanceof SyntaxError
        ? 'Save could not be confirmed. Check the records before submitting again.' : error.message;
      button.disabled = false;
      delete form.dataset.pending;
    }
  });
})();
