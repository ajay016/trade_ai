// Use the browser's focus trap and Escape handling. Server messages are text only.
window.tradeHumFeedback = function ({title, reason, detail, links = [], kind = 'error', confirm, close = 'Close'}) {
  return new Promise(resolve => {
    const dialog = document.createElement('dialog');
    dialog.className = 'th-feedback';
    dialog.dataset.kind = kind;
    dialog.setAttribute('aria-labelledby', 'th-feedback-title');
    dialog.setAttribute('aria-describedby', 'th-feedback-reason th-feedback-description');
    const add = (parent, tag, text) => {
      const element = document.createElement(tag);
      element.textContent = text;
      parent.append(element);
      return element;
    };
    const header = add(dialog, 'header', '');
    add(header, 'span', kind === 'success' ? '✓' : '!').setAttribute('aria-hidden', 'true');
    add(header, 'h2', title).id = 'th-feedback-title';
    const body = add(dialog, 'div', '');
    add(body, 'strong', reason).id = 'th-feedback-reason';
    add(body, 'p', detail).id = 'th-feedback-description';
    const footer = add(dialog, 'footer', '');
    for (const [label, url] of links) {
      const link = add(footer, 'a', label);
      link.href = url;
      link.className = 'button';
      link.target = '_blank';
      link.rel = 'noopener';
    }
    const cancel = add(footer, 'button', confirm ? 'Cancel' : close);
    cancel.type = 'button';
    cancel.autofocus = true;
    cancel.onclick = () => dialog.close('close');
    if (confirm) {
      const ok = add(footer, 'button', confirm);
      ok.type = 'button';
      ok.className = 'primary';
      ok.onclick = () => dialog.close('confirm');
    }
    dialog.onclose = () => { dialog.remove(); resolve(dialog.returnValue === 'confirm'); };
    document.body.append(dialog);
    dialog.showModal();
  });
};
