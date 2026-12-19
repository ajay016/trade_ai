(() => {
  const search = document.querySelector('#guide-query');
  if (search) {
    const topics = [...document.querySelectorAll('[data-topic]')];
    const records = [...document.querySelectorAll('[data-guide]')].map(card => {
      const faq = document.getElementById('faq-' + card.dataset.guide);
      return {card, faq, text: (card.textContent + ' ' + faq.textContent).toLowerCase()};
    });
    function filter(category) {
      const terms = search.value.trim().toLowerCase().split(/\s+/);
      topics.forEach(button => button.setAttribute('aria-pressed', String(button.dataset.topic === category)));
      let count = 0;
      records.forEach(({card, faq, text}) => {
        const matches = (!category || category === card.dataset.category) && terms.every(term => text.includes(term));
        card.hidden = faq.hidden = !matches;
        if (matches) count++;
      });
      document.getElementById('guide-count').textContent = count;
      document.querySelector('.hc-questions').hidden = !count;
      document.getElementById('guide-empty').hidden = !!count;
    }
    topics.forEach(button => button.addEventListener('click', () => filter(button.dataset.topic)));
    search.addEventListener('input', () => filter(topics.find(b => b.getAttribute('aria-pressed') === 'true').dataset.topic));
    document.getElementById('guide-reset').addEventListener('click', () => {
      search.value = '';
      filter('');
      search.focus();
    });
    document.querySelectorAll('[data-filter]').forEach(control => control.hidden = false);
    filter('');
  }
  const play = document.querySelector('.hc-play');
  if (play) play.addEventListener('click', event => {
    if (event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
    event.preventDefault();
    const player = document.createElement('iframe');
    player.title = document.querySelector('.hc h1').textContent;
    player.src = 'https://www.youtube-nocookie.com/embed/' + play.dataset.video + '?autoplay=1';
    player.referrerPolicy = 'strict-origin-when-cross-origin';
    player.allow = 'autoplay; encrypted-media; picture-in-picture; fullscreen';
    player.allowFullscreen = true;
    play.replaceWith(player);
    player.focus();
  });
})();
