(() => {
  const form = document.querySelector('[data-alert-settings]');
  const snapshot = () => JSON.stringify([...new FormData(form)].filter(([k]) => !['csrfmiddlewaretoken','revision'].includes(k)));
  let saved = snapshot();
  async function submit(action) {
    if (form.getAttribute('aria-busy') === 'true') return;
    form.querySelectorAll('[data-field-error]').forEach(el => el.remove());
    form.querySelectorAll('[aria-invalid]').forEach(el => {
      el.removeAttribute('aria-invalid');
      el.removeAttribute('aria-describedby');
    });
    let firstInvalid;
    if (action !== 'save' && snapshot() !== saved) {
      return window.tradeHumFeedback({title:'Unsaved changes', reason:'Save your settings before testing.', detail:'Test messages use the destinations saved on this page.'});
    }
    const trigger = document.activeElement;
    const data = new FormData(form);
    data.set('action', action);
    const controls = [...form.querySelectorAll('input:not([type=hidden]),textarea,button')];
    form.setAttribute('aria-busy','true');
    controls.forEach(el => el.disabled = true);
    try {
      for (;;) {
        const response = await fetch(form.action, {method:'POST', body:data, headers:{'X-Requested-With':'XMLHttpRequest'}});
        const result = await response.json();
        if (result.confirm && !data.has('confirm')) {
          const confirmed = await window.tradeHumFeedback({title:'Change alert delivery?', reason:'Some recipients will stop receiving alerts.', detail:'This change also affects queued owner alerts. Messages already sent or being sent cannot be recalled.', confirm:'Confirm changes'});
          if (!confirmed) return;
          data.set('confirm','yes');
          continue;
        }
        for (const [name, messages] of Object.entries(result.fields || {})) {
          const input = form.elements.namedItem(name);
          if (!input) continue;
          firstInvalid ||= input;
          const note = document.createElement('small');
          note.id = input.id + '-error';
          note.dataset.fieldError = '';
          note.textContent = messages.join(' ');
          input.setAttribute('aria-invalid','true');
          input.setAttribute('aria-describedby',note.id);
          (input.closest('header') || input).after(note);
        }
        if (!response.ok || !result.message) throw new Error(result.error || 'Review the details and try again.');
        form.elements.revision.value = result.revision;
        await window.tradeHumFeedback({kind:'success', title:action === 'save' ? 'Settings updated' : 'Test submitted', reason:result.message,
          detail:action === 'save' ? 'These settings apply to hosting requests and free trials.' : 'A test does not change the alert settings.'});
        if (action === 'save') saved = null;
        break;
      }
    } catch (e) {
      await window.tradeHumFeedback({title:action === 'save' ? 'Could not confirm changes' : 'Test not confirmed',
        reason:e instanceof SyntaxError || e instanceof TypeError ? 'Check your connection and refresh the page.' : e.message,
        detail:'Review the saved settings before trying again.'});
    } finally {
      controls.forEach(el => el.disabled = false);
      if (saved === null) saved = snapshot();
      form.removeAttribute('aria-busy');
      if (firstInvalid) firstInvalid.focus();
      else trigger?.focus({preventScroll:true});
    }
  }
  form.addEventListener('submit', e => {e.preventDefault(); submit('save');});
  form.querySelectorAll('[data-test-channel]').forEach(el => el.addEventListener('click', () => submit(el.dataset.testChannel)));
})();
