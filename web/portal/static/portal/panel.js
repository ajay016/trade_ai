(() => {
  const app = document.querySelector('.app');
  if (document.body.classList.contains('maintenance')) {
    // Django builds the group and permission filters when the window finishes loading.
    window.addEventListener('load', () => setTimeout(() => {
      for (const input of document.querySelectorAll('.selector-filter input')) {
        const hint = input.closest('.selector-filter').querySelector('label [aria-label]');
        if (hint) input.setAttribute('aria-label', hint.getAttribute('aria-label'));
      }
    }, 0));
  }
  const sidebar=document.querySelector('.sidebar');
  const nav = sidebar?.querySelector('.side-nav');
  const currentLink = nav?.querySelector('[aria-current="page"]');
  function revealCurrentLink() {
    if (!currentLink || sidebar.inert || !currentLink.getClientRects().length) return;
    const frame = nav.getBoundingClientRect();
    const link = currentLink.getBoundingClientRect();
    const margin = 8;
    if (link.bottom > frame.bottom - margin) nav.scrollTop += link.bottom - frame.bottom + margin;
    else if (link.top < frame.top + margin) nav.scrollTop += link.top - frame.top - margin;
  }
  function restoreCurrentLink() {
    const group = currentLink?.closest('details');
    if (group && !group.open) group.open = true;
    requestAnimationFrame(() => {
      revealCurrentLink();
      if (group) {
        const transitions = group.getAnimations({subtree:true})
          .filter(animation => Number.isFinite(animation.effect?.getComputedTiming().endTime));
        Promise.allSettled(transitions.map(animation => animation.finished)).then(revealCurrentLink);
      }
    });
  }
  const mobile=window.matchMedia('(max-width:767px)');
  const syncNavigation=()=>{
    if(!mobile.matches) app?.classList.remove('nav-open');
    const open=!!app?.classList.contains('nav-open');
    if(sidebar)sidebar.inert=mobile.matches&&!open;
    document.querySelectorAll('.nav-toggle').forEach(toggle=>toggle.setAttribute('aria-expanded',String(open)));
  };
  mobile.addEventListener('change', () => { syncNavigation(); requestAnimationFrame(revealCurrentLink); });
  syncNavigation();
  window.addEventListener('pageshow', restoreCurrentLink);
  document.fonts.ready.then(revealCurrentLink);
  sidebar?.addEventListener('click', event => {
    const link = event.target.closest('a[href]');
    if (!link || !mobile.matches || link.pathname !== location.pathname || link.search !== location.search || !link.hash) return;
    app.classList.remove('nav-open');
    syncNavigation();
    const heading = document.getElementById(link.hash.slice(1));
    if (heading) {
      heading.tabIndex = -1;
      heading.focus({preventScroll:true});
    }
  });
  document.querySelectorAll('.nav-toggle').forEach(button => button.addEventListener('click', () => {
    const open = app.classList.toggle('nav-open');
    document.querySelectorAll('.nav-toggle').forEach(toggle => toggle.setAttribute('aria-expanded', String(open)));
    syncNavigation();
    if (open) {
      restoreCurrentLink();
      (currentLink || nav?.querySelector('a'))?.focus({preventScroll:true});
    }
  }));
  document.addEventListener('keydown', event => {
    if (event.key === 'Escape' && app?.classList.contains('nav-open')) {
      app.classList.remove('nav-open');
      document.querySelectorAll('.nav-toggle').forEach(toggle => toggle.setAttribute('aria-expanded', 'false'));
      syncNavigation();
      document.querySelector('.nav-toggle')?.focus();
    }
  });
  function initializePageSize(select) {
    const choices=document.createElement('span');choices.className='page-size-choices';
    choices.setAttribute('role','group');choices.setAttribute('aria-label','Rows per page choices');
    for(const option of select.options){
      const button=document.createElement('button');button.type='button';button.textContent=option.text;
      button.setAttribute('aria-label',option.value+' rows per page');
      button.setAttribute('aria-pressed',String(select.value===option.value));
      button.addEventListener('click',()=>{select.value=option.value;const page=select.form.querySelector('[name="page"]');if(page)page.value='1';select.form.requestSubmit();});
      choices.append(button);
    }
    select.hidden=true;select.after(choices);
  }
  const $ = window.jQuery;
  app?.addEventListener('click', event => {
    const selection = event.target.closest('.select2-selection--single');
    if (selection?.closest('label')) {
      // Select2 already toggled on mousedown. A wrapping label would also click the native select.
      event.preventDefault();
      return;
    }
    const select = event.target;
    if (select.matches('select.select2-hidden-accessible:not([multiple]):enabled')) {
      // A click on the field label should open the same picker as a click on its arrow.
      event.preventDefault();
      $(select).select2('open');
    }
  });
  function initializeSelects(root) {
    root.querySelectorAll('select[data-page-size]:not([hidden])').forEach(initializePageSize);
    if (!$?.fn.select2) return;
    $(root).find('select:not([data-native], .select2-hidden-accessible)').each(function () {
      const node = this;
      const config = {placeholder:node.dataset.placeholder, width:'100%', minimumResultsForSearch:node.options.length > 6 ? 0 : Infinity};
      if (node.closest('dialog')) config.dropdownParent = $(node.closest('dialog'));
      if (node.dataset.optionsUrl) {
        config.minimumResultsForSearch = 0;
        config.ajax = {url:node.dataset.optionsUrl, dataType:'json', delay:250, cache:false,
          data:params => {
            const query = {q:params.term || '', page:params.page || 1};
            for (const key of ['scope','customer']) {
              const value = node.form?.querySelector('input[name='+key+']')?.value;
              if(value) query[key]=value;
            }
            return query;
          },
          processResults:data => ({results:data.results, pagination:{more:data.more}})};
      }
      $(node).select2(config);
      const name = node.getAttribute('aria-label') || node.name.replaceAll('_',' ');
      const searchLabel = 'Search ' + name;
      $(node).next('.select2').find('.select2-search__field').attr('aria-label', searchLabel);
      $(node).on('select2:open', () => {
        $('.select2-container--open .select2-search__field').attr('aria-label', searchLabel);
      });
    });
  }
  window.initializePanelSelects = initializeSelects;
  if (app) initializeSelects(app);
  document.querySelectorAll('[data-range-days]').forEach(button=>button.addEventListener('click',()=>{
    const form=button.closest('form'), end=new Date();end.setUTCHours(0,0,0,0);end.setUTCDate(end.getUTCDate()+1);
    const start=new Date(end);start.setUTCDate(start.getUTCDate()-Number(button.dataset.rangeDays));
    form.querySelector('[name="start"]').value=start.toISOString().slice(0,10);
    form.querySelector('[name="end"]').value=end.toISOString().slice(0,10);
  }));
  document.querySelectorAll('.app input[type="date"],.app input[type="datetime-local"]').forEach(input => {
    const withTime = input.type === 'datetime-local';
    input.type = 'text'; input.classList.add('desk-date-input');
    input.placeholder = withTime ? 'YYYY-MM-DDTHH:MM' : 'YYYY-MM-DD';
    input.pattern = withTime ? '[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}(:[0-9]{2})?' : '[0-9]{4}-[0-9]{2}-[0-9]{2}';
    input.setAttribute('aria-haspopup','dialog');
    const open = () => {
      if (document.querySelector('.desk-calendar')) return;
      const parsed = /^\d{4}-\d{2}-\d{2}/.test(input.value) ? new Date(input.value.slice(0,10)+'T12:00:00') : new Date();
      let shown = isNaN(parsed) ? new Date() : parsed;
      let selected = input.value.slice(0,10);
      const dialog = document.createElement('dialog');dialog.className='desk-calendar';dialog.setAttribute('aria-label','Choose date');
      const head=document.createElement('div');head.className='calendar-head';
      const previous=document.createElement('button');previous.type='button';previous.textContent='‹';previous.setAttribute('aria-label','Previous month');
      const month=document.createElement('strong');const next=document.createElement('button');next.type='button';next.textContent='›';next.setAttribute('aria-label','Next month');
      head.append(previous,month,next);const grid=document.createElement('div');grid.className='calendar-grid';dialog.append(head,grid);
      let time;
      if(withTime){const label=document.createElement('label');label.className='calendar-time';label.textContent='Time (UTC · HH:MM)';time=document.createElement('input');time.type='text';time.value=input.value.slice(11,16)||'00:00';time.pattern='([01][0-9]|2[0-3]):[0-5][0-9]';time.required=true;label.append(time);dialog.append(label);}
      const actions=document.createElement('div');actions.className='calendar-actions';const cancel=document.createElement('button');cancel.type='button';cancel.textContent='Cancel';cancel.onclick=()=>dialog.close();actions.append(cancel);
      const apply=document.createElement('button');apply.type='button';apply.textContent='Apply date';apply.onclick=()=>{if(!selected)return;if(time&&!time.reportValidity())return;input.value=selected+(time?'T'+time.value:'');input.dispatchEvent(new Event('change',{bubbles:true}));dialog.close();};actions.append(apply);dialog.append(actions);
      function render(){month.textContent=shown.toLocaleDateString('en',{month:'long',year:'numeric'});grid.replaceChildren();['Su','Mo','Tu','We','Th','Fr','Sa'].forEach(day=>{const el=document.createElement('span');el.textContent=day;grid.append(el);});const first=new Date(shown.getFullYear(),shown.getMonth(),1);for(let i=0;i<first.getDay();i++)grid.append(document.createElement('span'));const count=new Date(shown.getFullYear(),shown.getMonth()+1,0).getDate();for(let day=1;day<=count;day++){const value=shown.getFullYear()+'-'+String(shown.getMonth()+1).padStart(2,'0')+'-'+String(day).padStart(2,'0');const button=document.createElement('button');button.type='button';button.textContent=day;button.setAttribute('aria-label',value);if(value===selected)button.className='selected';button.onclick=()=>{selected=value;render();grid.querySelector('[aria-label="'+value+'"]')?.focus();};grid.append(button);}}
      previous.onclick=()=>{shown=new Date(shown.getFullYear(),shown.getMonth()-1,1);render();};next.onclick=()=>{shown=new Date(shown.getFullYear(),shown.getMonth()+1,1);render();};
      dialog.addEventListener('close',()=>{dialog.remove();input.focus();});document.body.append(dialog);render();dialog.showModal();
    };
    input.addEventListener('click',open);input.addEventListener('keydown',event=>{if(event.key==='ArrowDown'){event.preventDefault();open();}});
  });
})();
