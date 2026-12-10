// Keep links shared before Windows hosting was split into separate pages.
(() => {
  const pages = {
    '#terminal-slots': 'terminals/',
    '#remote-workers': 'pairing/',
    '#section-worker-connection': 'gateway/',
    '#section-register-machine': 'register/',
    '#reload-services': 'recovery/'
  };
  const page = pages[location.hash];
  if (page) location.replace(page + location.search + location.hash);
})();
