(() => {
  const index = document.querySelector('.guide-index');
  let group;
  const steps = [];
  for (const item of index.children) {
    if (item.matches('strong')) group = item;
    else if (item.hash !== '#start') {
      steps.push({link: item, group, section: document.getElementById(item.hash.slice(1))});
    }
  }
  let current;
  function update() {
    const line = Math.max(120, window.innerHeight * 0.24);
    let active = steps[0];
    for (const step of steps) {
      if (step.section.getBoundingClientRect().top > line) break;
      active = step;
    }
    // Short final sections can reach the end of the page before the reading line.
    const page = document.scrollingElement;
    if (page.scrollTop > 0 && page.scrollTop + page.clientHeight >= page.scrollHeight - 2) {
      active = steps.find(step => step.link.hash === location.hash &&
        step.section.getBoundingClientRect().top >= line - 1) || steps.at(-1);
    }
    if (active === current) return;
    current?.link.removeAttribute('aria-current');
    current?.group.classList.remove('is-active');
    active.link.setAttribute('aria-current', 'step');
    active.group.classList.add('is-active');
    current = active;
  }
  document.addEventListener('scroll', update, {capture:true, passive:true});
  for (const event of ['resize', 'hashchange', 'pageshow']) window.addEventListener(event, update);
  update();
})();
