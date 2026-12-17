(() => {
  // The editor can be replaced by a status refresh or opened in a dialog.
  function reveal(button, show) {
    const input = button.closest('.mt5-password-input').querySelector('input[name=password]');
    input.type = show ? 'text' : 'password';
    button.title = show ? 'Hide MT5 password' : 'Show MT5 password';
    button.setAttribute('aria-label', button.title);
  }
  document.addEventListener('click', event => {
    const button = event.target.closest('[data-mt5-reveal]');
    if (button) reveal(button, button.closest('.mt5-password-input').querySelector('input').type === 'password');
  });
  function maskPasswords(root) {
    root.querySelectorAll('[data-mt5-reveal]').forEach(button => reveal(button, false));
  }
  document.addEventListener('reset', event => maskPasswords(event.target));
  document.addEventListener('close', event => maskPasswords(event.target), true);
  window.addEventListener('pagehide', () => maskPasswords(document));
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
          refreshAutomationCards();
          history.replaceState(null, '', url);
          return;
        }
        const results = page.querySelector('[data-account-results]');
        const count = page.querySelector('.accounts-directory .count-pill');
        if (!results || !count) throw new Error();
        directory.querySelector('[data-account-results]').replaceWith(results);
        document.dispatchEvent(new Event('tradehum:removal'));
        refreshAutomationCards();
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
  let opening;
  document.addEventListener('click', async event => {
    const link = event.target.closest('a[href="/accounts/new/"]');
    if (!app || !link || event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
    event.preventDefault();
    if (opening || dialog?.open) return;

    // Keep the page interactive until there is content for the dialog.
    opening = new AbortController();
    const cancel = event => { if (event.key === 'Escape') opening.abort(); };
    document.addEventListener('keydown', cancel);
    const timeout = setTimeout(() => opening.abort(new DOMException('Timed out', 'TimeoutError')), 30000);
    link.setAttribute('aria-busy', 'true');
    link.setAttribute('aria-disabled', 'true');
    let content;
    try {
      const response = await fetch(link.href, {
        headers:{'X-Requested-With':'XMLHttpRequest'}, cache:'no-store', signal:opening.signal
      });
      if (response.redirected && new URL(response.url).pathname === '/billing/offers/') {
        location.assign(response.url);
        return;
      }
      if (!response.ok) throw new Error();
      content = new DOMParser().parseFromString(await response.text(), 'text/html').querySelector('[data-registration]');
      if (!content) throw new Error();
    } catch (error) {
      if (error.name === 'AbortError') return;
      content = document.createElement('section');
      content.className = 'register-room';
      content.innerHTML = `
        <header><h2>Couldn’t open the account form</h2>
          <button type="button" class="dismiss-register" data-close-registration aria-label="Close">×</button>
        </header>
        <div class="mt5-register-form">
          <p>Try again or open the form on a separate page.</p>
          <a class="button primary">Open registration page</a>
        </div>`;
      const retry = content.querySelector('a');
      retry.href = link.href;
      retry.addEventListener('click', event => event.stopPropagation());
    } finally {
      clearTimeout(timeout);
      document.removeEventListener('keydown', cancel);
      opening = null;
      link.removeAttribute('aria-busy');
      link.removeAttribute('aria-disabled');
    }
    if (!link.isConnected || app.querySelector('dialog[open]')) return;
    const modal = document.createElement('dialog');
    dialog = modal;
    modal.className = 'account-modal';
    modal.setAttribute('aria-label', 'Add an MT5 account');
    modal.append(content);
    app.append(modal);
    modal.addEventListener('cancel', event => { if (modal.querySelector('[data-busy]')) event.preventDefault(); });
    modal.addEventListener('close', () => {
      const widgets = window.jQuery?.(modal).find('select.select2-hidden-accessible');
      if (widgets?.length) widgets.select2('destroy');
      modal.remove();
      (link.isConnected ? link : app.querySelector('.account-add'))?.focus();
    }, {once:true});
    window.initializePanelSelects?.(content);
    modal.showModal();
    content.querySelector('input:checked')?.focus();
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

  function showRejection(message, code) {
    let title = 'Account not added';
    let detail = 'Review the details and try again. Your password has been cleared.';
    let links = [];
    if (code === 'partner_conflict') {
      title = 'Exness profile already registered';
      detail = 'All MT5 accounts under one Exness profile must use the same TradeHum account, even if their login numbers differ. No account was added. Sign out and sign in to your original TradeHum account. If you cannot sign in, recover access or contact support.';
      links = [['Recover access', '/forgot-password/']];
    } else if (code === 'partner_missing') {
      title = 'Exness partner affiliation required';
      detail = 'Only accounts listed under TradeHum’s Exness partnership can be added. If you recently linked your profile, wait for the new account to appear in the report and try again. No account was added.';
      links = [['How to link your account', '/exness-partner/']];
    } else if (code === 'partner_unavailable' || code === 'partner_busy') {
      title = 'Verification could not be completed';
      detail = 'No account was added. Your subscription is unchanged. You do not need to pay again.';
    } else if (/already registered|identity is already/i.test(message)) {
      title = 'MT5 account already registered';
      detail = 'The same MT5 login and server can only be registered once. Check your existing accounts or recover your original profile.';
    } else if (/covers|subscription|package|account limit/i.test(message)) {
      title = 'Check your subscription';
      detail = 'Review your current plan and account allowance before adding another account.';
      links = [['Review packages', '/billing/offers/']];
    } else if (/server/i.test(message)) {
      title = 'Check the MT5 server';
      detail = 'Copy the exact server name from your Exness account details and check that the account type matches.';
    } else if (/password|login|credentials/i.test(message)) {
      title = 'Check your MT5 login';
      detail = 'Use your numeric MT5 login and trading password, not your Exness website password. The password field has been cleared.';
    } else if (/prepare access|hosting|space|capacity/i.test(message)) {
      title = 'Waiting for account setup';
      detail = 'We will email you when you can add your account. You do not need to purchase another package.';
    }
    window.tradeHumFeedback({title, reason:message, detail, links});
  }
  document.addEventListener('invalid', event => {
    if (event.target.matches('[data-registration] [data-typed-server]') && event.target.validity.customError) {
      event.preventDefault();
      showRejection(event.target.validationMessage);
    }
  }, true);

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
        if (result?.error && !result.check_registration) throw Object.assign(new Error(result.error), {reason:result.reason});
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
    if (form) maskPasswords(form);
    const feedback = form?.closest('.panel-edit-dialog')?.querySelector('[data-edit-feedback]') ||
      root.querySelector('[data-registration-feedback], [data-setup-feedback]');
    const body = form && !checkOnly ? new FormData(form) : null;
    const action = body?.get('action');
    const inline = trigger && !registration && (refresh || action === 'connect');
    const pending = registration ? 'Checking your MT5 login and account eligibility. This can take up to two minutes…' : refresh ? 'Reading connection status…' :
      action === 'pause-verification' ? 'Stopping automatic checks…' : action === 'resume-verification' ? 'Resuming verification…' :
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
          'CREDENTIALS_ENROLLED', 'LIVE_LOGIN_CHECKING', 'DEMO_LOGIN_CHECKING', 'INITIAL_CONNECTION_REFRESH'].includes(result.status);
        feedback.setAttribute('role', result.verified || queued || result.follow_verification ? 'status' : 'alert');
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
        if (queued || result.follow_verification) {
          const account = new URL(next.href).pathname.match(/^\/accounts\/([a-f0-9-]+)\/connection\/$/i);
          if (account) {
            feedback.dataset.registeredAccount = account[1];
            feedback.dataset.fastUntil = String(performance.now()+120000);
            refreshAutomationCards();
          }
        }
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
      refreshAutomationCards();
    } catch (error) {
      if (registration) form.elements.password.value = '';
      feedback.className = 'setup-feedback error';
      feedback.setAttribute('role','alert');
      feedback.textContent = error instanceof TypeError || error instanceof SyntaxError
        ? 'The website could not confirm the result. Check the account status before retrying.' : error.message;
      if (registration && !(error instanceof RegistrationUnconfirmed)) showRejection(feedback.textContent, error.reason);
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
  delete feedback.dataset.uncertain;
  if (action==='activate') button.textContent='Checking MT5…';
  if(action==='resume') {
    button.setAttribute('aria-busy','true');
    button.textContent='Requesting recovery…';
  }
  feedback.classList.remove('error');
  delete feedback.dataset.activating;
  feedback.textContent=action==='resume'?'Requesting account recovery…':action==='activate'?'Checking your MT5 connection and trading permissions…':'Disabling automation…';
  let failure='';
  try {
    const response=await fetch(form.getAttribute('action'),{method:'POST',body:data,credentials:'same-origin',
      signal:AbortSignal.timeout(245000),headers:{'X-Requested-With':'XMLHttpRequest',Accept:'application/json'}});
    if (response.redirected && new URL(response.url).pathname === '/billing/offers/') {
      location.assign(response.url);
      return;
    }
    if (response.redirected || response.status===401) {
      failure='Sign in again to manage this account.';
      throw new Error();
    }
    const json=response.headers.get('content-type')?.split(';')[0].trim()==='application/json';
    const result=json ? await response.json().catch(()=>null) : null;
    if (!response.ok || typeof result?.message!=='string' ||
        (action!=='resume' && typeof result.activated!=='boolean')) {
      if (!response.ok && typeof result?.error==='string') failure=result.error;
      else if (response.status===403) failure='Refresh the page and check your access to this account.';
      throw new Error();
    }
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
    if (action==='activate') feedback.dataset.activating=result.verification_pending?'checking':'true';
  } catch {
    if(action==='resume') {
      delete form.dataset.followRecovery;
      delete form.dataset.recoveryAcknowledgement;
      button.removeAttribute('aria-busy');
      button.textContent=originalLabel;
    }
    if (action==='activate') button.textContent=originalLabel;
    // Proxies may return HTML while the original POST is still executing.
    // Reconcile from the normal status feed. Never replay an automation action.
    if (!failure) feedback.dataset.uncertain=action;
    feedback.classList.add('error');
    feedback.textContent=failure || 'The response was interrupted. Checking your latest trading status…';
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
let refreshTimer;
let lastFullRead=0;
function scheduleCardRefresh() {
  clearTimeout(refreshTimer);
  if (document.hidden || !document.querySelector('[data-account-heartbeat], [data-registered-account]')) return;
  const busy = document.querySelector('[data-fast-refresh]');
  refreshTimer=setTimeout(() => refreshAutomationCards(Boolean(busy)), busy ? 2000 : 15000);
}
function refreshAutomationCards(fastOnly=false) {
  clearTimeout(refreshTimer);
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
  activeCardRefresh=readAutomationCards(fastOnly).finally(() => {
    activeCardRefresh=null;
    scheduleCardRefresh();
  });
  return activeCardRefresh;
}

async function refreshConnectionFields(data) {
  const root=document.querySelector('[data-account-setup]');
  const fields=root?.querySelector('[data-account-fields]');
  if (!fields || !data.connection_stamp) return;
  const sameLogin=fields.dataset.connectionStamp===data.connection_stamp;
  const checks=fields.querySelector('.prerequisite-pair');
  if (sameLogin && (!checks || !fields.dataset.tradingState || fields.dataset.tradingState===data.state)) {
    fields.dataset.tradingState=data.state;
    return;
  }
  // A background status change must never discard an edit or overwrite a submitted form.
  const editing=() => root.dataset.busy || !fields.isConnected || document.querySelector('dialog[open]') ||
    fields.querySelector('[aria-busy="true"], .credential-editor:focus-within, details.credential-replacement[open]') ||
    Array.from(fields.querySelectorAll('.credential-editor input[name=login], .credential-editor input[name=password]')).some(input=>input.value);
  if (editing()) return;
  const response=await fetch(location.pathname, {cache:'no-store', credentials:'same-origin',
    signal:AbortSignal.timeout(10000), headers:{'X-Requested-With':'XMLHttpRequest'}});
  if (!response.ok || response.redirected) throw new Error();
  const next=new DOMParser().parseFromString(await response.text(),'text/html').querySelector('[data-account-fields]');
  if (!next) throw new Error();
  if (!editing()) {
    if (sameLogin && checks && next.dataset.connectionStamp===data.connection_stamp && next.querySelector('.prerequisite-pair')) {
      checks.replaceWith(next.querySelector('.prerequisite-pair'));
      fields.dataset.tradingState=data.state;
      return;
    }
    fields.querySelectorAll('details[open]').forEach(section => {
      if (section.classList.contains('setup-reference') || section.classList.contains('contract-specs')) {
        const target=next.querySelector('details.'+section.classList[0]);
        if (target) target.open=true;
      }
    });
    next.dataset.tradingState=data.state;
    fields.replaceWith(next);
  }
}

function updateRegistration(feedback, data) {
  if (!feedback?.isConnected) return;
  const detail=feedback.querySelector('p');
  const link=feedback.querySelector('.registration-result-actions a:last-child');
  if (!detail || !link) return;
  if (!data || data.deleting) {
    feedback.textContent=data ? 'This account is being deleted.' : 'This account is no longer available.';
    feedback.removeAttribute('data-fast-refresh');
    delete feedback.dataset.registeredAccount;
    return;
  }
  if (!data.connection_label) return;
  // Keep the email instructions visible while a new account waits for setup.
  if (data.setup_pending && !data.checking_login && !data.retrying_login) {
    feedback.removeAttribute('data-fast-refresh');
    return;
  }
  const proof=data.partner_feedback;
  const verified=data.login_verified;
  const complete=verified && (!proof || proof.state==='verified');
  const pending=data.checking_login || data.retrying_login || data.setup_pending ||
    (verified && ['pending','affiliated'].includes(proof?.state));
  const notice=data.access_notice;
  let title=feedback.querySelector('h3');
  if (!title) {
    title=document.createElement('h3');
    detail.before(title);
  }
  const heading=verified || pending ? data.connection_label : notice?.title || data.connection_label;
  const message=verified ? [proof?.title, notice?.permission_restricted && notice.title].filter(Boolean).join(' · ')
    : data.retrying_login ? 'We’ll retry automatically. Your account is saved.'
    : data.checking_login ? 'Account saved. This window will update automatically.'
    : notice?.message || 'Open connection details to review this account.';
  if (title.textContent!==heading) title.textContent=heading;
  if (detail.textContent!==message) detail.textContent=message;
  detail.hidden=!message;
  const label=complete?'View connected account →':'Open connection details →';
  if (link.textContent!==label) link.textContent=label;
  feedback.dataset.result=complete?'verified':pending?'pending':'attention';
  feedback.setAttribute('role',complete || pending?'status':'alert');
  // Keep following this exact registration for as long as the result is open.
  // Login, retries and the partner report can all finish on different polls.
  feedback.toggleAttribute('data-fast-refresh', Boolean(pending && performance.now()<Number(feedback.dataset.fastUntil)));
}

async function readAutomationCards(fastOnly) {
  const full=!fastOnly || performance.now()-lastFullRead>=15000;
  if (full) lastFullRead=performance.now();
  const registration=document.querySelector('[data-registered-account]');
  const pollRegistration=registration && (full || registration.hasAttribute('data-fast-refresh'));
  // A receipt can still be waiting for a partner check after the card has
  // finished checking the login. Update both from the same response.
  const cards=Array.from(document.querySelectorAll('[data-account-heartbeat]')).filter(card =>
    full || card.hasAttribute('data-fast-refresh') ||
    (pollRegistration && card.dataset.accountHeartbeat===registration.dataset.registeredAccount));
  if (!cards.length && !pollRegistration) return;
  try {
    const versions=new Map(cards.map(card=>{
      const form=card.closest('.account-automation').querySelector('[data-account-resume]');
      return [card, form?.dataset.actionVersion || '0'];
    }));
    const ids=new Set(cards.map(card=>card.dataset.accountHeartbeat));
    if (pollRegistration) ids.add(registration.dataset.registeredAccount);
    const keys=Array.from(ids);
    const states={};
    for (let i=0; i<keys.length; i+=100) {
      const params=new URLSearchParams(keys.slice(i,i+100).map(id=>['account',id]));
      const response=await fetch('/accounts/activity/?'+params,{cache:'no-store',credentials:'same-origin',signal:AbortSignal.timeout(10000)});
      if (!response.ok || response.redirected) throw new Error();
      Object.assign(states,await response.json());
    }
    if (registration && ids.has(registration.dataset.registeredAccount)) {
      updateRegistration(registration,states[registration.dataset.registeredAccount]);
    }
    for (const card of cards) {
      if (!card.isConnected) continue;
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
      if (scope.querySelector('form[data-busy="true"]') || (resume?.dataset.actionVersion || '0')!==versions.get(card)) continue;
      const notice=data.access_notice || {};
      const item=scope.closest('.broker-card, .account-detail-grid');
      const login=item?.querySelector('[data-login-status]');
      if (login && data.connection_label) {
        if (login.textContent!==data.connection_label) login.textContent=data.connection_label;
        login.classList.toggle('is-verified',Boolean(data.login_verified));
        const link=item.querySelector('[data-connection-link]');
        if (link) link.textContent=data.view_connection?'View connection':'Connect account';
      }
      if ('setup_state' in data) {
        scope.hidden=scope.inert=Boolean(data.setup_state);
        const hint=item?.querySelector('[data-setup-hint]');
        if (hint) hint.hidden=!scope.hidden;
        const controls=scope.closest('#trading-controls');
        if (controls) {
          controls.hidden=scope.hidden;
          document.querySelector('[data-controls-link]').hidden=scope.hidden;
        }
      }
      if (notice.verification_required && scope.dataset.waitingForLogin!=='true') {
        scope.querySelector('.automation-feedback').textContent='';
      }
      scope.dataset.waitingForLogin=String(Boolean(notice.verification_required));
      if(data.resume_pending && notice.can_resume!==false) {
        data.state='Recovering connection';
        data.message='Recovery requested. We’re checking your account before resuming trading.';
      }
      const starting=data.state==='Waiting for worker' || data.state==='Starting trading';
      const recovering=['Recovering connection','Waiting for recovery','Waiting for MT5','Waiting for gateway'].includes(data.state);
      const waitingForFeed=['Waiting for Telegram publisher','Waiting for signal feed'].includes(data.state);
      const ready=data.state==='Listening for signals';
      const feedback=scope.querySelector('.automation-feedback');
      const uncertain=feedback.dataset.uncertain;
      if (uncertain) {
        const confirmed=uncertain==='disable' ? !data.activated :
          uncertain==='resume' ? ready || recovering || data.resume_pending : data.activated;
        if (confirmed) {
          feedback.classList.remove('error');
          feedback.textContent='';
          delete feedback.dataset.uncertain;
        } else if (data.mt5_check_pending) {
          feedback.textContent='Your MT5 check is still in progress. This page will update automatically.';
        } else {
          feedback.textContent=data.activated ?
            'The request was not confirmed. Automation is still enabled. Review the account status before retrying.' :
            'Activation was not confirmed. Automation is off. Review your MT5 connection before retrying.';
        }
      }
      if (feedback.dataset.activating && (feedback.dataset.activating==='checking' ||
          ready || (!starting && !notice.pending_activation && !recovering))) {
        feedback.textContent='';
        delete feedback.dataset.activating;
      }
      // A long wait (for example an account awaiting approval) must not keep a
      // directory polling at the short activation interval indefinitely.
      const transition=data.mt5_check_pending || data.checking_login || data.retrying_login || data.setup_pending || notice.pending_activation ||
        (data.login_verified && data.partner_feedback?.state==='pending') ||
        starting || recovering || waitingForFeed || data.resume_pending;
      const phase=transition ? data.connection_label+'|'+data.state : '';
      if (phase!==card.dataset.refreshPhase) {
        card.dataset.refreshPhase=phase;
        card.dataset.fastUntil=String(performance.now()+120000);
      }
      card.toggleAttribute('data-fast-refresh',Boolean(transition && performance.now()<Number(card.dataset.fastUntil)));
      const proof=data.partner_feedback;
      const verifiedBadge = scope.closest('.broker-card')?.querySelector('[data-affiliation-verified]');
      if (verifiedBadge) {
        verifiedBadge.hidden = !['verified','affiliated'].includes(proof?.state);
        if (!verifiedBadge.hidden) verifiedBadge.textContent=proof.title;
      }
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
      showAccountHealth(card,data,Boolean(notice.blocked || notice.pending_activation));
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
        const pending=recovering || starting;
        resume.querySelector('button').setAttribute('aria-busy',String(pending));
        resume.querySelector('button').disabled=!data.activated || pending || ready || waitingForFeed || notice.can_resume===false || resume.dataset.busy==='true';
        resume.querySelector('button').textContent=ready?'Listening for signals':starting?'Starting trading…':pending?'Recovering…':waitingForFeed?'Waiting for signal feed':notice.resume_label || 'Resume trading';
        if(resume.dataset.followRecovery==='true') {
          // Polling can still return the old blocked state immediately after acceptance.
          // Keep the acknowledgement visible without hiding the recorded account status.
          if(pending || ready || waitingForFeed)delete resume.dataset.recoveryAcknowledgement;
          const acknowledgement=resume.dataset.recoveryAcknowledgement;
          feedback.textContent=ready?'Recovery complete. This account is listening for signals.':
            acknowledgement?acknowledgement+' Latest recorded status: '+card.textContent:card.textContent;
          if(ready || data.state==='Disabled'){
            delete resume.dataset.followRecovery;
            delete resume.dataset.recoveryAcknowledgement;
          }
        }
      }
      const button=scope.querySelector('form[data-account-automation] button');
      if (button && button.form.dataset.busy!=='true') {
        button.form.hidden=Boolean(!data.activated && notice.permission_restricted);
        button.disabled=!data.activated && (data.mt5_check_pending || notice.blocked && notice.can_resume===false && !notice.can_select);
        button.classList.toggle('primary',!data.activated);
        button.value=data.activated?'disable':'activate';
        button.textContent=data.activated?'Disable automation':data.mt5_check_pending?'Checking MT5…':'Activate trading';
      }
      if (scope.closest('#trading-controls')) await refreshConnectionFields(data);
    }
  } catch {
    for (const card of cards) {
      if (!card.isConnected) continue;
      const scope=card.closest('.account-automation');
      const resume=scope.querySelector('[data-account-resume] button');
      if (resume && !resume.form.hidden && !resume.form.dataset.busy) {
        resume.disabled=true;
        resume.textContent='Checking status…';
      }
      if (scope.querySelector('[data-account-access]').hidden) {
        showAccountHealth(card,{state:'Status unavailable',message:'We can’t confirm your trading status right now. We’ll check again automatically.'});
      }
      card.setAttribute('data-fast-refresh','');
    }
  }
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
    const title=failed?'Trading needs attention':ready?'Listening for signals':off?'Automation is off':unavailable?'Status could not be checked':recovering?'Recovery in progress':friendlyState(data.state);
    const heading=panel.querySelector('[data-health-title]');
    if(heading.textContent!==title)heading.textContent=title;
    panel.querySelector('[data-health-icon]').textContent=failed || unavailable?'!':ready?'✓':off?'i':'↻';
  }
  const message=data.message || (ready?'Ready to check new signals against this account’s trading rules.':off?'Activate trading when you are ready.':friendlyState(data.state));
  if(card.textContent!==message)card.textContent=message;
}
function friendlyState(state) {
  return ({'Waiting for Telegram publisher':'Waiting for signal feed', 'Waiting for worker':'Starting trading',
    'Waiting for gateway':'Reconnecting to your account', 'No signal route':'Waiting for signal access'})[state] || state;
}
document.addEventListener('visibilitychange', () => {
  if (document.hidden) clearTimeout(refreshTimer);
  else refreshAutomationCards();
});
window.addEventListener('pageshow', event => { if (event.persisted) refreshAutomationCards(); });
refreshAutomationCards();
