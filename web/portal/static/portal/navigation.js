// Indicate pending document navigation without delaying or intercepting it.
(() => {
    const progress = document.createElement('div');
    progress.className = 'navigation-progress';
    progress.setAttribute('role', 'status');
    progress.hidden = true;
    document.body.append(progress);
    let timer;
    function clear() {
        clearTimeout(timer);
        progress.hidden = true;
        progress.textContent = '';
    }
    window.addEventListener('click', event => {
        if (event.defaultPrevented || event.button !== 0 || event.ctrlKey ||
            event.shiftKey || event.altKey || event.metaKey) return;
        const link = event.target.closest?.('a[href]');
        if (!link || link.hasAttribute('download') || (link.target && link.target !== '_self')) return;
        const to = new URL(link.href, location.href);
        if (to.origin !== location.origin || !/^https?:$/.test(to.protocol)) return;
        if (to.pathname === location.pathname && to.search === location.search &&
            (to.href.includes('#') || location.hash)) return;
        clear();
        progress.hidden = false;
        progress.textContent = 'Loading…';
        // A cancelled navigation or a server download may leave this document in place.
        timer = setTimeout(clear, 12000);
        queueMicrotask(() => { if (event.defaultPrevented) clear(); });
    });
    window.addEventListener('pageshow', clear);
    window.addEventListener('pagehide', clear);
})();
