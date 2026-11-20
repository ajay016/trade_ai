(() => {
  const dialog = document.getElementById('customer-extension');
  if (!dialog) return;
  const form = dialog.querySelector('form');
  const submit = form.querySelector('[type=submit]');
  const feedback = dialog.querySelector('.extension-feedback');
  const clock = new Intl.DateTimeFormat('en-GB', {
    dateStyle: 'medium', timeStyle: 'short', timeZone: 'UTC',
  });
  let trigger;
  let saving = false;

  function open(button) {
    trigger = button;
    form.reset();
    feedback.textContent = '';
    const {customer, paid, base} = button.dataset;
    dialog.querySelector('#extension-customer').textContent = customer;
    const rule = paid === 'true' ? 'Enter total days beyond the paid deadline.' : 'Days are added to the existing trial deadline.';
    dialog.querySelector('.extension-context').textContent = base ? rule + ' Deadline: ' + clock.format(new Date(base)) + ' UTC.' : rule;
    dialog.showModal();
    form.elements.days.focus({preventScroll:true});
  }

  async function dismiss() {
    if (saving || !dialog.open || dialog.classList.contains('is-closing')) return;
    dialog.classList.add('is-closing');
    await Promise.allSettled(dialog.getAnimations().map(animation => animation.finished));
    dialog.close();
    dialog.classList.remove('is-closing');
    trigger.focus({preventScroll:true});
  }

  document.querySelectorAll('[data-grant-extension]').forEach(button => {
    button.hidden = false;
    button.addEventListener('click', () => open(button));
  });
  dialog.querySelectorAll('[data-dismiss]').forEach(button => button.addEventListener('click', dismiss));
  dialog.addEventListener('cancel', event => { event.preventDefault(); dismiss(); });
  dialog.addEventListener('click', event => {
    if (event.target !== dialog) return;
    const box = dialog.getBoundingClientRect();
    if (event.clientX < box.left || event.clientX > box.right || event.clientY < box.top || event.clientY > box.bottom) dismiss();
  });

  form.addEventListener('submit', async event => {
    event.preventDefault();
    if (saving || dialog.classList.contains('is-closing')) return;
    saving = true;
    const days = form.elements.days.valueAsNumber;
    const reason = form.elements.reason.value.trim();
    const dismissButtons = dialog.querySelectorAll('[data-dismiss]');
    dismissButtons.forEach(button => {button.disabled = true;});
    form.elements.days.readOnly = form.elements.reason.readOnly = true;
    submit.disabled = true;
    submit.textContent = 'Saving…';
    feedback.textContent = '';
    form.setAttribute('aria-busy','true');
    let saved = false;
    try {
      const response = await fetch(trigger.dataset.url, {
        method:'POST', credentials:'same-origin', signal:AbortSignal.timeout(20000), headers:{
          'Content-Type':'application/json', 'X-CSRFToken':form.elements.csrfmiddlewaretoken.value,
        }, body:JSON.stringify({days, reason, expected_revision:trigger.dataset.revision}),
      });
      if (response.redirected) throw new Error('Your session expired. Sign in again and check the subscription.');
      const data = await response.json();
      if (!response.ok) throw new Error(data.detail || 'The extension could not be granted. Check your owner access and try again.');
      const deadline = clock.format(new Date(data.deadline)) + ' UTC';
      trigger.dataset.revision = data.revision;
      if (trigger.dataset.paid !== 'true') trigger.dataset.base = data.deadline;
      const row = trigger.closest('tr');
      row.querySelector('[data-extension-state]').textContent = data.subscription.state;
      row.querySelector('[data-extension-result]').textContent = 'Extension saved through ' + deadline + '.';
      saved = true;
    } catch (error) {
      feedback.textContent = error instanceof TypeError || error instanceof SyntaxError || error.name === 'TimeoutError' ?
        'Could not confirm the result. Refresh the directory to check the deadline before retrying.' : error.message;
    } finally {
      saving = false;
      form.removeAttribute('aria-busy');
      submit.disabled = false;
      dismissButtons.forEach(button => {button.disabled = false;});
      form.elements.days.readOnly = form.elements.reason.readOnly = false;
      submit.textContent = 'Grant extension';
    }
    if (saved) dismiss();
  });
})();
