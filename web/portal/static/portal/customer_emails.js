(() => {
  const source = document.getElementById('notice-body');
  if (!source || !window.Quill) return;
  const host = document.getElementById('notice-quill');
  const label = document.getElementById('notice-label');
  const initial = document.getElementById('notice-contents');
  const limit = document.getElementById('notice-limit');
  const editor = new Quill(host, {
    theme: 'snow', placeholder: source.placeholder, bounds: host.parentElement,
    formats: ['bold', 'italic', 'underline', 'strike', 'list', 'link'],
    modules: {
      history: {userOnly: true},
      toolbar: [['bold', 'italic', 'underline', 'strike'], [{list: 'ordered'}, {list: 'bullet'}], ['link', 'clean']]
    }
  });
  if (initial) editor.setContents(JSON.parse(initial.textContent));
  else if (source.value) editor.setText(source.value);
  editor.history.clear();
  editor.root.setAttribute('role', 'textbox');
  editor.root.setAttribute('aria-multiline', 'true');
  editor.root.setAttribute('aria-required', 'true');
  editor.root.setAttribute('aria-labelledby', label.id);
  editor.root.setAttribute('aria-describedby', limit.id);
  label.removeAttribute('for');
  label.addEventListener('click', () => editor.focus());
  source.hidden = true;
  source.required = false;
  host.hidden = false;

  function update() {
    // Quill's final newline terminates the document and isn't part of the message.
    const text = editor.getText().slice(0, -1);
    source.value = text;
    const length = Array.from(text).length;
    limit.textContent = length.toLocaleString('en-US') + ' / 5,000 characters';
    limit.removeAttribute('role');
    editor.root.removeAttribute('aria-invalid');
    return text.trim() && length <= source.maxLength;
  }
  editor.on('text-change', update);
  update();
  source.form.addEventListener('submit', event => {
    if (update()) return;
    event.preventDefault();
    editor.focus();
    editor.root.setAttribute('aria-invalid', 'true');
    limit.setAttribute('role', 'alert');
    limit.textContent = 'Enter a message of up to 5,000 characters.';
  });
  source.form.addEventListener('formdata', event => {
    event.formData.set('rich_body', JSON.stringify(editor.getContents().ops));
  });
})();
