(() => {
  // Bookmarks from the previous directory pointed to an in-page registration form.
  if (location.pathname === '/accounts/' && location.hash === '#add-account') {
    queueMicrotask(() => document.querySelector('.account-add')?.click());
  }
  const directory = document.querySelector('.accounts-directory');
  let filterAfterCreate;
  if (directory) {
    const filters = directory.querySelector('form');
    const notice = directory.querySelector('.directory-feedback');
    let active;
    async function filter(url) {
      active?.abort();
      const thisRequest = new AbortController();
      active = thisRequest;
      notice.textContent = 'Loading accounts…';
      try {
        const response = await fetch(url, {signal:thisRequest.signal, credentials:'same-origin', cache:'no-store'});
        if (!response.ok) throw new Error();
        const page = new DOMParser().parseFromString(await response.text(), 'text/html');
        const results = page.querySelector('[data-account-results]');
        const count = page.querySelector('.accounts-directory .count-pill');
        if (!results || !count) throw new Error();
        directory.querySelector('[data-account-results]').replaceWith(results);
        directory.querySelector('.count-pill').textContent = count.textContent;
        const size = page.querySelector('select[data-page-size]')?.value;
        filters.querySelectorAll('.page-size-choices button').forEach(button => {
          button.setAttribute('aria-pressed', String(button.textContent === size));
        });
        history.replaceState(null, '', url);
        notice.textContent = `Matching accounts: ${count.textContent}`;
      } catch (error) {
        if (error.name !== 'AbortError') notice.textContent = 'Account list could not be updated. Check your session and try again.';
      }
    }
    filterAfterCreate = () => filter(location.href);
    filters.addEventListener('change', event => {
      if (event.target.name === 'environment') filters.requestSubmit();
    });
    filters.addEventListener('submit', event => {
      event.preventDefault();
      filter(location.pathname + '?' + new URLSearchParams(new FormData(filters)));
    });
    directory.addEventListener('click', event => {
      const link = event.target.closest('.pagination a, .card-sorts a, .filter-actions a');
      if (!link || event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
      event.preventDefault();
      if (link.closest('.filter-actions')) {
        filters.reset();
        filters.elements.search.value = '';
        filters.elements.environment.value = '';
        const size = filters.querySelector('[data-page-size]');
        if (size) size.value = '10';
      }
      filter(link.href);
    });
  }
  // Fetch a fresh form on each open so every registration gets a distinct idempotency key.
  const app = document.querySelector('.app');
  let dialog;
  document.addEventListener('click', async event => {
    const link = event.target.closest('a[href="/accounts/new/"]');
    if (!app || !link || event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
    event.preventDefault();
    if (dialog?.open) return;
    const modal = document.createElement('dialog');
    dialog = modal;
    modal.className = 'account-modal';
    modal.setAttribute('aria-label', 'Add an MT5 account');
    app.append(modal);
    modal.textContent = 'Loading account form…';
    modal.showModal();
    modal.addEventListener('cancel', event => { if (modal.querySelector('[data-busy]')) event.preventDefault(); });
    modal.addEventListener('close', () => {
      const widgets = window.jQuery?.(modal).find('select.select2-hidden-accessible');
      if (widgets?.length) widgets.select2('destroy');
      modal.remove();
      (link.isConnected ? link : app.querySelector('.account-add'))?.focus();
    }, {once:true});
    try {
      const response = await fetch(link.href, {headers:{'X-Requested-With':'XMLHttpRequest'}, cache:'no-store'});
    if (response.redirected && new URL(response.url).pathname === '/billing/offers/') {
      location.assign(response.url);
      return;
    }
      const form = new DOMParser().parseFromString(await response.text(), 'text/html').querySelector('[data-registration]');
      if (!response.ok || !form) throw new Error();
      if (!modal.open) return;
      modal.replaceChildren(form);
      window.initializePanelSelects?.(form);
      form.querySelector('input:checked')?.focus();
    } catch {
      if (!modal.open) return;
      modal.textContent = 'The account form could not be loaded. ';
      const retry = document.createElement('a');
      retry.href = link.href;
      retry.textContent = 'Open registration page';
      retry.addEventListener('click', event => event.stopPropagation());
      const close = document.createElement('button');
      close.type = 'button';
      close.textContent = 'Close';
      close.onclick = () => modal.close();
      modal.append(retry, close);
      close.focus();
    }
  });

  function checkServerType(form) {
    const server = form.elements.server;
    const match = new RegExp(server.dataset.typedServer, 'i').exec(server.value.trim());
    const selected = form.elements.environment.value === 'live' ? 'Real' : 'Demo';
    const actual = match && (match[1].toLowerCase() === 'real' ? 'Real' : 'Demo');
    const message = actual && actual !== selected
      ? `You selected ${selected}, but ${server.value.trim()} is a ${actual} server. Choose ${actual} or enter a ${selected} server.`
      : '';
    const alert = form.querySelector('#server-type-error');
    alert.hidden = !message;
    alert.textContent = message;
    server.setCustomValidity(message);
    server.setAttribute('aria-invalid', String(Boolean(message)));
  }
  document.addEventListener('input', event => {
    if (event.target.matches('[data-registration] [data-typed-server]')) checkServerType(event.target.form);
  });
  document.addEventListener('change', event => {
    if (!event.target.matches('[data-registration] input[name=environment]')) return;
    checkServerType(event.target.form);
    event.target.form.closest('[data-registration]').querySelector('[data-registration-feedback]').replaceChildren();
  });
  async function request(root, form, refresh = false) {
    const registration = root.matches('[data-registration]');
    if (root.dataset.busy) return;
    const feedback = root.querySelector('[data-registration-feedback], [data-setup-feedback]');
    const body = form ? new FormData(form) : null;
    const action = body?.get('action');
    const pending = registration ? 'Checking your MT5 login and account eligibility. This can take up to two minutes…' : refresh ? 'Reading connection status…' :
      action === 'correct-type' ? 'Correcting account type…' : action === 'enroll' ? 'Saving protected credentials…' : 'Verifying the MT5 login. The first connection can take up to two minutes…';
    const buttons = Array.from(root.querySelectorAll('button:not(:disabled)'));
    root.dataset.busy = 'true';
    buttons.forEach(button => { button.disabled = true; });
    feedback.removeAttribute('role');
    feedback.className = 'setup-feedback notice';
    feedback.textContent = pending;
    feedback.scrollIntoView({block: 'nearest'});
    try {
      const response = await fetch(form?.getAttribute('action') || location.pathname, {
        method: refresh ? 'GET' : 'POST', body, credentials: 'same-origin', cache: 'no-store',
        headers: {'X-Requested-With':'XMLHttpRequest'},
      });
    if (response.redirected && new URL(response.url).pathname === '/billing/offers/') {
      location.assign(response.url);
      return;
    }
      if (response.redirected && new URL(response.url).pathname === '/login/') {
        throw new Error('Your owner or customer session expired. Sign in again before continuing.');
      }
      if (registration || response.headers.get('content-type')?.includes('application/json')) {
        const result = await response.json();
        if (registration && result.error) form.querySelector('[name=password]').value = '';
        if (!response.ok || result.error) throw new Error(result.error || 'The request could not be completed.');
        if (!result.url || !registration) throw new Error('Account status is unavailable.');
        const next = document.createElement('a');
        next.href = result.url;
        next.textContent = result.verified ? 'View connected account →' : 'Open connection details →';
        next.className = 'button primary';
        const password = form.querySelector('[name=password]');
        password.value = '';
        const retryPassword = result.status === 'BROKER_LOGIN_REJECTED';
        form.hidden = !retryPassword;
        if (retryPassword) {
          for (const name of ['label', 'login', 'server']) form.elements[name].readOnly = true;
          for (const mode of form.querySelectorAll('[name=environment]:not(:checked)')) mode.disabled = true;
        }
        if (directory) filterAfterCreate();
        feedback.classList.toggle('error', !result.verified);
        feedback.setAttribute('role', result.verified ? 'status' : 'alert');
        if (result.partner_title) {
          const title = document.createElement('strong');
          const detail = document.createElement('p');
          title.textContent = result.partner_title;
          detail.textContent = result.partner_detail;
          feedback.replaceChildren(title, detail);
        } else {
          feedback.textContent = result.message + ' ';
        }
        feedback.append(next);
        if (retryPassword) password.focus();
        else next.focus();
        return;
      }
      if (!response.ok) throw new Error(response.status === 403 ? 'Owner access is required for this action.' : 'The account check could not be confirmed. Refresh status before retrying.');
      const html = new DOMParser().parseFromString(await response.text(), 'text/html');
      const next = html.querySelector('[data-account-fields]');
      if (!next) throw new Error('The account status could not be confirmed. Refresh status before retrying.');
      root.replaceChildren(next);
      const message = next.querySelector('[data-setup-feedback]');
      if (refresh) {
        const refreshed = document.createElement('small');
        refreshed.textContent = 'Connection status refreshed.';
        message.append(refreshed);
      }
      message.focus();
      if (action === 'connect' || refresh) refreshAutomationCards();
    } catch (error) {
      feedback.className = 'setup-feedback error';
      feedback.setAttribute('role','alert');
      feedback.textContent = error instanceof TypeError || error instanceof SyntaxError
        ? 'The website could not confirm the result. Check the account status before retrying.' : error.message;
      feedback.scrollIntoView({block:'nearest'});
    } finally {
      delete root.dataset.busy;
      buttons.forEach(button => { button.disabled = false; });
    }
  }
  document.addEventListener('submit', event => {
    const root = event.target.closest('[data-registration], [data-account-setup]');
    if (!root) return;
    event.preventDefault();
    request(root, event.target);
  });
  document.addEventListener('click', event => {
    const close = event.target.closest('[data-close-registration]');
    if (close && dialog?.open) dialog.close();
    const refresh = event.target.closest('[data-refresh-status]');
    if (!refresh) return;
    event.preventDefault();
    request(refresh.closest('[data-account-setup]'), null, true);
  });
})();

document.addEventListener('submit', async event => {
  const form=event.target.closest('form[data-account-automation], form[data-account-resume]');
  if (!form) return;
  event.preventDefault();
  const button=form.querySelector('button');
  if (button.disabled) return;
  const feedback=form.closest('.account-automation').querySelector('.automation-feedback');
  const action=button.value;
  const data=new FormData(form);
  data.set('action',action);
  if(action==='resume'){form.dataset.requestId ||= crypto.randomUUID();data.set('request_id',form.dataset.requestId);}
  button.disabled=true;
  form.dataset.busy='true';
  feedback.textContent=action==='resume'?'Requesting account recovery…':action==='activate'?'Verifying the terminal and starting this account…':'Disabling automation…';
  try {
    const response=await fetch(form.getAttribute('action'),{method:'POST',body:data,credentials:'same-origin',
      headers:{'X-Requested-With':'XMLHttpRequest'}});
    if (response.redirected && new URL(response.url).pathname === '/billing/offers/') {
      location.assign(response.url);
      return;
    }
    if (response.redirected) throw new Error('Sign in again to manage this account.');
    const result=await response.json();
    if (!response.ok) throw new Error(result.error || 'Account action failed.');
    if(action!=='resume') {
      button.classList.toggle('primary',!result.activated);
      button.value=result.activated?'disable':'activate';
      button.textContent=result.activated?'Disable automation':'Activate trading';
      const resume=form.closest('.account-automation').querySelector('[data-account-resume]');
      if(resume){
        resume.hidden=!result.activated;
        resume.querySelector('button').disabled=!result.activated;
      }
    } else {
      delete form.dataset.requestId;
      form.dataset.followRecovery='true';
      form.dataset.recoveryAcknowledgement=result.message;
    }
    feedback.textContent=result.message;
  } catch(error) {
    feedback.textContent=error.message || 'Check account status before retrying.';
  } finally { delete form.dataset.busy; button.disabled=false; refreshAutomationCards(); }
});


let checkingCards=false;
async function refreshAutomationCards() {
  if (document.hidden || checkingCards) return;
  const cards=Array.from(document.querySelectorAll('[data-account-heartbeat]'));
  if (!cards.length) return;
  checkingCards=true;
  try {
    const params=new URLSearchParams();
    cards.forEach(card=>params.append('account',card.dataset.accountHeartbeat));
    const response=await fetch('/accounts/activity/?'+params,{cache:'no-store',credentials:'same-origin'});
    if (!response.ok || response.redirected) throw new Error();
    const states=await response.json();
    for (const card of cards) {
      const data=states[card.dataset.accountHeartbeat];
      if (!data) {showAccountHealth(card,{state:'Status unavailable',message:'We cannot confirm whether this account is listening. Try checking again shortly.'});continue;}
      const scope=card.closest('.account-automation');
      const notice=data.access_notice || {};
      const proof=data.partner_feedback;
      const panel=document.querySelector('[data-partner-result="'+CSS.escape(card.dataset.accountHeartbeat)+'"]');
      if (panel && proof && panel.dataset.state !== proof.state) {
        panel.dataset.state=proof.state;
        panel.querySelector('[data-partner-title]').textContent=proof.title;
        panel.querySelector('[data-partner-detail]').textContent=proof.detail;
        panel.querySelector('[data-partner-recover]').hidden=proof.state!=='conflict';
        panel.closest('[data-account-fields]').querySelectorAll('[data-partner-issue]').forEach(issue => {
          issue.textContent=proof.title;
          issue.hidden=proof.state==='verified';
        });
      }
      showAccountHealth(card,data,!!notice.title);
      const access=scope.querySelector('[data-account-access]');
      if(access){
        access.hidden=!notice.title;
        access.dataset.tone=notice.tone || 'neutral';
        access.querySelector('[data-access-title]').textContent=notice.title || '';
        access.querySelector('[data-access-message]').textContent=notice.message || '';
        const deadline=access.querySelector('[data-access-deadline]');
        deadline.hidden=!notice.deadline;
        deadline.textContent=notice.deadline?'Deadline: '+notice.deadline:'';
        const link=access.querySelector('[data-access-action]');
        link.hidden=!notice.action_url;
        link.href=notice.action_url || '#';
        link.textContent=notice.action || '';
      }
      const container=scope.closest('.broker-card') || scope;
      container.querySelectorAll('[data-slot-actions]').forEach(actions => { actions.inert=Boolean(notice.card_locked); });
      const resume=scope.querySelector('[data-account-resume]');
      if(resume){
        resume.hidden=!data.activated || notice.can_resume===false;
        const pending=['Recovering connection','Waiting for recovery','Waiting for MT5','Waiting for gateway'].includes(data.state);
        const ready=data.state==='Listening for signals';
        resume.querySelector('button').disabled=!data.activated || pending || ready || notice.can_resume===false || resume.dataset.busy==='true';
        resume.querySelector('button').textContent=ready?'Listening for signals':pending?'Recovering…':notice.resume_label || 'Resume trading';
        if(resume.dataset.followRecovery==='true') {
          // Polling can still return the old blocked state immediately after acceptance.
          // Keep the acknowledgement visible without hiding the recorded account status.
          if(pending || ready)delete resume.dataset.recoveryAcknowledgement;
          const acknowledgement=resume.dataset.recoveryAcknowledgement;
          scope.querySelector('.automation-feedback').textContent=ready?'Recovery complete. This account is listening for signals.':
            acknowledgement?acknowledgement+' Latest recorded status: '+(data.message || data.state):data.message || data.state;
          if(ready || data.state==='Disabled'){
            delete resume.dataset.followRecovery;
            delete resume.dataset.recoveryAcknowledgement;
          }
        }
      }
      const button=scope.querySelector('form[data-account-automation] button');
      if (button && button.form.dataset.busy!=='true') {
        button.disabled=!data.activated && notice.blocked && notice.can_resume===false && !notice.can_select;
        button.classList.toggle('primary',!data.activated);
        button.value=data.activated?'disable':'activate';
        button.textContent=data.activated?'Disable automation':'Activate trading';
      }
    }
  } catch {cards.forEach(card=>showAccountHealth(card,{state:'Status unavailable',message:'We cannot confirm whether this account is listening. Try checking again shortly.'}));}
  finally {checkingCards=false;}
}
function showAccountHealth(card,data,hidden=false) {
  const panel=card.closest('[data-account-health]');
  const failed=['Needs attention','Execution paused'].includes(data.state);
  const ready=data.state==='Listening for signals';
  const off=data.state==='Disabled';
  const unavailable=data.state==='Status unavailable';
  if(panel){
    panel.hidden=hidden;
    panel.dataset.tone=failed?'danger':ready?'success':off?'neutral':'warning';
    const title=failed?'Trading needs attention':ready?'Listening for signals':off?'Automation is off':unavailable?'Status could not be checked':'Recovery in progress';
    const heading=panel.querySelector('[data-health-title]');
    if(heading.textContent!==title)heading.textContent=title;
    panel.querySelector('[data-health-icon]').textContent=failed || unavailable?'!':ready?'✓':off?'i':'↻';
  }
  const message=data.message || (ready?'Ready to check new signals against this account’s trading rules.':off?'Activate trading when you are ready.':data.state);
  if(card.textContent!==message)card.textContent=message;
}
refreshAutomationCards();
setInterval(refreshAutomationCards,15000);
