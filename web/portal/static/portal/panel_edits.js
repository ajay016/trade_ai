// Keep the original forms, authorization checks and submit handlers. Without JS
// the marked details remain usable as ordinary disclosures.
(() => {
  if (!window.HTMLDialogElement?.prototype.showModal) return;
  function enhance(details) {
    const summary = details.querySelector(':scope > summary');
    if (!summary) return;
    const trigger = document.createElement('button');
    trigger.type = 'button';
    trigger.className = 'panel-action edit-trigger';
    trigger.textContent = summary.textContent.trim();
    trigger.setAttribute('aria-haspopup', 'dialog');
    const dialog = document.createElement('dialog');
    dialog.className = 'panel-edit-dialog';
    dialog.setAttribute('aria-label', trigger.textContent);
    const head = document.createElement('header');
    const title = document.createElement('h2');
    title.textContent = details.dataset.heading || trigger.textContent;
    const close = document.createElement('button');
    close.type = 'button';
    close.className = 'edit-close';
    close.setAttribute('aria-label', 'Close editor');
    close.textContent = '×';
    head.append(title, close);
    const body = document.createElement('div');
    body.className = 'panel-edit-body';
    if (details.dataset.subject) {
      const subject = document.createElement('p');
      subject.className = 'edit-subject';
      subject.textContent = details.dataset.subject;
      body.append(subject);
    }
    summary.remove();
    // A Select2 dropdown must belong to the modal's top layer.
    for (const select of details.querySelectorAll('select.select2-hidden-accessible')) {
      window.jQuery(select).select2('destroy');
    }
    body.append(...details.childNodes);
    const feedback = document.createElement('p');
    feedback.dataset.editFeedback = '';
    feedback.setAttribute('role','status');
    feedback.setAttribute('aria-live','polite');
    body.append(feedback);
    dialog.append(head, body);
    if (details.id) trigger.id = details.id;
    const initiallyOpen = details.open;
    details.replaceWith(trigger, dialog);
    window.initializePanelSelects?.(dialog);
    function openEditor() {
      feedback.textContent = '';
      feedback.setAttribute('role', 'status');
      dialog.showModal();
      const field = dialog.querySelector('input:not([type=hidden]):not([readonly]), select, textarea');
      const widget = field?.classList.contains('select2-hidden-accessible')
        ? field.nextElementSibling?.querySelector('[role=combobox]') : null;
      (widget || field || close).focus();
    }
    trigger.addEventListener('click', openEditor);
    const saving = () => !!dialog.querySelector('form[aria-busy=true]') || !!dialog.closest('[data-busy=true]');
    close.addEventListener('click', () => { if (!saving()) dialog.close(); });
    dialog.addEventListener('cancel', event => { if (saving()) event.preventDefault(); });
    dialog.addEventListener('close', () => {
      for (const form of dialog.querySelectorAll('form')) {
        form.reset();
        for (const select of form.querySelectorAll('select.select2-hidden-accessible')) {
          window.jQuery(select).trigger('change.select2');
        }
      }
      trigger.focus({preventScroll:true});
    });
    if (initiallyOpen) openEditor();
  }
  function scan(root) {
    if (root.matches?.('details[data-edit-modal]')) enhance(root);
    else root.querySelectorAll?.('details[data-edit-modal]').forEach(enhance);
  }
  scan(document);
  new MutationObserver(records => {
    for (const record of records) for (const node of record.addedNodes) scan(node);
  }).observe(document.body, {childList:true, subtree:true});
})();
