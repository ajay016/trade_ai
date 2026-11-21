(() => {
  const desk = document.querySelector('.billing-desk');
  const open = dialog => {
    if (dialog.open) dialog.close();
    dialog.showModal();
  };
  const initial = desk.querySelector('dialog[open]');
  if (initial) open(initial);
  const actionDialog = desk.querySelector('#plan-action-dialog');
  if (actionDialog) {
    const form = actionDialog.querySelector('form');
    const submit = form.querySelector('[type=submit]');
    const cancel = form.querySelector('[data-cancel]');
    const result = desk.querySelector('.plan-feedback');
    const errorMessage = form.querySelector('[data-action-error]');
    const descriptions = {
      Activate: 'Customers will be able to select this package at signup.',
      Deactivate: 'New signups will close. Existing subscribers keep their agreed terms.',
      Delete: 'Permanently delete this unused package? Packages with customer or billing history are protected.',
    };
    desk.addEventListener('click', event => {
      const link = event.target.closest('[data-plan-action]');
      if (!link || event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
      event.preventDefault();
      const verb = link.dataset.planAction;
      actionDialog.querySelector('h2').textContent = verb + ' ' + link.parentElement.dataset.plan + '?';
      form.action = link.href;
      form.querySelector('[data-description]').textContent = descriptions[verb];
      errorMessage.textContent = '';
      submit.textContent = verb + ' package';
      submit.classList.toggle('destructive', verb === 'Delete');
      actionDialog.showModal();
    });
    cancel.addEventListener('click', () => actionDialog.close());
    actionDialog.addEventListener('cancel', event => { if (submit.disabled) event.preventDefault(); });
    form.addEventListener('submit', async event => {
      event.preventDefault();
      event.stopPropagation();
      if (submit.disabled) return;
      submit.disabled = cancel.disabled = true;
      errorMessage.textContent = '';
      const label = submit.textContent;
      submit.textContent = 'Saving…';
      try {
        const reply = await fetch(form.action, {method:'POST', body:new FormData(form),
          headers:{'X-Requested-With':'XMLHttpRequest'}, signal:AbortSignal.timeout(20000)});
        const data = await reply.json();
        if (!reply.ok) {
          errorMessage.textContent = data.error || 'The change was declined. Check your access.';
          return;
        }
        actionDialog.close();
        result.textContent = data.message;
        result.tabIndex = -1;
        result.focus({preventScroll:true});
        try {
          const page = await fetch(location.href, {cache:'no-store', signal:AbortSignal.timeout(10000)});
          const html = new DOMParser().parseFromString(await page.text(), 'text/html');
          const rows = html.querySelector('[data-catalogue-results]');
          if (!page.ok || !rows) throw new Error();
          desk.querySelector('[data-catalogue-results]').replaceWith(rows);
        } catch {
          result.textContent += ' Refresh the list to see its latest status.';
        }
      } catch {
        errorMessage.textContent = 'Could not confirm the result. Refresh the catalogue before retrying.';
      } finally {
        submit.disabled = cancel.disabled = false;
        submit.textContent = label;
      }
    });
  }
  const planForm = desk.querySelector('#editor-plan form');
  if (planForm) {
    const mode = planForm.elements.mode;
    const size = planForm.elements.bundle_size;
    let bundleSize = size.value;
    const sizeLabel = size.closest('label').firstChild;
    const sync = () => {
      sizeLabel.textContent = mode.value === 'fixed' ? 'Maximum accounts on this plan' : 'Accounts per bundle';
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
