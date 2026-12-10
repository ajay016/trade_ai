(() => {
  if (!window.Quill) return;
  const Clipboard = Quill.import('modules/clipboard');
  const marker = /^[ \t\u00a0]*[-*•][ \t\u00a0]+/;

  // Work on clipboard content before Quill creates its Delta. Quill still owns
  // selection replacement, undo, rich-text conversion and list serialization.
  class CardClipboard extends Clipboard {
    onPaste(range, input) {
      const replacesDescription = this.quill.container.closest('[data-card-editor]') &&
        range.index === 0 && range.length >= this.quill.getLength() - 1;
      super.onPaste(range, input);
      // Quill retains the old final line's list format when replacing a description.
      if (replacesDescription) {
        const end = this.quill.getLength() - 1;
        if (end > 0 && this.quill.getText(end - 1, 2) === '\n\n' && this.quill.getFormat(end).list) {
          this.quill.formatLine(end, 1, 'list', false, 'user');
        }
      }
    }

    convert(input, formats = {}) {
      if (!this.quill.container.closest('[data-card-editor]') || formats['code-block']) {
        return super.convert(input, formats);
      }
      const {html = '', text = ''} = input;
      if (!/[-*•](?:\s|&nbsp;)/.test(html || text)) return super.convert(input, formats);

      const template = document.createElement('template');
      template.innerHTML = html || '';
      const root = template.content;
      const pre = root.querySelector('pre');
      // Markdown viewers may put the plain copy block inside <pre><code>.
      if (!html || (pre && pre.textContent.trim() === root.textContent.trim())) {
        const lines = (html ? pre.textContent : text).split(/\r\n?|\n/);
        if (!lines.some(line => marker.test(line))) return super.convert(input, formats);
        root.replaceChildren();
        for (const line of lines) {
          const paragraph = document.createElement('p');
          paragraph.textContent = line;
          root.append(paragraph);
        }
      }
      let changed = false;
      for (const block of root.querySelectorAll('p, ul > li')) {
        if (block.closest('pre, code, ol') || (block.matches('p') && block.closest('li'))) continue;
        const first = document.createTreeWalker(block, NodeFilter.SHOW_TEXT).nextNode();
        if (!first || !marker.test(first.data)) continue;
        first.data = first.data.replace(marker, '');
        changed = true;
        if (block.matches('li')) continue;
        let list = block.previousElementSibling;
        if (list?.tagName !== 'UL') {
          list = document.createElement('ul');
          block.before(list);
        }
        const item = document.createElement('li');
        item.className = block.className;
        item.append(...block.childNodes);
        list.append(item);
        block.remove();
      }
      return super.convert(changed ? {...input, html: template.innerHTML} : input, formats);
    }
  }
  Quill.register('modules/clipboard', CardClipboard, true);
})();
