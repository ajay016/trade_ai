(() => {
  const dialog = document.getElementById('page-finder');
  if (!dialog) return;
  const input = dialog.querySelector('input');
  const links = [...dialog.querySelectorAll('nav a')];
  const sections = dialog.querySelector('[data-finder-sections]');
  const sectionList = sections.querySelector('div');
  let destinations = links;
  function filter() {
    const query = input.value.trim().toLowerCase();
    for (const item of destinations) item.hidden = !item.textContent.toLowerCase().includes(query);
    sections.hidden = ![...sectionList.children].some(item => !item.hidden);
    dialog.querySelector('[data-no-pages]').hidden = destinations.some(item => !item.hidden);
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
    destinations = [...sectionList.children, ...links];
    input.value = '';
    filter();
    dialog.showModal();
    input.focus();
  }
  document.querySelector('[data-find-pages]').addEventListener('click', openFinder);
  input.addEventListener('input', filter);
  input.addEventListener('keydown', event => {
    if (event.key === 'Enter') {
      event.preventDefault();
      destinations.find(item => !item.hidden)?.click();
    }
  });
})();
