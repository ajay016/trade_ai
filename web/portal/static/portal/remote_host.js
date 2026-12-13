document.querySelectorAll('[data-remote-host]').forEach(form => {
    form.addEventListener('submit', async event => {
        event.preventDefault();
        const data = new FormData(form, event.submitter);
        if (data.get('action') === 'remote_revoke' && !window.confirm('Revoke access for this machine and its assigned workers?')) return;
        const notice = form.querySelector('[role="status"]');
        const buttons = [...form.querySelectorAll('button')];
        buttons.forEach(button => { button.disabled = true; });
        notice.textContent = 'Updating worker access…';
        try {
            const response = await fetch(form.getAttribute('action') || window.location.pathname, {
                method: 'POST', body: data, credentials: 'same-origin'
            });
            const result = await response.json();
            notice.className = response.ok ? 'notice success' : 'notice error';
            notice.textContent = result.message || result.error;
            if (result.command) {
                const field = document.createElement('textarea');
                field.readOnly = true;
                field.rows = 4;
                field.setAttribute('aria-label', 'Windows installation command');
                field.value = result.command;
                field.style.width = '100%';
                const copy = document.createElement('button');
                copy.type = 'button';
                copy.className = 'button';
                copy.textContent = 'Copy command';
                copy.addEventListener('click', async () => {
                    field.select();
                    try {
                        await navigator.clipboard.writeText(field.value);
                        copy.textContent = 'Command copied';
                    } catch {
                        copy.textContent = 'Press Ctrl+C to copy the selected command';
                    }
                });
                notice.append(field, copy);
                field.select();
                if (data.get('action') === 'update-command') {
                    form.dispatchEvent(new CustomEvent('worker-update-issued', {bubbles: true}));
                }
            }
            if (result.invitation) {
                const field = document.createElement('input');
                field.readOnly = true;
                field.setAttribute('aria-label', 'One-time worker invitation');
                field.value = result.invitation;
                notice.append(field);
                field.select();
            }
        } catch {
            notice.className = 'notice error';
            notice.textContent = 'The gateway response could not be confirmed. Check the machine status.';
        } finally {
            buttons.forEach(button => { button.disabled = false; });
        }
    });
});
