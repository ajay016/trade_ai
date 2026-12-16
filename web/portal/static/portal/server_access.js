for (const block of document.querySelectorAll('.hosting-guide pre[data-copy]')) {
  const copy = document.createElement('button');
  copy.type = 'button';
  copy.className = 'button';
  copy.textContent = 'Copy command';
  const status = document.createElement('span');
  status.setAttribute('role', 'status');
  copy.addEventListener('click', async () => {
    try {
      await navigator.clipboard.writeText(block.textContent);
      status.textContent = ' Copied';
    } catch {
      const range = document.createRange();
      range.selectNodeContents(block);
      const selection = window.getSelection();
      selection.removeAllRanges();
      selection.addRange(range);
      status.textContent = ' Press Ctrl+C to copy the selection.';
    }
  });
  block.after(copy, status);
}
