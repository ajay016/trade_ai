(() => {
  const dialog = document.getElementById('page-finder');
  if (!dialog) return;
  const input = dialog.querySelector('input');
  const results = dialog.querySelector('.finder-results');
  const groups = [...dialog.querySelectorAll('.finder-group')];
  const links = [...dialog.querySelectorAll('nav a')];
  const sections = dialog.querySelector('[data-finder-sections]');
  const sectionList = sections.querySelector('div');
  let matches = [];
  function filter() {
    const query = input.value.trim().toLowerCase();
    for (const button of sectionList.children) {
      button.hidden = !button.textContent.toLowerCase().includes(query);
    }
    sections.hidden = !sectionList.querySelector('button:not([hidden])');
    for (const group of groups) {
      const groupMatch = group.querySelector('h3').textContent.toLowerCase() === query;
      for (const link of group.querySelectorAll('a')) {
        link.hidden = !groupMatch && !link.querySelector('span').textContent.toLowerCase().includes(query);
      }
      group.hidden = !group.querySelector('a:not([hidden])');
    }
    matches = [...sectionList.children, ...links].filter(item => !item.hidden);
    dialog.querySelector('[data-no-pages]').hidden = matches.length > 0;
    results.scrollTop = 0;
  }
  function openFinder() {
    sectionList.replaceChildren();
    for (const target of document.querySelectorAll('main h2, main details > summary')) {
      if (!target.getClientRects().length || target.closest('dialog')) continue;
      const button = document.createElement('button');
      button.type = 'button';
      button.textContent = target.textContent.trim();
      if (!button.textContent) continue;
      button.addEventListener('click', () => {
        dialog.close();
        if (target.matches('summary')) target.parentElement.open = true;
        target.setAttribute('tabindex','-1');
        target.focus({preventScroll:true});
        target.scrollIntoView({block:'center'});
      });
      sectionList.append(button);
    }
    input.value = '';
    dialog.showModal();
    filter();
  }
  document.querySelector('[data-find-pages]').addEventListener('click', openFinder);
  // In-page links can change the fragment without replacing the document.
  results.addEventListener('click', event => {
    if (event.target.closest('a') && !event.ctrlKey && !event.metaKey) dialog.close();
  });
  input.addEventListener('input', filter);
  dialog.addEventListener('keydown', event => {
    if (event.isComposing || event.altKey || event.ctrlKey || event.metaKey || event.shiftKey) return;
    if (event.key === 'Escape') {
      event.preventDefault();
      dialog.close();
    } else if (event.target === input && event.key === 'Enter') {
      event.preventDefault();
      matches[0]?.click();
    } else if (event.key === 'ArrowDown' || event.key === 'ArrowUp') {
      const order = [input, ...matches];
      const index = order.indexOf(event.target);
      if (index < 0) return;
      event.preventDefault();
      const step = event.key === 'ArrowDown' ? 1 : -1;
      order[(index + step + order.length) % order.length].focus();
    }
  });
})();
