(() => {
  const allowed = new Set(['glacier', 'reference']);
  const apply = value => {
    const theme = allowed.has(value) ? value : 'glacier';
    document.documentElement.dataset.panelTheme = theme;
    document.querySelectorAll('button[data-panel-theme]').forEach(button => button.setAttribute('aria-pressed', String(button.dataset.panelTheme === theme)));
    return theme;
  };
  let saved; try { saved = localStorage.getItem('signaldesk.panel.theme'); } catch (_) {}
  apply(saved);
  document.addEventListener('click', event => {
    const button = event.target.closest('button[data-panel-theme]');
    if (button) {
      const theme = apply(button.dataset.panelTheme);
      try { localStorage.setItem('signaldesk.panel.theme', theme); } catch (_) {}
      const menu = button.closest('details'); if (menu) menu.open = false;
    } else if (!event.target.closest('.appearance-menu')) {
      document.querySelectorAll('.appearance-menu').forEach(menu => menu.open = false);
    }
  });
  document.addEventListener('keydown', event => {
    if (event.key === 'Escape') document.querySelectorAll('.appearance-menu[open]').forEach(menu => { menu.open = false; menu.querySelector('summary').focus(); });
  });
})();
