(() => {
  const reduced = matchMedia('(prefers-reduced-motion: reduce)');

  // Older engines can toggle details but cannot transition their intrinsic height.
  if (!Element.prototype.animate || CSS.supports('selector(details::details-content)') &&
      CSS.supports('interpolate-size: allow-keywords') && CSS.supports('transition-behavior: allow-discrete')) return;

  const pending = new Map();

  function finish(details, open) {
    const current = pending.get(details);
    if (!current) return;
    pending.delete(details);
    details.open = open;
    current.animation.cancel();
    details.style.overflow = current.overflow;
  }

  document.addEventListener('click', event => {
    const summary = event.target.closest('summary');
    const details = summary?.parentElement;
    if (event.defaultPrevented || !details?.matches('details:not(.appearance-menu, [data-edit-modal])') ||
        event.target.closest('a, button, input, select, textarea')) return;
    event.preventDefault();
    const current = pending.get(details);
    if (current) {
      current.open = !current.open;
      current.animation.reverse();
      return;
    }

    const open = !details.open;
    const from = getComputedStyle(details).height;
    details.open = open;
    const to = getComputedStyle(details).height;
    details.open = true;
    const overflow = details.style.overflow;
    details.style.overflow = 'clip';
    const animation = details.animate([{height: from}, {height: to}],
      {duration: reduced.matches ? 180 : 320, easing: 'cubic-bezier(.25,.72,.25,1)'});
    const state = {animation, open, overflow};
    pending.set(details, state);
    // A named accordion may already have been closed by a sibling opening.
    animation.onfinish = () => finish(details, state.open && details.open);
  });
})();
