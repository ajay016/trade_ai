(() => {
  // Bookmarks from the previous directory pointed to an in-page registration form.
  if (location.pathname === '/accounts/' && location.hash === '#add-account') {
    queueMicrotask(() => document.querySelector('.account-add')?.click());
  }
  let filterAfterCreate;
  function bindDirectory(directory) {
    if (!directory) return;
    const filters = directory.querySelector('form.table-filters');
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
        // The first registration moves Add account to the banner and introduces filters.
        const nextDirectory = page.querySelector('.accounts-directory');
        if (thisRequest.signal.aborted) return;
        if (!nextDirectory) throw new Error();
        if (!filters || nextDirectory.querySelector('.account-welcome')) {
          const banner = page.querySelector('.account-banner');
          if (!banner) throw new Error();
          document.querySelector('.account-banner').replaceWith(banner);
          directory.replaceWith(nextDirectory);
          window.initializePanelSelects?.(nextDirectory);
          bindDirectory(nextDirectory);
          document.dispatchEvent(new Event('tradehum:removal'));
          history.replaceState(null, '', url);
          return;
        }
        const results = page.querySelector('[data-account-results]');
        const count = page.querySelector('.accounts-directory .count-pill');
        if (!results || !count) throw new Error();
        directory.querySelector('[data-account-results]').replaceWith(results);
        document.dispatchEvent(new Event('tradehum:removal'));
        const usage = page.querySelector('[data-account-usage]');
        if (usage) document.querySelector('[data-account-usage]')?.replaceWith(usage);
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
    if (!filters) return;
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
  bindDirectory(document.querySelector('.accounts-directory'));
  document.addEventListener('tradehum:removed', () => filterAfterCreate?.());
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
  class RegistrationUnconfirmed extends Error {}

  async function registrationResult(form, body, feedback, checkOnly) {
    const options = {credentials:'same-origin', cache:'no-store', headers:{'X-Requested-With':'XMLHttpRequest'}};
    if (!checkOnly) {
      let response;
      try {
        response = await fetch(form.action, {...options, method:'POST', body, signal:AbortSignal.timeout(120000)});
      } catch {
        // A dropped response does not roll back an account that was already saved.
      }
      if (response?.redirected) {
        const target = new URL(response.url).pathname;
        if (target === '/billing/offers/') { location.assign(response.url); return; }
        if (target === '/login/') throw new Error('Sign in again to check this registration.');
      }
      if (response && response.status < 500 && response.headers.get('content-type')?.includes('application/json')) {
        const result = await response.json().catch(() => null);
        if (result?.url && response.ok) return result;
        if (result?.error && !result.check_registration) throw new Error(result.error);
      }
    }
    feedback.textContent = 'Checking whether your account was saved…';
    const receipt = await fetch(form.dataset.resultUrl, {...options, signal:AbortSignal.timeout(10000)})
      .catch(() => null);
    const saved = await receipt?.json().catch(() => null);
    if (receipt?.ok && saved?.found && saved.url) return saved;
    if (receipt?.status === 403) throw new Error('Sign in again to check this registration.');
    if (receipt?.status === 404 && saved?.found === false) {
      throw new RegistrationUnconfirmed('No saved account was found for this submission yet. Check again before retrying.');
    }
    throw new RegistrationUnconfirmed('The registration status is temporarily unavailable. Check again when the connection returns.');
  }

  async function request(root, form, refresh = false, trigger = null, checkOnly = false) {
    const registration = root.matches('[data-registration]');
    if (root.dataset.busy) return;
    const feedback = form?.closest('.panel-edit-dialog')?.querySelector('[data-edit-feedback]') ||
      root.querySelector('[data-registration-feedback], [data-setup-feedback]');
    const body = form && !checkOnly ? new FormData(form) : null;
    const action = body?.get('action');
    const inline = trigger && !registration && (refresh || action === 'connect');
    const pending = registration ? 'Checking your MT5 login and account eligibility. This can take up to two minutes…' : refresh ? 'Reading connection status…' :
      action === 'correct-type' ? 'Correcting account type…' : action === 'enroll' ? 'Saving protected credentials…' : 'Verifying the MT5 login. The first connection can take up to two minutes…';
    const buttons = Array.from(root.querySelectorAll('button:not(:disabled)'));
    root.dataset.busy = 'true';
    buttons.forEach(button => { button.disabled = true; });
    feedback.removeAttribute('role');
    feedback.className = 'setup-feedback notice';
    feedback.textContent = pending;
    if (inline) TradeHumCheckFeedback.show(trigger, feedback, 'pending', false);
    else feedback.scrollIntoView({block: 'nearest'});
    try {
      const result = registration ? await registrationResult(form, body, feedback, checkOnly) : null;
      if (registration && !result) return;
      const response = registration ? null : await fetch(form?.getAttribute('action') || location.pathname, {
        method: refresh ? 'GET' : 'POST', body, credentials: 'same-origin', cache: 'no-store',
        headers: {'X-Requested-With':'XMLHttpRequest'},
      });
      if (response?.redirected && new URL(response.url).pathname === '/billing/offers/') {
        if (inline) throw new Error('Choose an active package to check this account.');
        location.assign(response.url);
        return;
      }
      if (response?.redirected && new URL(response.url).pathname === '/login/') {
        throw new Error('Your owner or customer session expired. Sign in again before continuing.');
      }
      if (!registration && response.headers.get('content-type')?.includes('application/json')) {
        const failure = await response.json();
        throw new Error(failure.error || 'Account status is unavailable.');
      }
      if (registration) {
        const next = document.createElement('a');
        next.href = result.url;
        next.textContent = result.verified ? 'View connected account →' : 'Open connection details →';
        next.className = 'button primary';
        const password = form.querySelector('[name=password]');
        password.value = '';
        const retryPassword = !result.found && result.status === 'BROKER_LOGIN_REJECTED';
        if (!retryPassword) form.after(feedback);
        form.hidden = !retryPassword;
        if (retryPassword) {
          for (const name of ['label', 'login', 'server']) form.elements[name].readOnly = true;
          for (const mode of form.querySelectorAll('[name=environment]:not(:checked)')) mode.disabled = true;
        }
        filterAfterCreate?.();
        feedback.className = 'setup-feedback registration-result';
        const queued = ['SETUP_WAITING', 'SETUP_VERIFYING', 'REMOTE_VERIFICATION_PENDING',
          'CREDENTIALS_ENROLLED', 'LIVE_LOGIN_CHECKING', 'DEMO_LOGIN_CHECKING'].includes(result.status);
        feedback.setAttribute('role', result.verified || queued ? 'status' : 'alert');
        const actions = document.createElement('div');
        actions.className = 'registration-result-actions';
        const detail = document.createElement('p');
        if (result.partner_title) {
          const title = document.createElement('h3');
          title.textContent = result.partner_title;
          detail.textContent = (result.found ? result.message + ' ' : '') + result.partner_detail;
          feedback.replaceChildren(title, detail);
          if (result.partner_guide_url) {
            const guide = document.createElement('a');
            guide.href = result.partner_guide_url;
            guide.target = '_blank';
            guide.rel = 'noopener';
            guide.className = 'partner-guide-button';
            guide.textContent = 'Link my Exness account ↗';
            actions.append(guide);
            next.className = 'button';
          }
        } else {
          detail.textContent = result.message;
          feedback.replaceChildren(detail);
        }
        actions.append(next);
        feedback.append(actions);
        if (retryPassword) password.focus();
        else actions.firstElementChild.focus();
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
        const verified = next.querySelector('.verified-heading');
        refreshed.textContent = verified && !message.textContent.trim()
          ? 'Connection status refreshed. ' + verified.textContent + '.' : 'Connection status refreshed.';
        message.append(refreshed);
      }
      if (inline) {
        const refreshLink = next.querySelector('[data-refresh-status]');
        const target = refresh ? refreshLink : next.querySelector('input[value="connect"]')?.form?.querySelector('button[type=submit], button') || refreshLink;
        if (target) TradeHumCheckFeedback.show(target, message, message.querySelector('[role=alert]') ? 'error' : 'success');
      }
      message.focus();
      if (action === 'connect' || action === 'enroll' || refresh) refreshAutomationCards();
    } catch (error) {
      if (registration) form.elements.password.value = '';
      feedback.className = 'setup-feedback error';
      feedback.setAttribute('role','alert');
      feedback.textContent = error instanceof TypeError || error instanceof SyntaxError
        ? 'The website could not confirm the result. Check the account status before retrying.' : error.message;
      if (registration && error instanceof RegistrationUnconfirmed) {
        const check = document.createElement('button');
        check.type = 'button';
        check.textContent = 'Check registration again';
        check.addEventListener('click', () => request(root, form, false, check, true));
        feedback.append(' ', check);
      }
      if (inline) TradeHumCheckFeedback.show(trigger, feedback, 'error');
      else feedback.scrollIntoView({block:'nearest'});
    } finally {
      delete root.dataset.busy;
      buttons.forEach(button => { button.disabled = false; });
    }
  }
  document.addEventListener('submit', event => {
    if (event.target.matches('[data-partner-recheck]')) {
      return;
    }
    const root = event.target.closest('[data-registration], [data-account-setup]');
    if (!root) return;
    event.preventDefault();
    request(root, event.target, false, event.submitter);
  });
  document.addEventListener('click', event => {
    const close = event.target.closest('[data-close-registration]');
    if (close && dialog?.open) dialog.close();
    const refresh = event.target.closest('[data-refresh-status]');
    if (!refresh) return;
    event.preventDefault();
    request(refresh.closest('[data-account-setup]'), null, true, refresh);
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
  const originalLabel=button.textContent;
  const resumeForm=form.closest('.account-automation').querySelector('[data-account-resume]');
  if (resumeForm) resumeForm.dataset.actionVersion=String(Number(resumeForm.dataset.actionVersion || 0)+1);
  const data=new FormData(form);
  data.set('action',action);
  if(action==='resume'){form.dataset.requestId ||= crypto.randomUUID();data.set('request_id',form.dataset.requestId);}
  button.disabled=true;
  form.dataset.busy='true';
  if(action==='resume') {
    button.setAttribute('aria-busy','true');
    button.textContent='Requesting recovery…';
  }
  feedback.classList.remove('error');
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
        resume.querySelector('button').disabled=true;
      }
    } else {
      delete form.dataset.requestId;
      form.dataset.followRecovery='true';
      form.dataset.recoveryAcknowledgement=result.message;
      button.textContent='Recovery requested';
    }
    feedback.textContent=result.message;
  } catch(error) {
    if(action==='resume') {
      delete form.dataset.followRecovery;
      delete form.dataset.recoveryAcknowledgement;
      button.removeAttribute('aria-busy');
      button.textContent=originalLabel;
    }
    feedback.classList.add('error');
    feedback.textContent=error.message || 'Check account status before retrying.';
  } finally {
    delete form.dataset.busy;
    // Discard activity reads started before the server finished this action.
    if (resumeForm) resumeForm.dataset.actionVersion=String(Number(resumeForm.dataset.actionVersion || 0)+1);
    // A stale Activate click must stay locked until the fresh status arrives.
    button.disabled=action==='activate' && button.value==='activate' || action==='resume' && form.dataset.followRecovery==='true';
    refreshAutomationCards();
  }
});


let activeCardRefresh=null;
let queuedCardRefresh=null;
function refreshAutomationCards() {
  if (document.hidden) return;
  if (activeCardRefresh) {
    // The in-flight read may predate a completed verification or account action.
    // All requests made during that read can share one subsequent snapshot.
    if (!queuedCardRefresh) {
      queuedCardRefresh=activeCardRefresh.then(() => {
        queuedCardRefresh=null;
        return refreshAutomationCards();
      });
    }
    return queuedCardRefresh;
  }
  activeCardRefresh=readAutomationCards().finally(() => { activeCardRefresh=null; });
  return activeCardRefresh;
}
async function readAutomationCards() {
  const cards=Array.from(document.querySelectorAll('[data-account-heartbeat]'));
  if (!cards.length) return;
  try {
    const params=new URLSearchParams();
    const versions=new Map(cards.map(card=>{
      const form=card.closest('.account-automation').querySelector('[data-account-resume]');
      return [card, form?.dataset.actionVersion || '0'];
    }));
    cards.forEach(card=>params.append('account',card.dataset.accountHeartbeat));
    const response=await fetch('/accounts/activity/?'+params,{cache:'no-store',credentials:'same-origin'});
    if (!response.ok || response.redirected) throw new Error();
    const states=await response.json();
    for (const card of cards) {
      const data=states[card.dataset.accountHeartbeat];
      if (data?.deleting || !data) {
        const item = card.closest('.broker-card');
        if (item) {
          const state = document.createElement('div');
          state.className = 'deletion-progress';
          state.setAttribute('role','status');
          state.dataset.terminalCleanup = card.dataset.accountHeartbeat;
          state.textContent = data?.deleting ? 'Deletion in progress. Account actions are locked.' : 'This account is no longer available.';
          const heading = document.createElement('h3');
          heading.textContent = item.querySelector('h3')?.textContent || 'Account';
          item.replaceChildren(heading, state);
          document.dispatchEvent(new Event("tradehum:removal"));
          continue;
        }
        const details = card.closest('main') || card.closest('.account-automation');
        if (details) {
          const state = document.createElement('div');
          state.className = 'deletion-progress';
          state.dataset.terminalCleanup = card.dataset.accountHeartbeat;
          state.setAttribute('role', 'status');
          state.textContent = 'Account actions are unavailable.';
          const link = document.createElement('a');
          link.href = '/accounts/';
          link.textContent = 'Back to accounts';
          details.replaceChildren(state, link);
          document.dispatchEvent(new Event('tradehum:removal'));
        }
        continue;
      }
      const scope=card.closest('.account-automation');
      const resume=scope.querySelector('[data-account-resume]');
      if (resume?.dataset.busy==='true' || (resume?.dataset.actionVersion || '0')!==versions.get(card)) continue;
      const notice=data.access_notice || {};
      const login=scope.closest('.broker-card, .account-detail-grid')?.querySelector('[data-login-status]');
      if (login && data.connection_label) {
        const label=notice.verification_required && login.classList.contains('card-state')
          ? 'MT5 login unverified' : data.connection_label;
        if (login.textContent!==label) login.textContent=label;
        login.classList.toggle('is-verified',Boolean(data.login_verified && !notice.verification_required));
      }
      if (notice.verification_required && scope.dataset.waitingForLogin!=='true') {
        scope.querySelector('.automation-feedback').textContent='';
      }
      scope.dataset.waitingForLogin=String(Boolean(notice.verification_required));
      if(data.resume_pending && notice.can_resume!==false) {
        data.state='Recovering connection';
        data.message='Recovery requested. Waiting for the trading service to confirm this account’s status.';
      }
      const proof=data.partner_feedback;
      const verifiedBadge = scope.closest('.broker-card')?.querySelector('[data-affiliation-verified]');
      if (verifiedBadge) verifiedBadge.hidden = proof?.state !== 'verified';
      document.querySelectorAll('[data-partner-recheck="'+CSS.escape(card.dataset.accountHeartbeat)+'"]').forEach(form => {
        form.dataset.eligible = String(Boolean(notice.can_recheck_partner));
        form.hidden = !notice.can_recheck_partner && !form.matches('[aria-busy="true"]') && !form.querySelector('.check-feedback.is-open');
        form.querySelector('button[type=submit]').disabled = !notice.can_recheck_partner || form.matches('[aria-busy="true"]');
        form.querySelector('[data-partner-check-time]').textContent = notice.partner_check_time ? 'Last check: '+notice.partner_check_time : '';
      });
      const panel=document.querySelector('[data-partner-result="'+CSS.escape(card.dataset.accountHeartbeat)+'"]');
      if (panel && proof && panel.dataset.state !== proof.state) {
        panel.dataset.state=proof.state;
        panel.querySelector('[data-partner-title]').textContent=proof.title;
        panel.querySelector('[data-partner-detail]').textContent=proof.detail;
        panel.querySelector('[data-partner-guide]').hidden=proof.state!=='not_listed';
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
      if(resume){
        resume.hidden=!data.activated || notice.can_resume===false;
        const pending=['Recovering connection','Waiting for recovery','Waiting for MT5','Waiting for gateway'].includes(data.state);
        const waitingForFeed=data.state==='Waiting for Telegram publisher';
        const ready=data.state==='Listening for signals';
        resume.querySelector('button').setAttribute('aria-busy',String(pending));
        resume.querySelector('button').disabled=!data.activated || pending || ready || waitingForFeed || notice.can_resume===false || resume.dataset.busy==='true';
        resume.querySelector('button').textContent=ready?'Listening for signals':pending?'Recovering…':waitingForFeed?'Waiting for signal feed':notice.resume_label || 'Resume trading';
        if(resume.dataset.followRecovery==='true') {
          // Polling can still return the old blocked state immediately after acceptance.
          // Keep the acknowledgement visible without hiding the recorded account status.
          if(pending || ready || waitingForFeed)delete resume.dataset.recoveryAcknowledgement;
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
    const recovering=['Recovering connection','Waiting for recovery','Waiting for MT5','Waiting for gateway'].includes(data.state);
    const title=failed?'Trading needs attention':ready?'Listening for signals':off?'Automation is off':unavailable?'Status could not be checked':recovering?'Recovery in progress':data.state==='Waiting for Telegram publisher'?'Waiting for signal feed':data.state;
    const heading=panel.querySelector('[data-health-title]');
    if(heading.textContent!==title)heading.textContent=title;
    panel.querySelector('[data-health-icon]').textContent=failed || unavailable?'!':ready?'✓':off?'i':'↻';
  }
  const message=data.message || (ready?'Ready to check new signals against this account’s trading rules.':off?'Activate trading when you are ready.':data.state);
  if(card.textContent!==message)card.textContent=message;
}
refreshAutomationCards();
setInterval(refreshAutomationCards,15000);
