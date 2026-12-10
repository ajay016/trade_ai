(() => {
  const form = document.querySelector('[data-policy-form]');
  if (!window.Quill) return;
  const toolbar = [
    [{ header: [2, 3, 4, false] }, { font: [] }, { size: ['small', false, 'large', 'huge'] }],
    ['bold', 'italic', 'underline', 'strike', 'code'],
    [{ color: [] }, { background: [] }, { script: 'sub' }, { script: 'super' }],
    [{ list: 'ordered' }, { list: 'bullet' }, { indent: '-1' }, { indent: '+1' }],
    [{ align: [] }, { direction: 'rtl' }], ['blockquote', 'code-block', 'link', 'clean']
  ];
  function mount(source, host, label) {
    if (!host.hidden) return;
    const editor = new Quill(host, {theme: 'snow', modules: { toolbar, history: { userOnly: true } }});
    editor.clipboard.dangerouslyPasteHTML(source.value);
    editor.history.clear();
    editor.root.setAttribute('aria-labelledby', label);
    editor.root.setAttribute('role', 'textbox');
    editor.root.setAttribute('aria-multiline', 'true');
    host.hidden = false;
    source.hidden = true;
    // Both native submits and the panel's AJAX submit handlers construct FormData.
    source.form.addEventListener('formdata', event => {
      event.formData.set(source.name, editor.getSemanticHTML().replaceAll('&nbsp;', ' '));
    });
  }
  if (form) mount(form.elements.body, document.getElementById('policy-editor'), 'policy-label');
  function mountCards(root) {
    for (const field of root.querySelectorAll('[data-card-editor]')) {
      mount(field.querySelector('textarea'), field.querySelector('[data-quill-host]'), field.querySelector('label').id);
    }
  }
  mountCards(document);
  document.addEventListener('billing-workspace-updated', event => mountCards(event.target));
})();
